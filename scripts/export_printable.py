#!/usr/bin/env python3
"""Export paired mammalian cortical surfaces or segmentations and an optional whole brain."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
import trimesh
from finish import add_common, finish, print_info, sampling_info, validate_options
from fullness import restore_fullness
from mesh_core import (
    Grid,
    display_pair,
    export_set,
    labels,
    load_mask,
    load_surface,
    mesh_from_volume,
    nonnegative,
    separate,
    stats,
    surface_density,
)
from nibabel.filebasedimages import ImageFileError


def arguments():
    ap = argparse.ArgumentParser(description=__doc__)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--subject-dir", type=Path, help="FreeSurfer/precon_all directory containing surf/?h.pial")
    source.add_argument("--left-surface", type=Path, help="left GIFTI, FreeSurfer, STL, PLY or OBJ surface in mm")
    source.add_argument("--left-mask", type=Path, help="left hemisphere binary mask or label map")
    ap.add_argument("--right-surface", type=Path)
    ap.add_argument("--right-mask", type=Path)
    ap.add_argument("--left-labels", type=labels)
    ap.add_argument("--right-labels", type=labels)
    ap.add_argument("--brain-mask", type=Path, help="optional additional whole-brain segmentation")
    add_export_options(ap)
    ap.set_defaults(out_dir=Path("work/printable"))
    args = ap.parse_args()
    if bool(args.left_surface) != bool(args.right_surface) or bool(args.left_mask) != bool(args.right_mask):
        ap.error("Specify both members of the same surface or mask pair")
    if (args.left_labels or args.right_labels) and not args.left_mask:
        ap.error("Label selection requires --left-mask and --right-mask")
    return ap, args


def add_export_options(ap):
    ap.add_argument("--skip-whole-brain", action="store_true")
    ap.add_argument("--out-dir", type=Path)
    add_common(ap, species="cat")
    ap.add_argument("--cortex-presmooth", type=int, default=6)
    ap.add_argument("--cortex-smooth", type=int, default=10)
    ap.add_argument("--preserve-folds", action=argparse.BooleanOptionalAction, default=False,
                    help="use the input pial surface area to preserve narrow sulci while smoothing")
    ap.add_argument("--fullness", type=nonnegative, metavar="0..1",
                    help="recover shape from the pial surfaces after smoothing "
                         "(default 1 with --preserve-folds and no --puff-mm, 0 otherwise)")
    ap.add_argument("--cortex-sigma", type=nonnegative)
    ap.add_argument("--cortex-level", type=float)
    ap.add_argument("--whole-sigma", type=nonnegative, default=2.6)
    ap.add_argument("--whole-level", type=float, default=0.48)
    ap.add_argument("--whole-smooth", type=int, default=9)
    ap.add_argument("--join", action=argparse.BooleanOptionalAction, default=False,
                    help="also export one connected cortex if hemispheres touch")
    ap.set_defaults(resolution=None)


def validate_export(args):
    if args.resolution is None:
        args.resolution = 256 if args.preserve_folds and args.species in ("human", "macaque", "pig") else 192
    if args.cortex_sigma is None:
        args.cortex_sigma = 4.0 if args.preserve_folds else 2.15
    if args.cortex_level is None:
        args.cortex_level = 0.38 if args.preserve_folds else 0.53
    if args.preserve_folds and (args.left_mask or args.cortex_sigma == 0 or args.cortex_level >= 0.85):
        raise ValueError("--preserve-folds requires surfaces, positive smoothing sigma and level below 0.85")
    if args.fullness is None:
        args.fullness = 1.0 if args.preserve_folds and not args.puff_mm else 0.0
    if not 0 <= args.fullness <= 1:
        raise ValueError("--fullness must be between 0 and 1")
    if args.fullness and (not args.preserve_folds or args.puff_mm):
        raise ValueError("--fullness requires --preserve-folds and --puff-mm 0")
    validate_options(args, [args.cortex_level, args.whole_level],
                     [args.cortex_presmooth, args.cortex_smooth, args.whole_smooth])


def read_pair(args):
    if args.left_mask:
        return ([load_mask(args.left_mask, args.left_labels), load_mask(args.right_mask, args.right_labels)],
                {"source": "paired segmentation", "left_labels": args.left_labels,
                 "right_labels": args.right_labels})
    orig = None
    if args.subject_dir:
        orig = args.subject_dir / "mri" / "orig.mgz"
        paths = [args.subject_dir / "surf" / f"{side}.pial" for side in ("lh", "rh")]
    else:
        paths = [args.left_surface, args.right_surface]
    sources, raw = [], {}
    frames = []
    for hemi, path in zip(("lh", "rh"), paths, strict=True):
        mesh, frame = load_surface(path, orig)
        if mesh.body_count != 1:
            raise ValueError(f"{hemi}: expected a single closed hemisphere")
        raw[hemi] = stats(mesh)
        sources.append(mesh)
        frames.append(frame)
    if frames[0] != frames[1]:
        raise ValueError("Use two surfaces in the same coordinate frame")
    return sources, {"source": frames[0], "raw_stats": raw, "taubin_presmooth": args.cortex_presmooth}


def join_cortex(mask, grid, args, parts, density, seam):
    """Fuse in the native frame, before separating the printable pair."""
    def fuse(walls, smooth_seam=False):
        return mesh_from_volume(mask, grid, args.cortex_sigma, args.cortex_level,
                                args.cortex_smooth, args.puff_mm, density=density, seam=walls,
                                smooth_seam=smooth_seam)

    joined, info = fuse(seam)
    # Several contacts between two otherwise simple hemispheres can leave
    # tunnels. Reapply the sulcal threshold at the seam to remove weak contacts.
    simple = all(m.euler_number == 2 for m in parts.values())
    if simple and joined.euler_number != 2 and seam is not None:
        initial_volume = joined.volume
        joined, info = fuse(None)
        info["retained_medial_folds"] = True
        if joined.euler_number != 2:
            # When the medial contacts are broad, preserving the folds can
            # still leave tunnels. Try local smoothing with a bounded volume change.
            joined, info = fuse(seam, smooth_seam=True)
            info["smoothed_seam"] = True
        if not np.isclose(joined.volume, initial_volume, rtol=0.05, atol=0):
            raise ValueError("Seam correction changed volume by more than 5%. Use --no-join")
        info["seam_volume_change_pct"] = round(100 * (joined.volume / initial_volume - 1), 3)
    if simple and joined.euler_number != 2:
        raise ValueError("Fusion introduced a tunnel. Check the medial walls or use --no-join")
    # In particular, a tiny, misregistered side must not be discarded as noise.
    for part in parts.values():
        if not np.all((joined.bounds[0] <= part.center_mass) & (part.center_mass <= joined.bounds[1])):
            raise ValueError("Fusion omitted a hemisphere. Check registration or use --no-join")
    return joined, info


def cortex(args):
    sources, info = read_pair(args)
    references = sources
    if not args.left_mask and args.cortex_presmooth:
        if args.fullness:
            sources = [s.copy() for s in references]
        for mesh in sources:
            trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=0.5, iterations=args.cortex_presmooth)
    sigma = args.cortex_sigma
    grid = Grid.covering(sources, args.resolution, sigma, args.puff_mm)
    left, right = (grid.sample(s) for s in sources)
    info.update(sampling_info(grid, sigma, args.cortex_level, args.cortex_smooth))
    info["overlap_mm3"] = round(float((left & right).sum()) * grid.pitch**3, 5)
    parts = {}
    info["preserve_folds"] = args.preserve_folds
    combined = seam = None
    pair = separate(left, right, min(sigma, 2.15))
    for key, voxels, source in zip(("lh", "rh"), pair, sources, strict=True):
        density = surface_density(source, grid, sigma) if args.preserve_folds else None
        parts[key], info[key] = mesh_from_volume(
            voxels, grid, sigma, args.cortex_level, args.cortex_smooth, args.puff_mm, density=density)
        if args.preserve_folds and source.euler_number == 2 and parts[key].euler_number < 2:
            info[key]["extra_tunnels"] = int((2 - parts[key].euler_number) // 2)
        if args.join and density is not None:
            if combined is None:
                combined = density
            else:
                # High surface area at the opposing medial walls comes from
                # two hemispheres. Do not excavate it like a buried sulcus.
                seam = np.minimum(combined, density)
                seam *= 2
                np.clip(seam, 0, 1, out=seam)
                combined += density
    if args.join:
        parts["joined"], info["joined"] = join_cortex(left | right, grid, args, parts, combined, seam)
    if args.preserve_folds:
        info["fullness"] = args.fullness
    if args.fullness:
        for key, reference in zip(("lh", "rh"), references, strict=True):
            parts[key], info[key]["fullness"] = restore_fullness(
                parts[key], reference, grid.pitch, args.fullness)
        if args.join:
            parts["joined"], info["joined"]["fullness"] = restore_fullness(
                parts["joined"], trimesh.util.concatenate(references), grid.pitch,
                args.fullness, info["overlap_mm3"])
    return parts, info, grid.pitch


def printable_cortex(args):
    """Retry a fine template grid at its baseline physical filter width when needed."""
    pieces, details, pitch = cortex(args)
    fallback = getattr(args, "fallback_sigma", None)
    if fallback and any("extra_tunnels" in details[k] for k in ("lh", "rh")):
        retry = argparse.Namespace(**vars(args))
        retry.cortex_sigma = fallback
        pieces, details, pitch = cortex(retry)
        details["tunnel_retry_from_sigma_vox"] = args.cortex_sigma
    for key in pieces:
        if "extra_tunnels" in details[key]:
            print(f"Warning: {key} gained a tunnel during sampling. Check the folds, increase "
                  "--cortex-sigma or lower --resolution.", file=sys.stderr)
        fit = details[key].get("fullness")
        if fit and fit["applied"] < details["fullness"]:
            print(f"Warning: {key} failed the geometry checks at the requested fullness "
                  f"{details['fullness']:g}. Applied {fit['applied']:g} instead.", file=sys.stderr)
    return pieces, details, pitch


def run(args):
    validate_export(args)
    if args.brain_mask and not args.skip_whole_brain and not args.brain_mask.is_file():
        raise ValueError("Requested brain mask is missing")
    pieces, details, pitch = printable_cortex(args)
    metadata = {**print_info(args), "cortex": details}
    if args.brain_mask and not args.skip_whole_brain:
        mask = load_mask(args.brain_mask)
        grid = Grid.covering([mask], args.resolution, args.whole_sigma, 0)
        pieces["whole"], info = mesh_from_volume(
            grid.sample(mask), grid, args.whole_sigma, args.whole_level, args.whole_smooth)
        metadata["whole_brain"] = {**sampling_info(grid, args.whole_sigma, args.whole_level,
                                                   args.whole_smooth), **info}
    fine = finish(pieces, args.blender, args.rotate_x)
    prefix = f"{args.species}_cortex_" + ("mask" if args.left_mask else "pial")
    meshes = {f"{prefix}_{h}": fine[h] for h in ("lh", "rh")}
    both, shift = display_pair(fine["lh"], fine["rh"], pitch, args.puff_mm)
    details["pair_layout"] = "Both shells rest on Z=0. Spacing applied in XY before print scaling."
    details["pair_translation_per_side_mm"] = round(shift, 6)
    meshes[f"{prefix}_both"] = both
    if args.join:
        meshes[f"{prefix}_joined"] = fine["joined"]
    if "whole" in fine:
        meshes[f"{args.species}_brain_whole"] = fine["whole"]
    preview = None
    if not args.no_preview:
        from preview import render_sheet
        def preview(models, path):
            render_sheet({k: m for k, m in models.items() if k.endswith(("_both", "_joined", "_whole"))},
                         path, title=f"{args.species.replace('_', ' ').title()} brain")
    return export_set(args.out_dir, meshes, metadata, scale=args.scale, target_mm=args.target_mm,
                      preview=preview)


if __name__ == "__main__":
    parser, options = arguments()
    try:
        run(options)
    except (ValueError, OSError, ImageFileError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
