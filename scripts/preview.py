"""Orthographic inspection views of the actual triangulated print, with a CPU ray caster."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh
from igl import embree
from matplotlib import get_data_path
from PIL import Image, ImageColor, ImageDraw, ImageFont

BACKGROUND = "#181b23"
TEXT = "#f4ede1"
MUTED = "#b3b6c2"
VIEWS = [
    ("OBLIQUE", (-1, 0.44, 0.93), (0, 0, 1)),
    ("TOP", (0, 0, 1), (0, 1, 0)),
    ("SIDE", (-1, 0, 0), (0, 0, 1)),
]


def unit(v):
    return np.asarray(v) / np.linalg.norm(v)


def render_tile(mesh, attrs, direction, up, color, size):
    # Fit the projected bounding box rather than a single anatomical axis.
    # Use the same world axes for every row, including oblique MRI volumes.
    eye = unit(direction)
    right = unit(np.cross(up, eye))
    basis = np.stack([right, np.cross(eye, right), eye], axis=1)
    points = mesh.vertices @ basis
    points -= (points.max(0) + points.min(0)) / 2
    width, height = size
    pixel = max(np.ptp(points[:, :2], axis=0) / (width, height)) * 1.08
    ys, xs = np.mgrid[:height, :width]
    start = np.empty((width * height, 3))
    start[:, 0] = (xs.ravel() - width / 2 + 0.5) * pixel
    start[:, 1] = (height / 2 - ys.ravel() - 0.5) * pixel
    start[:, 2] = 2 * points[:, 2].max()
    direction = np.broadcast_to([0., 0., -1.], start.shape).copy()
    hit = embree.line_mesh_intersection(start, direction, points, mesh.faces)
    active = hit[:, 0] >= 0
    if not active.any():
        raise ValueError("Empty preview")
    faces = mesh.faces[hit[active, 0].astype(int)]
    u, v = hit[active, 1:].T
    weights = np.column_stack([1 - u - v, u, v])
    data = np.einsum("ij,ijk->ik", weights, attrs[faces])
    n = data[:, :3] @ basis
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-8)
    visibility = np.clip(1 - data[:, 3], 0, 1)
    key = np.maximum(n @ unit([-0.46, 0.72, 0.52]), 0)
    fill = np.maximum(n @ unit([0.82, 0.12, 0.48]), 0)
    edge = np.maximum(n @ unit([0.35, 0.88, -0.33]), 0)
    highlight = np.maximum(n @ unit([-0.31, 0.46, 0.82]), 0)**30
    shade = (0.27 + 0.69 * key + 0.24 * fill) * (0.27 + 0.73 * visibility)
    rgb = shade[:, None] * (np.array(ImageColor.getrgb(color)) / 255) ** 2.2
    rgb += ((0.13 * highlight + 0.17 * edge**3) * visibility)[:, None]
    pixels = np.full((width * height, 3), ImageColor.getrgb(BACKGROUND), dtype=np.uint8)
    pixels[active] = (255 * np.clip(rgb, 0, 1)**(1 / 2.2)).astype(np.uint8)
    return Image.fromarray(pixels.reshape(height, width, 3))


def font(size, kind="Sans"):
    path = Path(get_data_path()) / "fonts" / "ttf" / f"DejaVu{kind}.ttf"
    return ImageFont.truetype(str(path), size=size)


def render_sheet(models: dict[str, trimesh.Trimesh], path: Path, *, title: str,
                 subtitle: str | None = None, color: str | None = None):
    width, margin, gap = 2160, 84, 30
    tile_w = (width - 2 * margin - 2 * gap) // 3
    tile_h = 550
    row_h, top = tile_h + 150, 172
    sheet = Image.new("RGB", (width, top + row_h * len(models) + 42), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    draw.text((margin, 27), title, fill=TEXT, font=font(62, "Serif"))
    draw.text((margin, 114), subtitle or "STL inspection   /   orthographic views   /   dimensions in mm",
              font=font(24), fill=MUTED)
    draw.text((width - margin, 64), "CATSURFER", font=font(26, "Sans-Bold"), fill=TEXT, anchor="rm")
    for index, (key, mesh) in enumerate(models.items()):
        y = top + index * row_h
        draw.line((margin, y, width - margin, y), fill="#414551", width=2)
        is_pair = key.endswith("_both")
        label = {"both": "Cortical surface", "joined": "Joined cortex",
                 "whole": "Whole brain"}.get(key.split("_")[-1], "Segmentation")
        tint = color or ("#f4ad98" if is_pair else "#eccbaa")
        draw.text((margin, y + 19), label, font=font(30, "Sans-Bold"), fill=tint)
        size = " × ".join(f"{s:.2f}" for s in mesh.extents)
        parts = "2 shells" if mesh.body_count == 2 else "1 shell"
        draw.text((width - margin, y + 40), f"{size} mm     /     {parts}",
                  font=font(25), fill=TEXT, anchor="rm")
        # Compute occlusion only once per mesh. Smooth the sampled values over
        # the one-ring neighborhood, never the positions used for projection.
        normals = mesh.vertex_normals
        origin = mesh.vertices + normals * (mesh.extents.max() * 1e-5)
        ao = embree.ambient_occlusion(mesh.vertices, mesh.faces, origin, normals, 48)
        lap = trimesh.smoothing.laplacian_calculation(mesh)
        attrs = np.column_stack((normals, lap @ (lap @ ao)))
        for col, (caption, direction, up) in enumerate(VIEWS):
            x = margin + col * (tile_w + gap)
            tile = render_tile(mesh, attrs, direction, up, tint, (tile_w * 2, tile_h * 2))
            sheet.paste(tile.resize((tile_w, tile_h), Image.Resampling.LANCZOS), (x, y + 70))
            draw.text((x + tile_w / 2, y + row_h - 40), caption, font=font(20, "SansMono"),
                      fill=MUTED, anchor="mm")
    sheet.save(path)
