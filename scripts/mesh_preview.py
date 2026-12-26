"""Pack a display-only copy of an STL for the offline WebGL viewer."""
from __future__ import annotations

import base64
from pathlib import Path

import numpy as np
import pyvista as pv
import trimesh
from igl import embree


def display_mesh(source: trimesh.Trimesh) -> trimesh.Trimesh:
    """Use 16-bit indices without losing a hemisphere or introducing a hole."""
    if len(source.faces) <= 65_000:
        return source
    poly = pv.PolyData.from_regular_faces(source.vertices, source.faces)
    for target in (65_000, 95_000):
        if len(source.faces) <= target:
            return source
        low = poly.decimate(1 - target / len(source.faces), volume_preservation=True)
        mesh = trimesh.Trimesh(low.points, low.regular_faces, process=False)
        if (mesh.is_volume and mesh.body_count == source.body_count
                and mesh.euler_number == source.euler_number
                and np.isclose(mesh.volume, source.volume, rtol=0.02)):
            return mesh
    raise ValueError("Could not simplify this mesh faithfully. Omit --interactive to link the original files")


def pack(path: Path, saved: dict) -> dict:
    source = trimesh.load_mesh(path, process=False)
    source.merge_vertices()
    if (not source.is_volume or len(source.faces) != saved["faces"]
            or source.body_count != saved["components"]
            or not np.allclose(source.extents, saved["extents_mm"], atol=1e-5)):
        raise ValueError(f"{path.name} differs from the report. Verify or regenerate the export")
    mesh = display_mesh(source)
    if len(mesh.vertices) > 65_535:
        raise ValueError(f"Too many vertices in the interactive preview for {path.name}")
    normals = mesh.vertex_normals
    span = float(mesh.extents.max())
    origin = mesh.vertices + normals * (span * 1e-5)
    occlusion = embree.ambient_occlusion(mesh.vertices, mesh.faces, origin, normals, 48)
    visibility = 1 - trimesh.smoothing.laplacian_calculation(mesh) @ occlusion
    # One interleaved 10-byte vertex, followed by a triangle index array.
    # The browser normalizes these integers directly in the vertex shader.
    packed = np.empty(len(mesh.vertices), dtype=[("xyz", "<i2", 3), ("normal_light", "i1", 4)])
    packed["xyz"] = np.rint((mesh.vertices - mesh.bounds.mean(0)) * (65534 / span))
    packed["normal_light"] = np.rint(np.column_stack((normals, visibility)) * 127)
    raw = packed.tobytes() + np.asarray(mesh.faces, dtype="<u2").tobytes()
    return {"vertices": len(mesh.vertices), "bytes": base64.b64encode(raw).decode("ascii")}
