#!/usr/bin/env python3
"""Make an STL from one 3-D mask or the selected labels of a mammalian atlas."""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from finish import add_common, finish, print_info, sampling_info, validate_options
from mesh_core import (
    Grid,
    display_pair,
    export_set,
    labels,
    load_mask,
    mesh_from_volume,
    nonnegative,
    positive,
    safe_name,
)
from nibabel.filebasedimages import ImageFileError


def run(args):
    validate_options(args, [args.level], [args.smooth])
    source = load_mask(args.mask, args.labels)
    grid = Grid.covering([source], args.resolution, args.sigma, args.puff_mm, args.voxel_size)
    base, details = mesh_from_volume(grid.sample(source), grid, args.sigma, args.level,
                                     args.smooth, args.puff_mm, max_parts=2)
    name = args.name or (f"{args.species}_brain" if args.species != "mammal" else "brain_print")
    meshes = finish({name: base}, args.blender, args.rotate_x)
    info = {**sampling_info(grid, args.sigma, args.level, args.smooth), **details, "labels": args.labels}
    if meshes[name].body_count == 2:
        a, b = meshes[name].split(only_watertight=False, repair=False)
        meshes[name], shift = display_pair(a, b, grid.pitch, 0)
        info["pair_translation_per_side_mm"] = round(shift, 6)
    preview = None
    if not args.no_preview:
        from preview import render_sheet
        def preview(models, path):
            title = args.title or f"{args.species.replace('_', ' ').title()} brain"
            render_sheet(models, path, title=title, subtitle=args.subtitle, color=args.color)
    return export_set(args.out_dir, meshes, {**print_info(args), "params": info},
                      scale=args.scale, target_mm=args.target_mm, preview=preview, single=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mask", type=Path, required=True)
    ap.add_argument("--labels", type=labels, help="comma-separated integer IDs, e.g. 2,3,41,42")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--name", type=safe_name)
    ap.add_argument("--title")
    ap.add_argument("--subtitle")
    ap.add_argument("--color", default="#e9b59b")
    ap.add_argument("--voxel-size", type=positive, help="sampling pitch in mm, overrides --resolution")
    ap.add_argument("--sigma", type=nonnegative, default=2.15, help="Gaussian sigma in sampling voxels")
    ap.add_argument("--level", type=float, default=0.50)
    ap.add_argument("--smooth", type=int, default=9, help="volume-compensated relaxation passes")
    add_common(ap, species="mammal")
    args = ap.parse_args()
    try:
        run(args)
    except (ValueError, OSError, ImageFileError, subprocess.CalledProcessError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
