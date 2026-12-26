"""Reproduce the pial fit measurements from an export directory and its original surfaces.

Run with python -m tests.measure_fit from the repository root. All input files stay read-only.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import igl
import numpy as np
import trimesh
from export_printable import add_export_options, cortex, read_pair, validate_export
from finish import finish
from mesh_core import checked_stl, on_bed, safe_name
from nibabel.filebasedimages import ImageFileError


def distances(start, target):
    """Area-weighted mean and 95th percentile from triangle centers to the other surface."""
    squared, _, _ = igl.point_mesh_squared_distance(start.triangles_center, target.vertices, target.faces)
    distance = np.sqrt(squared)
    order = np.argsort(distance)
    cumulative = np.cumsum(start.area_faces[order])
    index = order[np.searchsorted(cumulative, .95 * cumulative[-1])]
    return float(np.average(distance, weights=start.area_faces)), float(distance[index])


def native_mesh(path, fine, scale, rotation):
    """Recover the original translation only if it reproduces every stored triangle."""
    actual, _ = checked_stl(path, 1)
    expected = on_bed(fine, scale).triangles.astype(np.float32)
    if not np.array_equal(actual.triangles, expected):
        raise ValueError(f"{path.name} differs from this reconstruction. Check inputs, resolution and versions")
    origin = fine.bounds.mean(0)
    origin[2] = fine.bounds[0, 2]
    actual.vertices = actual.vertices / scale + origin
    if rotation:
        actual.apply_transform(trimesh.transformations.rotation_matrix(np.deg2rad(-rotation), [1, 0, 0]).round())
    return actual


def measure(options):
    report = json.loads((options.folder / "mesh_stats.json").read_text(encoding="utf-8"))
    info = report["cortex"]
    if not info["preserve_folds"] or report["puff_mm"] or report["units"] != "mm":
        raise ValueError("Expected millimeter pial exports with --preserve-folds and no extra offset")
    if report["subdivision"] not in ("Loop", "Blender Smooth + Catmull-Clark"):
        raise ValueError("Unknown subdivision method in mesh_stats.json")
    parser = argparse.ArgumentParser(add_help=False)
    add_export_options(parser)
    args = parser.parse_args([])
    args.species = safe_name(report["species"])
    args.subject_dir, args.left_mask = options.subject_dir, None
    if options.fsaverage5:
        from nilearn.datasets import fetch_surf_fsaverage

        fs = fetch_surf_fsaverage(mesh="fsaverage5")
        args.left_surface, args.right_surface = Path(fs.pial_left), Path(fs.pial_right)
    elif options.surfaces:
        args.left_surface, args.right_surface = options.surfaces
    args.resolution = options.resolution
    args.preserve_folds = True
    args.fullness = info.get("fullness", 0)
    args.cortex_presmooth = info["taubin_presmooth"]
    args.cortex_sigma, args.cortex_level = info["gaussian_sigma_vox"], info["level"]
    args.cortex_smooth = info["relaxation_passes"]
    validate_export(args)
    base, _, _ = cortex(args)
    rotation = report.get("rotation_x_deg", 0)
    fine = finish(base, report["subdivision"] == "Blender Smooth + Catmull-Clark", rotation)
    sources, _ = read_pair(args)
    results = []
    for side, source in zip(("lh", "rh"), sources, strict=True):
        path = options.folder / f"{args.species}_cortex_pial_{side}.stl"
        mesh = native_mesh(path, fine[side], report["scale"], rotation)
        forward, forward95 = distances(source, mesh)
        reverse, reverse95 = distances(mesh, source)
        results.append({
            "hemi": side, "source_mm3": float(source.volume), "print_mm3": float(mesh.volume),
            "source_area": float(source.area), "print_area": float(mesh.area),
            "source_hull_mm3": float(source.convex_hull.volume), "print_hull_mm3": float(mesh.convex_hull.volume),
            "source_to_print": forward, "print_to_source": reverse,
            "source_to_print_p95": forward95, "print_to_source_p95": reverse95,
            "mean_bidirectional_mm": (forward + reverse) / 2,
        })
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="directory containing mesh_stats.json and both single STLs")
    parser.add_argument("--resolution", type=int, required=True, help="sampling resolution used for this export")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--subject-dir", type=Path)
    source.add_argument("--fsaverage5", action="store_true")
    source.add_argument("--surfaces", type=Path, nargs=2, metavar=("LEFT", "RIGHT"))
    options = parser.parse_args()
    try:
        print(json.dumps(measure(options), allow_nan=False, indent=2))
    except (ValueError, KeyError, OSError, ImageFileError, argparse.ArgumentTypeError,
            subprocess.CalledProcessError) as exc:
        sys.exit(f"Cannot measure fit: {exc}")


if __name__ == "__main__":
    main()
