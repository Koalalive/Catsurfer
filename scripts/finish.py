"""Select the subdivision backend without importing Blender into the MRI environment."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import trimesh
from mesh_core import Mesh, nonnegative, positive, safe_name, subdivide


def blender_command() -> list[str]:
    app = os.environ.get("BLENDER_BIN") or shutil.which("blender")
    if not app:
        app = "/Applications/Blender.app/Contents/MacOS/Blender"
    if not shutil.which(app):
        raise ValueError("Blender 4.3+ not found. Set BLENDER_BIN to its executable")
    return [app, "--background", "--factory-startup", "--python-exit-code", "1",
            "--python", str(Path(__file__).with_name("blender_studio.py").resolve()), "--"]


def finish(meshes: dict[str, Mesh], blender: bool, rotate_x: int = 0) -> dict[str, Mesh]:
    """Refine the printable geometry itself. Keep the scale in physical mm."""
    if rotate_x:
        # Turn the entire set together about the scanner origin before
        # arranging the pair. Exact quarter turns preserve handedness and size.
        matrix = trimesh.transformations.rotation_matrix(np.deg2rad(rotate_x), [1, 0, 0]).round()
        for mesh in meshes.values():
            mesh.apply_transform(matrix)
    if not blender:
        return {key: subdivide(m) for key, m in meshes.items()}
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for key, m in meshes.items():
            m.export(folder / f"{safe_name(key)}.stl")
        subprocess.run([*blender_command(), "polish", str(folder)], check=True)
        result = {}
        for key, base in meshes.items():
            m = trimesh.load_mesh(folder / f"{key}.fine.stl", process=False)
            m.merge_vertices()
            if m.body_count != base.body_count or not m.is_volume or not np.isclose(
                    m.volume, base.volume, rtol=0.10):
                raise ValueError(f"Blender changed topology or volume unexpectedly for {key}")
            result[key] = m
        return result


def add_common(ap: argparse.ArgumentParser, *, species: str) -> None:
    ap.add_argument("--species", type=safe_name, default=species,
                    help="species identifier, e.g. cat, human, macaque, dog, rabbit, mouse, rat")
    size = ap.add_mutually_exclusive_group()
    size.add_argument("--scale", type=positive, default=1.0, help="multiply physical dimensions")
    size.add_argument("--target-mm", type=positive, help="longest dimension across the set in mm")
    ap.add_argument("--rotate-x", type=int, choices=(-90, 0, 90, 180), default=0,
                    help="rotate all models about X before bed placement, in degrees")
    ap.add_argument("--resolution", type=int, default=192,
                    help="64 to 320 samples across the longest dimension, default 192 "
                         "(256 for human, macaque or pig with --preserve-folds)")
    ap.add_argument("--puff-mm", type=nonnegative, default=0,
                    help="optional outward offset, in whole sampling voxels, before scaling")
    ap.add_argument("--blender", action="store_true",
                    help="use Blender smoothing + Catmull-Clark instead of Loop subdivision")
    ap.add_argument("--no-preview", action="store_true")


def validate_options(args, levels, iterations) -> None:
    if not 64 <= args.resolution <= 320:
        raise ValueError("--resolution must be between 64 and 320")
    if any(not 0 < n < 1 for n in levels):
        raise ValueError("Isosurface levels must be strictly between 0 and 1")
    if any(not 0 <= n <= 100 for n in iterations):
        raise ValueError("Smoothing iterations must be between 0 and 100")


def sampling_info(grid, sigma: float, level: float, passes: int) -> dict:
    return {
        "grid_shape": list(grid.shape), "voxel_size_mm": round(grid.pitch, 7),
        "gaussian_sigma_vox": sigma, "gaussian_sigma_mm": round(sigma * grid.pitch, 6),
        "level": level, "relaxation_passes": passes, "marching_cubes_step": 2,
    }


def print_info(args) -> dict:
    return {
        "species": args.species,
        **({"atlas": args.atlas_name} if hasattr(args, "atlas_name") else {}),
        **({"rotation_x_deg": args.rotate_x} if args.rotate_x else {}),
        "subdivision": "Blender Smooth + Catmull-Clark" if args.blender else "Loop",
        "puff_mm": args.puff_mm,
        "note": "Surfaces processed for display and printing. Use source data for morphometry.",
    }
