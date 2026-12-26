#!/usr/bin/env python3
"""Run the public demos or reconstruct a pre-extracted T1 with precon_all."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import export_printable
import mask_to_printable
from atlases import PRESETS, resolve_inputs
from finish import blender_command
from mesh_core import safe_name
from nibabel.filebasedimages import ImageFileError
from reconstruct import PIPELINE, ROOT, reconstruct

STANDARDS = {"cat": "cat", "macaque": "NIMH_mac", "pig": "pig"}


def prepare_cat():
    standard = ROOT / "work" / "standards" / "cat"
    t1 = ROOT / "work" / "standards" / "catlas_template_T1w.nii.gz"
    if not (ROOT / "repos/CATLAS/CatT1avg.nii").is_file():
        raise ValueError("Missing CATLAS. Run scripts/download_data.sh first")
    subprocess.run([sys.executable, str(ROOT / "scripts/prepare_catlas_standard.py"),
                    "--catlas-dir", str(ROOT / "repos/CATLAS"),
                    "--standards-out", str(standard), "--input-out", str(t1),
                    "--qc-dir", str(ROOT / "work/qc")], check=True)
    return standard, t1


def run_atlas(args):
    if args.preserve_folds:
        raise ValueError("--preserve-folds needs pial surfaces, not a label map")
    atlas, paths = resolve_inputs(args.species, args.atlas, args.download)
    args.atlas_name = atlas.name
    if len(paths) == 2 or atlas.right_labels:
        args.left_mask, args.right_mask = paths[0], paths[-1]
        args.left_labels, args.right_labels = atlas.labels, atlas.right_labels
        return export_printable.run(args)
    if args.join:
        raise ValueError("The rodent atlas already uses a single segmentation. Omit --join")
    return mask_to_printable.run(argparse.Namespace(
        **vars(args), mask=paths[0], labels=atlas.labels, name=f"{args.species}_cortex",
        voxel_size=None, sigma=args.cortex_sigma, level=args.cortex_level, smooth=args.cortex_smooth,
        title=f"{args.species.title()} cortex", subtitle=atlas.name, color="#e9b59b",
    ))


def configure_demo(args):
    """Set only missing options, keeping atlas-specific choices out of subject runs."""
    if args.from_t1 and args.species != "dog":
        raise ValueError("--from-t1 selects the optional dog demo. For your own T1 use subject")
    name = "dog-t1" if args.from_t1 else args.species
    args.out_dir = args.out_dir or ROOT / "work/printable" / f"demo-{name}"
    if args.preserve_folds is None:
        args.preserve_folds = args.from_t1 or args.species in ("cat", "human", "macaque", "pig")
    if args.from_t1 and args.resolution is None:
        args.resolution = 256
    if args.rotate_x is None:
        # The PNI50 scan has its long axis along scanner Z.
        args.rotate_x = -90 if args.species == "pig" else 0
    if args.join is None:
        args.join = args.species == "cat"
    if args.species == "cat" and args.preserve_folds and args.cortex_sigma is None:
        # On a finer CATLAS grid a fixed four-voxel filter leaves small tunnels.
        # Keep the native smoothing width at least about 0.9 mm on this template.
        args.cortex_sigma = max(4.0, 4.5 * (args.resolution or 192) / 256)
        if args.resolution and args.resolution > 192:
            args.fallback_sigma = 4.0 * args.resolution / 192
    if args.species == "pig" and args.preserve_folds:
        if args.cortex_sigma is None:
            args.cortex_sigma = 4.5 * (args.resolution or 256) / 256
        if args.cortex_level is None:
            args.cortex_level = 0.46
    if args.species in PRESETS and not args.from_t1:
        preset = PRESETS[args.species]
        if args.cortex_sigma is None:
            args.cortex_sigma = preset.sigma * (args.resolution or 192) / 192
        if args.cortex_level is None:
            args.cortex_level = preset.level


def run(args):
    demo = args.command == "demo"
    args.left_mask = args.subject_dir = args.brain_mask = None
    if demo:
        configure_demo(args)
    export_printable.validate_export(args)
    if args.blender:
        blender_command()
    if demo and args.from_t1:
        from prepare_canine import prepare_canine

        t1, masks = prepare_canine(args.atlas, args.download, ROOT / "work/standards/canine")
        args.subject_dir = reconstruct(t1, "dog", "masks", None, masks, args.force)
        args.brain_mask = masks / "brain_mask.nii.gz"
        args.atlas_name = PRESETS["dog"].name + " · T1"
        return export_printable.run(args)
    if demo:
        if args.species in PRESETS:
            return run_atlas(args)
        if args.atlas or args.download:
            raise ValueError("--atlas and --download are for the dog, rabbit, mouse and rat examples")
    if demo and args.species == "human":
        from nilearn.datasets import fetch_surf_fsaverage

        data = fetch_surf_fsaverage(mesh="fsaverage5")
        args.left_surface, args.right_surface = Path(data.pial_left), Path(data.pial_right)
        args.atlas_name = "Nilearn fsaverage5"
    else:
        animal = args.standard or STANDARDS.get(args.species)
        if args.masks_dir:
            animal, standard = "masks", None
        elif animal == "cat":
            standard, t1 = prepare_cat()
        elif animal and animal != "masks":
            standard = PIPELINE / "standards" / animal
            t1 = standard / f"{animal}_brain.nii.gz"
        else:
            raise ValueError("No automatic T1 template for this species. Use surfaces, mask, "
                             "or subject with --masks-dir or --standard")
        args.subject_dir = reconstruct(t1 if demo else args.input, args.species, animal,
                                       standard, args.masks_dir, args.force)
        if demo:
            args.brain_mask = standard / "extraction/brain_mask.nii.gz"
            args.atlas_name = {"cat": "CATLAS", "pig": "PNI50"}.get(animal, animal)
        else:
            args.brain_mask = args.subject_dir / "scan_brain_mask.nii.gz"

    if not args.out_dir:
        args.out_dir = ROOT / "work/printable" / args.subject_dir.parent.parent.name
    return export_printable.run(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Also available via run_workflow.sh: surfaces (paired surfaces or masks), "
        "mask (single segmentation), studio (Blender scene and rendering), verify (STL checks), "
        "catalog (offline gallery). "
        "Run any command with --help for options."))
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="cat, human, macaque, pig, dog, rabbit, mouse or rat")
    demo.set_defaults(standard=None, masks_dir=None)
    demo.add_argument("--atlas", type=Path, help="segmentation file, canine Hemispheres folder or dog T1 ZIP")
    demo.add_argument("--download", action="store_true", help="download a missing dog, mouse or rat example")
    demo.add_argument("--from-t1", action="store_true", help="reconstruct the dog T1 instead of using labels")
    subject = commands.add_parser("subject", help="individual T1 with a matching standard or masks")
    subject.add_argument("input", type=Path)
    mode = subject.add_mutually_exclusive_group()
    mode.add_argument("--standard", type=safe_name, help="folder name under repos/precon_all/standards")
    mode.add_argument("--masks-dir", type=Path, help="five precon_all masks on the input grid")
    for command in (demo, subject):
        export_printable.add_export_options(command)
        command.add_argument("--force", action="store_true", help="reconstruct again in a new folder")
    demo.set_defaults(preserve_folds=None, join=None, rotate_x=None)
    try:
        if sys.argv[1:2] == ["studio"]:
            command = [*blender_command(), *sys.argv[1:]]
            os.execvpe(command[0], command, os.environ)
        run(parser.parse_args(sys.argv[1:] or ["demo"]))
    except (ValueError, OSError, ImageFileError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
