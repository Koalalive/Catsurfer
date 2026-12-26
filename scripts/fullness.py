"""Recover rounded gyri from the original surfaces on a fixed print mesh."""
from __future__ import annotations

import igl
import numpy as np
import trimesh
from igl.copyleft.cgal import remesh_self_intersections
from mesh_core import Mesh


def _offsets(mesh: Mesh, source: Mesh, limit: float) -> tuple[np.ndarray, np.ndarray]:
    """Distribute signed pial samples onto the nearby, similarly facing sheet."""
    samples = source.triangles_center
    squared, faces, nearest = igl.point_mesh_squared_distance(samples, mesh.vertices, mesh.faces)
    normals = mesh.face_normals[faces]
    distance = np.einsum("ij,ij->i", samples - nearest, normals).clip(-limit, limit)
    alignment = np.einsum("ij,ij->i", source.face_normals, normals)
    # Opposite banks and deeply buried faces (including a fused medial wall)
    # must not pull on the visible surface. Use area to handle uneven sampling.
    weights = source.area_faces * np.clip(2 * alignment, 0, 1)
    weights *= np.clip(2 - np.sqrt(squared) / limit, 0, 1)

    def distribute(values):
        mass = np.bincount(faces, weights=weights * values, minlength=len(mesh.faces))
        return np.bincount(mesh.faces.ravel(), weights=mass.repeat(3), minlength=len(mesh.vertices))

    field = np.column_stack((mesh.vertex_normals, distribute(1), distribute(np.maximum(distance, 0)),
                             distribute(np.minimum(distance, 0))))
    neighbors = trimesh.smoothing.laplacian_calculation(mesh)
    # Smooth along the mesh, without blurring across gaps. Leaving the averaged
    # normals short damps the displacement at sharp bends and thin features.
    for _ in range(14):
        field = 0.4 * field + 0.6 * (neighbors @ field)
    support = field[:, 3]
    floor = max(0.08 * support.mean(), np.finfo(float).tiny)
    direction = field[:, :3] / np.maximum(support[:, None], floor)
    return direction * field[:, 4:5], direction * field[:, 5:6]


def _balanced_step(mesh: Mesh, source: Mesh, limit: float, target: float) -> np.ndarray:
    """Reduce one sign of the correction if the full fit would miss the volume target."""
    outward, inward = _offsets(mesh, source, limit)
    trial = mesh.copy()
    trial.vertices = mesh.vertices + outward + inward
    volume = trial.volume
    fixed, variable = (inward, outward) if volume > target else (outward, inward)
    trial.vertices = mesh.vertices + fixed
    baseline = trial.volume
    if volume == baseline:
        return fixed
    # A bounded secant estimate. Never amplify the measured displacements
    # or stretch a region with no supporting surface data to match a volume.
    return fixed + np.clip((target - baseline) / (volume - baseline), 0, 1) * variable


def _safe(original: Mesh, result: Mesh) -> bool:
    return (result.is_volume
            and (np.einsum("ij,ij->i", original.face_normals, result.face_normals) > 0).all()
            and result.face_adjacency_angles.max() < np.deg2rad(155)
            and not len(remesh_self_intersections(result.vertices, result.faces,
                                                   detect_only=True, first_only=True)[2]))


def restore_fullness(mesh: Mesh, source: Mesh, pitch: float, amount: float,
                     overlap: float = 0) -> tuple[Mesh, dict]:
    """Bring a relaxed cortex closer to its pial reference, before print scaling."""
    target = source.volume - overlap
    limit = 5 * pitch  # 2.5 control-grid intervals in native coordinates
    step = _balanced_step(mesh, source, limit, target)
    for strength in (amount, amount / 2, amount / 4):
        result = mesh.copy()
        result.vertices = mesh.vertices + strength * step
        if _safe(mesh, result):
            break
    else:
        result, strength = mesh, 0.0
    return result, {
        "applied": strength,
        "max_displacement_mm": round(float(np.linalg.norm(result.vertices - mesh.vertices, axis=1).max()), 6),
        "target_volume_mm3": round(float(target), 5),
        "control_volume_before_mm3": round(float(mesh.volume), 5),
        "control_volume_after_mm3": round(float(result.volume), 5),
    }
