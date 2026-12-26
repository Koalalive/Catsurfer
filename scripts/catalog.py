#!/usr/bin/env python3
"""Build a local print catalog or a portable, synchronized 3D comparison."""
from __future__ import annotations

import argparse
import json
import math
import os
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote


def read_set(report: Path, output: Path, interactive: bool = False, *, previews=None, compare=False):
    data = json.loads(report.read_text(encoding="utf-8"))
    if data["units"] != "mm":
        raise ValueError("Expected export units in mm")
    scale = data["scale"]
    if not isinstance(scale, (float, int)) or not math.isfinite(scale) or scale <= 0:
        raise ValueError("Expected a positive print scale")

    def link(filename: str):
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:stl|png|blend)", filename):
            raise ValueError(f"Invalid export filename in {report.name}")
        path = report.parent / filename
        if path.is_file():
            relative = os.path.relpath(path.resolve(), output.parent.resolve())
            return quote(Path(relative).as_posix())
        return None

    single = "mesh" in data
    meshes = [data["mesh"]] if single else list(data["meshes"].values())
    if compare:
        meshes = [m for m in meshes if m["file"].endswith("_pial_both.stl")]
        if single or len(meshes) != 1 or meshes[0]["components"] != 2:
            raise ValueError("3D comparison needs one pial hemisphere pair per report")
    files = []
    for m in meshes:
        name = m["file"]
        url = link(name)
        if not name.endswith(".stl") or not url:
            raise ValueError(f"Missing STL in {report.parent}")
        key = "segment" if single else Path(name).stem.rsplit("_", 1)[-1]
        entry = {"key": key, "url": url, "size": m["extents_mm"], "faces": m["faces"]}
        if interactive or compare:
            from mesh_preview import pack

            print(f"Building 3D preview of {name}", flush=True)
            entry["preview"] = pack(report.parent / name, m, previews)
        files.append(entry)
    if not files:
        raise ValueError("Empty export set")
    cortex = data.get("cortex", {})
    # Fold-preserving exports from before the option existed have no correction.
    fullness = cortex.get("fullness", 0) if cortex.get("preserve_folds") else None
    if fullness is not None and (not isinstance(fullness, (float, int)) or not 0 <= fullness <= 1):
        raise ValueError("Expected a fullness setting between 0 and 1")
    pitch = cortex.get("voxel_size_mm")
    if pitch is not None and (not isinstance(pitch, (float, int)) or not math.isfinite(pitch) or pitch <= 0):
        raise ValueError("Expected a positive sampling pitch")
    item = {"species": data["species"], "source": data.get("atlas", "自定义输入"),
            "fullness": fullness, "pitch_mm": pitch, "scale": scale, "files": files}
    if compare:
        return comparison_pair(item, data, meshes[0])
    order = ["joined", "both", "lh", "rh", "whole"]
    files.sort(key=lambda f: order.index(f["key"]) if f["key"] in order else len(order))
    stem = Path(next((m for m in meshes if m["file"].endswith("_both.stl")), meshes[0])["file"]).stem
    views = {"渲染": link(stem + "_oblique.png"), "特写": link(stem + "_macro.png"),
             "顶视": link(stem + "_dorsal.png"), "侧视": link(stem + "_side.png"),
             "三视图": link(stem + "_preview.png" if single else "printable_preview.png")}
    kind = "分割图" if single or "_mask_" in stem else "皮层曲面"
    return {**item, "kind": kind, "blend": link(stem + ".blend"),
            "views": {k: v for k, v in views.items() if v}}


def comparison_pair(item, data, mesh):
    cortex = data.get("cortex", {})
    if item["fullness"] is None or not item["pitch_mm"] or data.get("puff_mm") or "raw_stats" not in cortex:
        raise ValueError("3D comparison needs --preserve-folds, the input statistics and no extra offset")
    source = cortex["raw_stats"]
    total = sum(source[side]["volume_mm3"] for side in ("lh", "rh"))
    if not math.isfinite(total) or total <= 0:
        raise ValueError("Expected a positive reference volume")
    applied = [cortex[side].get("fullness", {}).get("applied", 0) for side in ("lh", "rh")]
    if any(not isinstance(v, (float, int)) or not 0 <= v <= item["fullness"] for v in applied):
        raise ValueError("Invalid applied fullness in hemisphere report")
    del item["files"][0]["url"]  # The portable page must not link back to a local folder.
    return {**item, "reference": (source, data.get("rotation_x_deg", 0)),
            "applied": applied, "volume_change": 100 * (mesh["volume_mm3"] / item["scale"]**3 / total - 1)}


def check_comparisons(sets):
    """Reject mismatched input statistics or orientation before sharing a split view."""
    references = {}
    settings = defaultdict(set)
    for item in sets:
        species = item["species"]
        reference = (item["source"], item.pop("reference"))
        if references.setdefault(species, reference) != reference:
            raise ValueError(f"{species}: use the same source surfaces and rotation for every version")
        key = (item["fullness"], item["pitch_mm"])
        if key in settings[species]:
            raise ValueError(f"{species}: duplicate fullness and sampling pitch")
        settings[species].add(key)
    if any(len(values) < 2 for values in settings.values()):
        raise ValueError("Provide at least two versions per species for 3D comparison")


def compare_variants(sets):
    """Preserve native scale across restoration strengths and sampling grids."""
    groups = defaultdict(list)
    for item in sets:
        if item["fullness"] is not None:
            groups[item["species"], item["source"]].append(item)
    for variants in groups.values():
        fields = [key for key in ("fullness", "pitch_mm") if len({v[key] for v in variants}) > 1]
        if not fields:
            continue
        parts = defaultdict(list)
        for variant in variants:
            variant["compare"] = fields
            for file in variant["files"]:
                if "preview" in file:
                    parts[file["key"]].append((file["preview"], variant["scale"]))
        # Coordinates in each WebGL buffer are normalized by that mesh's span.
        # Use one bounding sphere per part so rotation cannot clip a larger version.
        for versions in parts.values():
            diameter = max(mesh["diameter_mm"] / scale for mesh, scale in versions)
            for mesh, scale in versions:
                mesh["relative_span"] = mesh["span_mm"] / scale / diameter


def build(inputs, output, interactive=False, *, compare=False):
    if output.suffix.lower() != ".html":
        raise ValueError("Choose an .html file for the catalog")
    reports = []
    for path in inputs:
        found = [path] if path.is_file() else sorted(
            p for p in path.glob("*_stats.json") if not p.name.startswith("."))
        if not found:
            raise ValueError(f"No export reports found at {path}")
        reports.extend(found)
    previews = {}
    interactive = interactive or compare
    sets = [read_set(p, output, interactive, previews=previews, compare=compare) for p in dict.fromkeys(reports)]
    if compare:
        check_comparisons(sets)
    compare_variants(sets)
    payload = json.dumps(sets, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    templates = Path(__file__).parent / "templates"
    template = (templates / ("comparison.html" if compare else "catalog.html")).read_text(encoding="utf-8")
    viewer = (templates / "viewer.js").read_text(encoding="utf-8") if interactive else ""
    names = (templates / "species.js").read_text(encoding="utf-8")
    template = template.replace("/*VIEWER*/", viewer).replace("/*NAMES*/", names)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template.replace("<!--MODELS-->", payload), encoding="utf-8")
    return len(sets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, help="one or more export directories or stats files")
    parser.add_argument("--out", type=Path, default=Path("work/catalog.html"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--interactive", action="store_true",
                      help="embed smaller, rotatable previews of every listed STL")
    mode.add_argument("--compare", action="store_true",
                      help="embed only pial pairs in a portable 3D split view, two or more versions per species")
    args = parser.parse_args()
    try:
        count = build(args.inputs, args.out, args.interactive, compare=args.compare)
    except (OSError, KeyError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Linked {count} export sets in {args.out}")
