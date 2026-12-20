#!/usr/bin/env python3
"""Export FreeSurfer pial surfaces and a brain-mask isosurface to 3D-printable STL.

Outputs (mm units, centered on the print bed, z >= 0):
  <out>/cat_cortex_pial_lh.stl
  <out>/cat_cortex_pial_rh.stl
  <out>/cat_cortex_pial_both.stl
  <out>/cat_brain_whole.stl
  <out>/mesh_stats.json
  <out>/printable_preview.png
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import nibabel as nib
import numpy as np
import trimesh
from nibabel.freesurfer.io import read_geometry
from scipy import ndimage as ndi
from skimage import measure

BG = "#f4eee5"
CORTEX_COLOR = "#d9957f"
WHOLE_COLOR = "#d8b08a"


def as_trimesh(vertices: np.ndarray, faces: np.ndarray) -> trimesh.Trimesh:
    mesh = trimesh.Trimesh(vertices=np.asarray(vertices, dtype=np.float64),
                           faces=np.asarray(faces, dtype=np.int64), process=True)
    mesh.remove_unreferenced_vertices()
    mesh.update_faces(mesh.unique_faces())
    mesh.update_faces(mesh.nondegenerate_faces())
    trimesh.repair.fix_winding(mesh)
    trimesh.repair.fix_inversion(mesh)
    if not mesh.is_watertight:
        trimesh.repair.fill_holes(mesh)
        trimesh.repair.fix_winding(mesh)
    trimesh.repair.fix_normals(mesh)
    return mesh


def load_fs_surface(path: Path) -> trimesh.Trimesh:
    vertices, faces = read_geometry(str(path))
    return as_trimesh(vertices, faces)


def taubin(mesh: trimesh.Trimesh, iterations: int, lamb: float = 0.5, nu: float = 0.53) -> None:
    if iterations > 0:
        trimesh.smoothing.filter_taubin(mesh, lamb=lamb, nu=nu, iterations=iterations)


def optimize_cortex(mesh: trimesh.Trimesh, puff_mm: float, presmooth_iters: int,
                    smooth_iters: int, puff_cycles: int = 3) -> trimesh.Trimesh:
    trimesh.repair.fix_normals(mesh)
    taubin(mesh, presmooth_iters)
    trimesh.repair.fix_normals(mesh)
    cycles = max(1, int(puff_cycles))
    if puff_mm or smooth_iters:
        per_puff = float(puff_mm) / cycles
        if cycles == 1:
            schedule = [smooth_iters]
        else:
            base = smooth_iters // 4
            schedule = [base] * (cycles - 1) + [smooth_iters - base * (cycles - 1)]
        for n in schedule:
            if per_puff:
                trimesh.repair.fix_normals(mesh)
                mesh.vertices = mesh.vertices + mesh.vertex_normals * per_puff
            taubin(mesh, n)
            trimesh.repair.fix_normals(mesh)
    trimesh.repair.fix_normals(mesh)
    trimesh.repair.fix_inversion(mesh)
    if not mesh.is_watertight:
        trimesh.repair.fill_holes(mesh)
        trimesh.repair.fix_winding(mesh)
    return mesh


def mask_to_mesh(path: Path, step_size: int = 1, smooth_iters: int = 14,
                 smooth_sigma: float = 1.4, level: float = 0.44) -> trimesh.Trimesh:
    img = nib.load(str(path))
    vol = np.asarray(img.dataobj) > 0.5
    pad = 5
    vol = np.pad(vol, pad, mode="constant").astype(np.float32)
    if smooth_sigma > 0:
        vol = ndi.gaussian_filter(vol, sigma=smooth_sigma, mode="constant")
    verts, faces, _, _ = measure.marching_cubes(
        vol, level=level, spacing=(1.0, 1.0, 1.0), step_size=step_size
    )
    verts = verts - pad
    world = nib.affines.apply_affine(img.affine, verts)
    mesh = as_trimesh(world, faces)
    taubin(mesh, smooth_iters)
    trimesh.repair.fix_normals(mesh)
    trimesh.repair.fix_inversion(mesh)
    return mesh


def bed_transform(mesh: trimesh.Trimesh, center_xy: np.ndarray | None, scale: float):
    v = np.asarray(mesh.vertices, dtype=np.float64).copy()
    if center_xy is None:
        center_xy = np.array([(v[:, 0].min() + v[:, 0].max()) / 2,
                              (v[:, 1].min() + v[:, 1].max()) / 2])
    v[:, 0] -= center_xy[0]
    v[:, 1] -= center_xy[1]
    v[:, 2] -= v[:, 2].min()
    v *= scale
    out = trimesh.Trimesh(vertices=v, faces=np.asarray(mesh.faces), process=False)
    trimesh.repair.fix_normals(out)
    return out, center_xy


def stats(mesh: trimesh.Trimesh) -> dict:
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
        "bounds_mm": [[round(float(x), 2) for x in row] for row in mesh.bounds],
    }


def _load_font(paths: list[str], size: int, index: int = 0):
    from PIL import ImageFont

    for p in paths:
        try:
            return ImageFont.truetype(p, size=size, index=index)
        except Exception:
            continue
    return ImageFont.load_default()


def _pv_poly(mesh: trimesh.Trimesh):
    import pyvista as pv

    faces = np.c_[np.full(len(mesh.faces), 3, dtype=np.int64), np.asarray(mesh.faces)].ravel()
    return pv.PolyData(np.asarray(mesh.vertices, dtype=np.float32), faces)


def _render_tile_pv(mesh: trimesh.Trimesh, view: str, color: str, size=(1000, 840)):
    import pyvista as pv
    from PIL import Image

    pv.OFF_SCREEN = True
    m = _pv_poly(mesh)
    m.translate(-np.array(m.center), inplace=True)
    b = m.bounds
    dx, dy, dz = b[1] - b[0], b[3] - b[2], b[5] - b[4]
    if view == "oblique":
        span = 1.05 * max(dx, dy, dz)
        cam, up = (-0.55, -0.65, 0.45), (0, 0, 1)
        cam = tuple(2.15 * span * c / np.linalg.norm([-0.55, -0.65, 0.45]) for c in cam)
    elif view == "dorsal":
        span = 1.08 * max(dx, dy)
        cam, up = (0, 0, 2.15 * span), (0, -1, 0)
    else:
        span = 1.08 * max(dx, dz)
        cam, up = (0, 2.15 * span, 0), (0, 0, 1)
    pl = pv.Plotter(off_screen=True, window_size=size, lighting="three lights")
    pl.set_background(BG)
    pl.enable_anti_aliasing("ssaa")
    pl.add_mesh(m, color=color, smooth_shading=True, specular=0.22, specular_power=25,
                diffuse=0.9, ambient=0.2)
    pl.camera_position = [cam, (0, 0, 0), up]
    pl.show(auto_close=False)
    arr = pl.screenshot(return_img=True)
    pl.close()
    return Image.fromarray(arr).convert("RGB")


def render_preview_pv(meshes: dict[str, trimesh.Trimesh], out_png: Path) -> None:
    from PIL import Image, ImageDraw

    rows = []
    if "cat_cortex_pial_both" in meshes:
        rows.append(("cat_cortex_pial_both", CORTEX_COLOR, "CORTICAL SURFACE",
                     "sculpt edition  ·  3-cycle fuller + Taubin smoothing  ·  left + right hemispheres"))
    if "cat_brain_whole" in meshes:
        rows.append(("cat_brain_whole", WHOLE_COLOR, "WHOLE BRAIN",
                     "cerebrum  ·  cerebellum  ·  brainstem  ·  smooth, slightly full isosurface"))
    if not rows:
        return

    views = [("oblique", "THREE-QUARTER"), ("dorsal", "DORSAL"), ("anterior", "ANTERIOR")]
    canvas_w, margin, gap, header_h, section_h, footer_h = 2400, 60, 24, 160, 58, 70
    tile_w = (canvas_w - 2 * margin - 2 * gap) // 3
    tile_h = int(tile_w * 0.83)
    canvas_h = header_h + len(rows) * (section_h + tile_h + 18) + footer_h
    sheet = Image.new("RGB", (canvas_w, canvas_h), BG)
    draw = ImageDraw.Draw(sheet)

    georgia = ["/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"]
    sans = ["/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    sans_bold = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    f_title = _load_font(georgia, 66)
    f_sub = _load_font(sans, 27)
    f_section = _load_font(georgia, 31)
    f_section_sub = _load_font(sans, 23)
    f_view = _load_font(sans_bold, 21)
    f_foot = _load_font(sans, 23)

    title = "CATLAS Cat Brain"
    draw.text((margin, 42), title, font=f_title, fill="#3b3028")
    draw.text((margin + 2, 122), "3D-printable surface reconstruction  ·  CATLAS 7 T template",
              font=f_sub, fill="#806f61")

    y = header_h
    for key, color, section, section_sub in rows:
        draw.text((margin, y + 12), section, font=f_section, fill="#3b3028")
        sec_w = draw.textlength(section, font=f_section)
        draw.text((margin + sec_w + 22, y + 18), section_sub, font=f_section_sub, fill="#8a7768")
        y += section_h
        for col, (view, vlabel) in enumerate(views):
            img = _render_tile_pv(meshes[key], view, color)
            img = img.resize((tile_w, tile_h), Image.LANCZOS)
            x = margin + col * (tile_w + gap)
            sheet.paste(img, (x, y))
            draw.text((x + 20, y + 16), vlabel, font=f_view, fill="#8a7768")
        y += tile_h + 18

    whole = meshes.get("cat_brain_whole")
    if whole is not None:
        ext = whole.extents
        foot = (f"actual size {ext[0]:.1f} × {ext[1]:.1f} × {ext[2]:.1f} mm  ·  "
                "watertight STL  ·  centered on print bed  ·  3D-print ready")
    else:
        foot = "watertight STL  ·  centered on print bed  ·  3D-print ready"
    draw.text((margin, canvas_h - footer_h + 20), foot, font=f_foot, fill="#806f61")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)


def render_preview_mpl(meshes: dict[str, trimesh.Trimesh], out_png: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    views = [
        ("oblique", lambda v: v[:, [1, 2, 0]]),
        ("dorsal", lambda v: v[:, [0, 1, 2]]),
        ("anterior", lambda v: v[:, [0, 2, 1]]),
    ]
    nrows = len(meshes)
    fig = plt.figure(figsize=(15, 5 * nrows))
    for row, (name, mesh) in enumerate(meshes.items()):
        v, f = np.asarray(mesh.vertices), np.asarray(mesh.faces)
        for col, (vname, fn) in enumerate(views):
            ax = fig.add_subplot(nrows, 3, row * 3 + col + 1, projection="3d")
            tri = fn(v)[f]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            light = np.array([0.35, 0.45, 0.82])
            light = light / np.linalg.norm(light)
            shade = np.clip(0.28 + 0.72 * np.abs(n @ light), 0, 1)
            coll = Poly3DCollection(tri, facecolors=np.c_[shade, shade, shade * 0.96, np.ones_like(shade)],
                                    edgecolors="none", antialiased=False)
            ax.add_collection3d(coll)
            lo, hi = fn(v).min(0), fn(v).max(0)
            pad = 0.08 * max(hi - lo)
            ax.set_xlim(lo[0] - pad, hi[0] + pad)
            ax.set_ylim(lo[1] - pad, hi[1] + pad)
            ax.set_zlim(lo[2] - pad, hi[2] + pad)
            ax.set_box_aspect((hi - lo) / max(hi - lo))
            ax.view_init(elev=22, azim=55 if name.endswith("_lh") else -55)
            ax.set_title(f"{name} — {vname}")
            ax.set_axis_off()
    fig.suptitle("CATLAS cat brain: 3D-printable meshes (mm, centered, z>=0)", y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.975))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=130)
    plt.close(fig)


def render_preview(meshes: dict[str, trimesh.Trimesh], out_png: Path) -> None:
    try:
        render_preview_pv(meshes, out_png)
    except Exception as exc:
        print(f"PyVista preview failed ({exc}); falling back to matplotlib.")
        render_preview_mpl(meshes, out_png)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subject-dir", type=Path, required=True,
                    help="precon_all subject dir containing surf/lh.pial and surf/rh.pial")
    ap.add_argument("--brain-mask", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, default=Path("exports"))
    ap.add_argument("--scale", type=float, default=1.0, help="uniform scale (1.0 = true cat size in mm)")
    ap.add_argument("--puff-mm", type=float, default=2.4,
                    help="total outward offset of pial surface in mm, split across puff cycles (0 = raw pial)")
    ap.add_argument("--puff-cycles", type=int, default=3,
                    help="alternate outward puff and Taubin smoothing cycles")
    ap.add_argument("--cortex-presmooth", type=int, default=0)
    ap.add_argument("--cortex-smooth", type=int, default=40)
    ap.add_argument("--whole-sigma", type=float, default=1.4)
    ap.add_argument("--whole-level", type=float, default=0.44,
                    help="marching-cubes iso level on the smoothed mask (lower = fuller)")
    ap.add_argument("--whole-smooth", type=int, default=14)
    ap.add_argument("--skip-whole-brain", action="store_true")
    args = ap.parse_args()

    subj = args.subject_dir
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)

    lh_path, rh_path = subj / "surf" / "lh.pial", subj / "surf" / "rh.pial"
    meshes = {}
    raw_cortex = {}
    if lh_path.exists() and rh_path.exists():
        lh_raw = load_fs_surface(lh_path)
        rh_raw = load_fs_surface(rh_path)
        raw_cortex["lh"] = stats(lh_raw)
        raw_cortex["rh"] = stats(rh_raw)
        lh = optimize_cortex(lh_raw, args.puff_mm, args.cortex_presmooth, args.cortex_smooth, args.puff_cycles)
        rh = optimize_cortex(rh_raw, args.puff_mm, args.cortex_presmooth, args.cortex_smooth, args.puff_cycles)
        both = trimesh.util.concatenate([lh, rh])
        allv = np.vstack([lh.vertices, rh.vertices])
        cxy = np.array([(allv[:, 0].min() + allv[:, 0].max()) / 2,
                        (allv[:, 1].min() + allv[:, 1].max()) / 2])
        lh_t, _ = bed_transform(lh, cxy, args.scale)
        rh_t, _ = bed_transform(rh, cxy, args.scale)
        both_t, _ = bed_transform(both, cxy, args.scale)
        meshes["cat_cortex_pial_lh"] = lh_t
        meshes["cat_cortex_pial_rh"] = rh_t
        meshes["cat_cortex_pial_both"] = both_t
    else:
        print(f"WARNING: pial surfaces not found in {subj/'surf'} (looked for lh.pial, rh.pial)")

    if not args.skip_whole_brain and args.brain_mask.exists():
        whole = mask_to_mesh(args.brain_mask, step_size=1, smooth_iters=args.whole_smooth,
                             smooth_sigma=args.whole_sigma, level=args.whole_level)
        whole_t, _ = bed_transform(whole, None, args.scale)
        meshes["cat_brain_whole"] = whole_t

    all_stats = {
        "scale": args.scale,
        "units": "mm",
        "subject_dir": str(subj),
        "surface_style": {
            "cortex": {
                "base": "FreeSurfer pial surface",
                "puff_mm": args.puff_mm,
                "puff_cycles": args.puff_cycles,
                "taubin_presmooth_iters": args.cortex_presmooth,
                "taubin_smooth_iters": args.cortex_smooth,
            },
            "whole_brain": {
                "base": "brain mask marching cubes (0.5 mm grid)",
                "gaussian_sigma_vox": args.whole_sigma,
                "marching_cubes_level": args.whole_level,
                "taubin_smooth_iters": args.whole_smooth,
            },
            "cortex_raw_stats": raw_cortex,
            "note": "Puffed/smoothed cortex is a visual and print-optimized surface, not for morphometry.",
        },
        "meshes": {},
    }
    for name, mesh in meshes.items():
        stl = out / f"{name}.stl"
        mesh.export(str(stl))
        reloaded = trimesh.load_mesh(str(stl), process=True)
        all_stats["meshes"][name] = stats(reloaded)
        all_stats["meshes"][name]["file"] = stl.name
        all_stats["meshes"][name]["file_size_mb"] = round(stl.stat().st_size / 1e6, 2)
        print(f"{name}: {all_stats['meshes'][name]}")

    (out / "mesh_stats.json").write_text(json.dumps(all_stats, indent=2))
    if meshes:
        render_preview(meshes, out / "printable_preview.png")


if __name__ == "__main__":
    main()
