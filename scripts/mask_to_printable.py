#!/usr/bin/env python3
"""Convert a binary brain mask (any species) into a smooth, plump, 3D-printable STL.

Pipeline: mask -> isotropic resample -> Gaussian mask smoothing -> marching cubes
-> Taubin smoothing -> optional puff cycles -> watertight STL + preview.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import nibabel as nib
import numpy as np
import trimesh
from nibabel.processing import resample_to_output
from scipy import ndimage as ndi
from skimage import measure

BG = "#f4eee5"


def build_mesh(mask_path: Path, vox: float, sigma: float, level: float, taubin_iters: int,
               puff_mm: float, puff_cycles: int, puff_smooth: int) -> tuple[trimesh.Trimesh, dict]:
    img = nib.load(str(mask_path))
    iso = resample_to_output(img, (vox, vox, vox), order=0, cval=0)
    vol = iso.get_fdata(dtype=np.float32)
    pad = 4
    vv = np.pad(vol, pad, mode="constant")
    if sigma > 0:
        vv = ndi.gaussian_filter(vv, sigma=sigma, mode="constant")
    verts, faces, _, _ = measure.marching_cubes(vv, level=level, spacing=(1.0, 1.0, 1.0))
    verts = verts - pad
    world = nib.affines.apply_affine(iso.affine, verts)
    mesh = trimesh.Trimesh(vertices=world, faces=faces, process=True)
    trimesh.repair.fix_normals(mesh)
    trimesh.repair.fix_inversion(mesh)
    if taubin_iters > 0:
        trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=0.53, iterations=taubin_iters)
    trimesh.repair.fix_normals(mesh)
    trimesh.repair.fix_inversion(mesh)
    if puff_mm:
        cycles = max(1, int(puff_cycles))
        for _ in range(cycles):
            trimesh.repair.fix_normals(mesh)
            mesh.vertices = mesh.vertices + mesh.vertex_normals * (puff_mm / cycles)
            if puff_smooth > 0:
                trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=0.53, iterations=puff_smooth)
            trimesh.repair.fix_normals(mesh)
    mesh.remove_unreferenced_vertices()
    mesh.update_faces(mesh.unique_faces())
    mesh.update_faces(mesh.nondegenerate_faces())
    comps = sorted(mesh.split(only_watertight=False), key=lambda c: abs(c.volume), reverse=True)
    mesh = comps[0]
    trimesh.repair.fix_normals(mesh)
    trimesh.repair.fix_inversion(mesh)
    if not mesh.is_watertight:
        trimesh.repair.fill_holes(mesh)
        trimesh.repair.fix_winding(mesh)
    info = {
        "source_mask": str(mask_path),
        "iso_shape": list(iso.shape),
        "voxel_size_mm": vox,
        "gaussian_sigma_vox": sigma,
        "marching_cubes_level": level,
        "taubin_iters": taubin_iters,
        "puff_mm": puff_mm,
        "puff_cycles": puff_cycles,
        "puff_smooth_iters": puff_smooth,
    }
    return mesh, info


def bed_transform(mesh: trimesh.Trimesh, scale: float) -> trimesh.Trimesh:
    v = np.asarray(mesh.vertices, dtype=np.float64).copy()
    v[:, 0] -= (v[:, 0].min() + v[:, 0].max()) / 2
    v[:, 1] -= (v[:, 1].min() + v[:, 1].max()) / 2
    v[:, 2] -= v[:, 2].min()
    v *= scale
    out = trimesh.Trimesh(vertices=v, faces=np.asarray(mesh.faces), process=False)
    trimesh.repair.fix_normals(out)
    return out


def mesh_stats(mesh: trimesh.Trimesh) -> dict:
    return {
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "euler_number": int(mesh.euler_number),
        "components": int(len(mesh.split(only_watertight=False))),
        "area_mm2": round(float(mesh.area), 2),
        "volume_mm3": round(float(mesh.volume), 2),
        "extents_mm": [round(float(x), 2) for x in mesh.extents],
        "bounds_mm": [[round(float(x), 2) for x in r] for r in mesh.bounds],
    }


def _font(paths: list[str], size: int, index: int = 0):
    from PIL import ImageFont

    for p in paths:
        try:
            return ImageFont.truetype(p, size=size, index=index)
        except Exception:
            continue
    return ImageFont.load_default()


def render_preview(mesh: trimesh.Trimesh, out_png: Path, title: str, subtitle: str, color: str) -> None:
    import pyvista as pv
    from PIL import Image, ImageDraw

    pv.OFF_SCREEN = True
    faces = np.c_[np.full(len(mesh.faces), 3, dtype=np.int64), np.asarray(mesh.faces)].ravel()
    base = pv.PolyData(np.asarray(mesh.vertices, dtype=np.float32), faces)
    base.translate(-np.array(base.center), inplace=True)
    b = base.bounds
    dx, dy, dz = b[1] - b[0], b[3] - b[2], b[5] - b[4]
    views = [
        ("THREE-QUARTER", np.array([-0.55, -0.65, 0.45]) / np.linalg.norm([-0.55, -0.65, 0.45]), (0, 0, 1)),
        ("LATERAL", np.array([1.0, 0.0, 0.0]), (0, 0, 1)),
        ("DORSAL", np.array([0.0, 0.0, 1.0]), (0, 1, 0)),
    ]
    tiles = []
    for name, direction, up in views:
        if name == "DORSAL":
            span = 1.08 * max(dx, dy)
        elif name == "LATERAL":
            span = 1.08 * max(dy, dz)
        else:
            span = 1.05 * max(dx, dy, dz)
        pl = pv.Plotter(off_screen=True, window_size=(1000, 840), lighting="three lights")
        pl.set_background(BG)
        pl.enable_anti_aliasing("ssaa")
        pl.add_mesh(base, color=color, smooth_shading=True, specular=0.22, specular_power=25,
                    diffuse=0.9, ambient=0.2)
        pl.camera_position = [tuple(direction * 2.15 * span), (0, 0, 0), up]
        pl.show(auto_close=False)
        arr = pl.screenshot(return_img=True)
        pl.close()
        tiles.append((name, Image.fromarray(arr).convert("RGB")))

    canvas_w, margin, gap, header_h, sub_h, footer_h = 2400, 60, 24, 158, 44, 70
    tile_w = (canvas_w - 2 * margin - 2 * gap) // 3
    tile_h = int(tile_w * 0.84)
    canvas_h = header_h + sub_h + tile_h + footer_h
    sheet = Image.new("RGB", (canvas_w, canvas_h), BG)
    draw = ImageDraw.Draw(sheet)
    georgia = ["/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"]
    sans = ["/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    sans_bold = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    draw.text((margin, 42), title, font=_font(georgia, 64), fill="#3b3028")
    draw.text((margin + 2, 118), subtitle, font=_font(sans, 25), fill="#806f61")
    y = header_h + sub_h - 10
    for col, (name, img) in enumerate(tiles):
        img = img.resize((tile_w, tile_h), Image.LANCZOS)
        x = margin + col * (tile_w + gap)
        sheet.paste(img, (x, y))
        draw.text((x + 20, y + 16), name, font=_font(sans_bold, 21), fill="#8a7768")
    ext = mesh.extents
    foot = (f"size {ext[0]:.1f} × {ext[1]:.1f} × {ext[2]:.1f} mm  ·  watertight STL  ·  "
            "centered on print bed  ·  3D-print ready")
    draw.text((margin, canvas_h - footer_h + 20), foot, font=_font(sans, 23), fill="#806f61")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mask", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--name", default="brain_print")
    ap.add_argument("--title", default="Cat Brain")
    ap.add_argument("--subtitle", default="smooth, plump surface  ·  3D-print edition")
    ap.add_argument("--color", default="#d8b08a")
    ap.add_argument("--voxel-size", type=float, default=0.5)
    ap.add_argument("--sigma", type=float, default=2.5)
    ap.add_argument("--level", type=float, default=0.45)
    ap.add_argument("--taubin", type=int, default=25)
    ap.add_argument("--puff-mm", type=float, default=1.2)
    ap.add_argument("--puff-cycles", type=int, default=2)
    ap.add_argument("--puff-smooth", type=int, default=10)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--no-preview", action="store_true")
    args = ap.parse_args()

    mesh, info = build_mesh(args.mask, args.voxel_size, args.sigma, args.level, args.taubin,
                            args.puff_mm, args.puff_cycles, args.puff_smooth)
    mesh = bed_transform(mesh, args.scale)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    stl = args.out_dir / f"{args.name}.stl"
    mesh.export(str(stl))
    reloaded = trimesh.load_mesh(str(stl), process=True)
    report = {"scale": args.scale, "units": "mm", "params": info, "mesh": mesh_stats(reloaded),
              "file": stl.name, "file_size_mb": round(stl.stat().st_size / 1e6, 2)}
    (args.out_dir / f"{args.name}_stats.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if not args.no_preview:
        render_preview(reloaded, args.out_dir / f"{args.name}_preview.png", args.title, args.subtitle, args.color)


if __name__ == "__main__":
    main()
