#!/usr/bin/env python3
"""Reopen an export set and optionally test slicing, without publishing printer instructions."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from mesh_core import checked_stl, safe_name


def test_slice(path, slicer, expected_height):
    """Use a temporary, independent PrusaSlicer setup. Never contact a printer."""
    with TemporaryDirectory() as folder:
        profile = Path(folder) / "profiles"
        profile.mkdir()
        gcode = Path(folder) / "check.gcode"
        cmd = [slicer, "--datadir", str(profile), "--export-gcode", "--no-binary-gcode",
               "--layer-height", "0.16", "--first-layer-height", "0.2", "--nozzle-diameter", "0.4",
               "--fill-density", "15%", "--support-material", "--brim-width", "3",
               "--output", str(gcode), str(path.resolve())]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=900, check=False)
        if result.returncode or not gcode.is_file():
            raise ValueError(f"Slicer failed for {path.name}: {result.stdout[-600:]}")
        layers, printed, moves = [], set(), 0
        role = None
        with gcode.open(encoding="utf-8", errors="replace") as stream:
            for line in stream:
                if line.startswith(";Z:"):
                    layers.append(float(line[3:]))
                    role = None
                elif line.startswith(";TYPE:"):
                    role = line[6:].strip()
                elif (layers and role in ("External perimeter", "Perimeter", "Overhang perimeter")
                      and line.startswith("G1 ") and " E" in line and (" X" in line or " Y" in line)):
                    moves += 1
                    printed.add(layers[-1])
        # With the fixed 0.20/0.16 mm profile, a run of support-only layers
        # between parts of the model can hide a lost or floating region.
        heights = sorted(printed)
        if (not moves or not np.isfinite(layers).all() or np.any(np.diff(layers) < 0)
                or heights[0] > 0.4 or np.any(np.diff(heights) > 0.4)
                or abs(heights[-1] - expected_height) > 0.4):
            raise ValueError(f"{path.name}: incomplete perimeter paths. Check orientation and print scale")
        return {"perimeter_layers": len(heights), "top_mm": heights[-1], "perimeter_moves": moves}


def verify(summary, slicer=None):
    data = json.loads(summary.read_text())
    if data.get("units") != "mm" or not np.isfinite(data["scale"]) or data["scale"] <= 0:
        raise ValueError("Expected millimeter units and a positive scale")
    meshes = data.get("meshes")
    if meshes is None and "mesh" in data:
        meshes = {Path(data["mesh"]["file"]).stem: data["mesh"]}
    if not meshes:
        raise ValueError("No models listed")
    results = {}
    for name, saved in meshes.items():
        if saved["file"] != safe_name(name) + ".stl":
            raise ValueError("Invalid filename in mesh report")
        stl = summary.parent / saved["file"]
        _, info = checked_stl(stl, saved["components"])
        for key in ("vertices", "faces", "components", "euler_number", "self_intersection_pairs",
                    "vertex_manifold", "watertight", "winding_consistent"):
            if info[key] != saved[key]:
                raise ValueError(f"{name}: {key} differs from report")
        for key in ("area_mm2", "volume_mm3", "bounds_mm", "extents_mm"):
            if not np.allclose(info[key], saved[key], atol=1e-5, rtol=1e-7):
                raise ValueError(f"{name}: {key} differs from report")
        status = f"{name}: {info['faces']} faces, {info['components']} shell(s), no intersections"
        if slicer:
            info["slice"] = test_slice(stl, slicer, info["extents_mm"][2])
            status += f", {info['slice']['perimeter_layers']} layers with perimeters"
        results[name] = info
        print(status, flush=True)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+", help="mesh_stats.json, *_stats.json or export directory")
    parser.add_argument("--slicer", help="optional PrusaSlicer executable (tested with 2.9.8)")
    args = parser.parse_args()
    if args.slicer and not shutil.which(args.slicer):
        parser.error("PrusaSlicer executable not found")
    try:
        for path in args.reports:
            if path.is_file():
                verify(path, args.slicer)
                continue
            reports = sorted(p for p in path.glob("*_stats.json") if not p.name.startswith("."))
            if not reports:
                raise ValueError(f"No reports in {path}")
            for summary in reports:
                verify(summary, args.slicer)
    except (ValueError, OSError, KeyError, argparse.ArgumentTypeError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
