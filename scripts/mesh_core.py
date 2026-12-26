"""Physical coordinates, smoothing and round-trip STL checks shared by the CLIs."""
from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import igl
import nibabel as nib
import numpy as np
import pyvista as pv
import trimesh
from igl.copyleft.cgal import intersect_other, remesh_self_intersections
from scipy import ndimage as ndi
from skimage.measure import marching_cubes

Mesh = trimesh.Trimesh
# Bound memory *before* allocation, especially for a head scan or a typo in voxel size.
MAX_SAMPLES = 48_000_000


def positive(value: str) -> float:
    x = float(value)
    if not math.isfinite(x) or x <= 0:
        raise argparse.ArgumentTypeError("expected a finite positive number")
    return x


def nonnegative(value: str) -> float:
    x = float(value)
    if not math.isfinite(x) or x < 0:
        raise argparse.ArgumentTypeError("expected a finite non-negative number")
    return x


def safe_name(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", value):
        raise argparse.ArgumentTypeError("use a short name containing letters, digits, _ or -")
    return value


def labels(value: str) -> tuple[int, ...]:
    ids = tuple(sorted({int(s) for s in value.split(",")}))
    if not ids or ids[0] < 1:
        raise argparse.ArgumentTypeError("expected comma-separated positive integer labels")
    return ids


def mm_affine(img) -> np.ndarray:
    unit = img.header.get_xyzt_units()[0] if hasattr(img.header, "get_xyzt_units") else "mm"
    affine = np.array(img.affine, dtype=float, copy=True)
    affine[:3] *= {"meter": 1000, "micron": 0.001, "mm": 1, "unknown": 1}[unit]
    if not np.isfinite(affine).all() or np.linalg.matrix_rank(affine[:3, :3]) != 3:
        raise ValueError("Invalid spatial affine")
    return affine


@dataclass
class Mask:
    data: np.ndarray
    affine: np.ndarray

    @property
    def bounds(self):
        # Include every corner, even with flipped, oblique or sheared voxels.
        corners = np.indices((2, 2, 2)).reshape(3, -1).T * self.data.shape - 0.5
        world = nib.affines.apply_affine(self.affine, corners)
        return np.array([world.min(0), world.max(0)])

    def sample(self, grid: Grid) -> np.ndarray:
        target = np.eye(4)
        target[:3, :3] *= grid.pitch
        target[:3, 3] = grid.origin
        return ndi.affine_transform(
            self.data, np.linalg.solve(self.affine, target), output_shape=grid.shape,
            output=np.float32, order=1, mode="grid-constant", prefilter=False
        ) >= 0.5


def load_mask(path: Path, selected: tuple[int, ...] | None = None) -> Mask:
    """Crop to foreground with a translated affine to keep the absolute position."""
    img = nib.load(path)
    if len(img.shape) != 3:
        raise ValueError("Expected one 3-D mask or integer label map")
    aff = mm_affine(img)
    values = np.asanyarray(img.dataobj)
    if values.dtype.kind not in "biuf" or not np.isfinite(values).all():
        raise ValueError("Mask must contain only finite real values")
    if selected is None:
        mask = values > 0.5
    else:
        if values.dtype.kind == "f" and not np.equal(values, np.rint(values)).all():
            raise ValueError("Label selection requires an integer-valued segmentation")
        # Slabs avoid the large temporaries of np.isin on high-resolution atlases.
        mask = np.empty(values.shape, dtype=bool)
        missing = set(selected)
        for start in range(0, values.shape[2], 16):
            sl = np.s_[:, :, start:start + 16]
            mask[sl] = np.isin(values[sl], selected)
            if missing:
                missing.difference_update(np.unique(values[sl][mask[sl]]))
        if missing:
            raise ValueError(f"Missing labels {sorted(missing)}. Check the atlas version and label table")
    del values
    if not mask.any():
        raise ValueError("Empty mask. Check foreground labels or threshold (> 0.5)")
    roi = ndi.find_objects(mask, max_label=1)[0]
    aff[:3, 3] = nib.affines.apply_affine(aff, [s.start for s in roi])
    return Mask(mask[roi].copy(), aff)


def as_mesh(vertices, faces) -> Mesh:
    v = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(faces)
    if (v.ndim != 2 or v.shape[1] != 3 or not np.isfinite(v).all() or
            f.ndim != 2 or f.shape[1] != 3 or not f.size or f.dtype.kind not in "iu" or
            f.min() < 0 or f.max() >= len(v)):
        raise ValueError("Invalid vertex coordinates or triangle indices")
    mesh = Mesh(v, f, process=True)
    mesh.update_faces(mesh.unique_faces() & mesh.nondegenerate_faces())
    mesh.remove_unreferenced_vertices()
    if not mesh.is_watertight:
        trimesh.repair.fill_holes(mesh)
    if mesh.is_empty or not mesh.is_watertight:
        raise ValueError("Input surface must be closed. Supply a complete pial surface or mask")
    mesh.fix_normals(multibody=True)
    return mesh


def load_surface(path: Path, orig: Path | None = None) -> tuple[Mesh, str]:
    """Read one surface in mm. FreeSurfer stores vertices in surface RAS."""
    name = path.name.lower()
    if name.endswith((".gii", ".gii.gz")):
        arrays = nib.load(path).darrays
        points = [a for a in arrays if a.intent == 1008]  # NIFTI_INTENT_POINTSET
        triangles = [a for a in arrays if a.intent == 1009]
        if len(points) != 1 or len(triangles) != 1:
            raise ValueError("GIFTI needs one POINTSET and one TRIANGLE array")
        # GIFTI point coordinates are the native surface. A transform can be an
        # optional registration to an atlas, which would change physical size.
        return as_mesh(points[0].data, triangles[0].data), "GIFTI native mm"
    if name.endswith((".stl", ".ply", ".obj")):
        m = trimesh.load_mesh(path, process=False)
        return as_mesh(m.vertices, m.faces), "mesh native mm"
    vertices, faces = nib.freesurfer.io.read_geometry(str(path))
    frame = "FreeSurfer surface RAS"
    if orig is not None and orig.is_file():
        img = nib.load(orig)
        to_scanner = img.affine @ np.linalg.inv(img.header.get_vox2ras_tkr())
        vertices = nib.affines.apply_affine(to_scanner, vertices)
        frame = "scanner RAS via orig.mgz"
    return as_mesh(vertices, faces), frame


@dataclass
class Grid:
    origin: np.ndarray
    pitch: float
    shape: tuple[int, int, int]

    @classmethod
    def covering(cls, sources, resolution: int, sigma: float, puff_mm: float,
                 voxel_size: float | None = None) -> Grid:
        bounds = np.asarray([s.bounds for s in sources])
        lo = bounds[:, 0].min(0)
        span = bounds[:, 1].max(0) - lo
        pitch = voxel_size if voxel_size is not None else float(span.max()) / resolution
        if (not np.isfinite(span).all() or span.min() <= 0 or not math.isfinite(pitch) or pitch <= 0
                or not 0 <= sigma < 1e4 or not 0 <= puff_mm / pitch < MAX_SAMPLES
                or float(span.max()) / pitch > MAX_SAMPLES):
            raise ValueError("Invalid physical size or voxel spacing")
        # Keep the sampling phase fixed as the Gaussian padding changes.
        pad = (4 + math.ceil(4 * sigma + puff_mm / pitch)) | 1
        shape = tuple(math.ceil(float(s) / pitch) + 2 * pad + 1 for s in span)
        if math.prod(shape) > MAX_SAMPLES:
            raise ValueError("Sampling grid too large. Reduce resolution, sigma or offset, or increase voxel size")
        return cls(lo - pad * pitch, pitch, shape)

    def sample(self, source: Mesh | Mask) -> np.ndarray:
        if isinstance(source, Mask):
            voxels = source.sample(self)
        else:
            ref = pv.ImageData(dimensions=self.shape, spacing=(self.pitch,) * 3, origin=self.origin)
            poly = pv.PolyData.from_regular_faces(source.vertices, source.faces)
            raster = poly.voxelize_binary_mask(reference_volume=ref)
            voxels = np.asarray(raster.active_scalars).reshape(self.shape, order="F").astype(bool)
        if not voxels.any():
            raise ValueError("No foreground on the sampling grid. Check units, transforms or resolution")
        return voxels


def separate(left: np.ndarray, right: np.ndarray, sigma: float) -> tuple[np.ndarray, np.ndarray]:
    """Split overlap locally along the smooth interface, without assuming a sagittal axis."""
    if (left & right).sum() > 0.5 * min(left.sum(), right.sum()):
        raise ValueError("The two hemispheres largely coincide. Check input files and common frame")
    balance = ndi.gaussian_filter(left.astype(np.float32) - right, sigma=max(2 * sigma, 1))
    return left & (balance > 0), right & (balance <= 0)


def surface_density(mesh: Mesh, grid: Grid, sigma: float) -> np.ndarray:
    """Measure how much pial surface lies near each voxel, including narrow folds."""
    # Splat the area of four quadrature samples per triangle. Weight by area
    # rather than vertex count so dense patches of tessellation don't cut grooves.
    mass = np.zeros(grid.shape, dtype=np.float32)
    for start in range(0, len(mesh.faces), 30_000):
        tri = mesh.triangles[start:start + 30_000]
        center = tri.mean(axis=1)
        samples = np.column_stack((center, (tri + center[:, None]).reshape(-1, 9) * 0.5))
        pos = (samples.reshape(-1, 3) - grid.origin) / grid.pitch
        area = np.repeat(mesh.area_faces[start:start + len(tri)] / (4 * grid.pitch**2), 4)
        indices = np.floor(pos).astype(np.int32)
        frac = pos - indices
        for corner in np.ndindex((2, 2, 2)):
            weight = np.where(corner, frac, 1 - frac).prod(axis=1)
            np.add.at(mass, tuple((indices + corner).T), area * weight)
    # The Gaussian integral over a single flat sheet becomes approximately 1.
    ndi.gaussian_filter(mass, sigma, output=mass, mode="constant")
    mass *= sigma * math.sqrt(2 * math.pi)
    return mass


def smooth(mesh: Mesh, passes: int) -> None:
    """Relax irregular triangles. Compensate shrinkage about this mesh, not the origin."""
    if not passes:
        return
    initial = mesh.volume
    trimesh.smoothing.filter_laplacian(mesh, lamb=0.54, iterations=passes, volume_constraint=False)
    if mesh.volume <= 0 or initial <= 0:
        raise ValueError("Surface collapsed during smoothing")
    center = mesh.bounds.mean(0)
    mesh.vertices = center + (mesh.vertices - center) * np.cbrt(initial / mesh.volume)


def mesh_from_volume(mask: np.ndarray, grid: Grid, sigma: float, level: float, passes: int,
                     puff_mm: float = 0, max_parts: int = 1,
                     density: np.ndarray | None = None,
                     seam: np.ndarray | None = None, smooth_seam: bool = False) -> tuple[Mesh, dict]:
    if not 0 < level < 1 or not mask.any():
        raise ValueError("Need a nonempty volume and a level strictly between 0 and 1")
    # An offset in the volume cannot fold the surface back through narrow sulci
    # as independently moving vertices along normals can.
    solid = ndi.binary_fill_holes(mask)
    if puff_mm:
        solid = ndi.distance_transform_edt(~solid) <= puff_mm / grid.pitch
    field = ndi.gaussian_filter(solid.astype(np.float32), sigma, mode="constant")
    if density is not None:
        # Opposed banks of a sulcus can be closer than the filter width.
        # Increase the local threshold there, with a cap to protect the core.
        cap = 0.85 - level
        if seam is not None:
            cap *= 1 - seam
        field -= np.clip(0.65 * (density - 0.96), 0, cap)
    if field.max() <= level:
        raise ValueError("Mask vanished. Reduce smoothing or increase resolution")
    # Sample every second point for the control mesh, then subdivide after
    # relaxation. Keep the finer sampling grid for the low-pass filter.
    field = field[::2, ::2, ::2]
    if smooth_seam and seam is not None:
        # Confine the wider filter to the vicinity of the two medial walls.
        # Linear fade below 20% overlap keeps the lateral folds unchanged.
        overlap = ndi.gaussian_filter(seam[::2, ::2, ::2], sigma / 2)
        blend = np.clip(overlap * 5, 0, 1)
        field = field + blend * (ndi.gaussian_filter(field, sigma) - field)
    result, removed = _contour(field, level, grid, passes, max_parts)
    # Very thin bridges in a labelled cortical ribbon can fold under relaxation.
    # Recontour only if a near-fold or an actual crossing is detected. The final
    # serialized STL must still pass the independent intersection test.
    repaired = (result.face_adjacency_angles.max() > np.deg2rad(155) or
                len(remesh_self_intersections(result.vertices, result.faces, detect_only=True,
                                              first_only=True)[2]) > 0)
    if repaired:
        clean = ndi.binary_fill_holes(field >= level)
        regular = ndi.gaussian_filter(clean.astype(np.float32), 0.9, mode="constant")
        result, removed = _contour(regular, 0.50, grid, passes, max_parts)
    return result, {
        "components_kept": int(result.body_count),
        "small_shells_removed": removed,
        "recontoured": bool(repaired),
        "foreground_mm3": round(float(mask.sum()) * grid.pitch**3, 5),
    }


def _contour(field: np.ndarray, level: float, grid: Grid, passes: int,
             max_parts: int) -> tuple[Mesh, int]:
    if field.max() <= level:
        raise ValueError("No surface at this sampling resolution. Increase resolution or reduce smoothing")
    v, f, _, _ = marching_cubes(field, level, allow_degenerate=False)
    mesh = as_mesh(v.astype(float) * (2 * grid.pitch) + grid.origin, f)
    parts = [mesh] if mesh.body_count == 1 else sorted(
        mesh.split(only_watertight=False, repair=False), key=lambda m: abs(m.volume), reverse=True
    )
    # Only discard small segmentation islands. Never silently lose a hemisphere.
    keep = [m for m in parts if abs(m.volume) >= 0.01 * abs(parts[0].volume)]
    if len(keep) > max_parts:
        raise ValueError(f"Found {len(keep)} substantial shells. Check labels and smoothing or supply separate masks")
    for m in keep:
        smooth(m, passes)
    result = keep[0] if len(keep) == 1 else trimesh.util.concatenate(keep)
    return result, len(parts) - len(keep)


def subdivide(mesh: Mesh) -> Mesh:
    poly = pv.PolyData.from_regular_faces(mesh.vertices, mesh.faces)
    fine = poly.subdivide(1, subfilter="loop")
    return Mesh(fine.points, fine.regular_faces, process=False)


def display_pair(left: Mesh, right: Mesh, pitch: float, puff_mm: float) -> tuple[Mesh, float]:
    """Rest each shell on the bed and find lateral clearance, keeping single files intact."""
    axis = left.centroid - right.centroid
    distance = np.linalg.norm(axis)
    if distance < pitch:
        raise ValueError("Ambiguous hemisphere positions. Check the two inputs")
    left, right = left.copy(), right.copy()
    # Some user meshes have their left/right axis pointing up. Turn the pair
    # together before grounding the two shells to avoid stacking them.
    if abs(axis[2]) > np.linalg.norm(axis[:2]):
        rotate = trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0])
        left.apply_transform(rotate)
        right.apply_transform(rotate)
    for m in (left, right):
        m.apply_translation([0, 0, -m.bounds[0, 2]])
    axis = left.centroid - right.centroid
    axis[2] = 0
    axis /= np.linalg.norm(axis)
    # Filtering and local sulcal thresholds can extend the medial walls. Check
    # the actual geometry and leave a small margin beyond the first clear step.
    for step in range(17):
        offset = puff_mm + (0.5 + 0.5 * step) * pitch
        delta = offset * axis
        hits = intersect_other(left.vertices + delta, left.faces, right.vertices - delta,
                               right.faces, detect_only=True, first_only=True)[0]
        if not len(hits):
            offset += 0.35 * pitch
            left.apply_translation(offset * axis)
            right.apply_translation(-offset * axis)
            return trimesh.util.concatenate([left, right]), float(offset)
    raise ValueError("Could not separate the medial walls. Check input registration or reduce smoothing")


def on_bed(mesh: Mesh, scale: float) -> Mesh:
    bottom = mesh.bounds.mean(0)
    bottom[2] = mesh.bounds[0, 2]
    return Mesh((mesh.vertices - bottom) * scale, mesh.faces, process=False)


def stats(mesh: Mesh) -> dict:
    angles = np.degrees(mesh.face_adjacency_angles)
    if not len(angles) or not np.isfinite(mesh.vertices).all():
        raise ValueError("No valid adjacent faces")
    intersections = remesh_self_intersections(mesh.vertices, mesh.faces, detect_only=True)[2]
    return {
        "vertices": len(mesh.vertices), "faces": len(mesh.faces),
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "vertex_manifold": bool(igl.is_vertex_manifold(mesh.faces).all()),
        "self_intersection_pairs": len(intersections),
        "euler_number": int(mesh.euler_number), "components": int(mesh.body_count),
        "area_mm2": round(float(mesh.area), 4), "volume_mm3": round(float(mesh.volume), 5),
        "extents_mm": mesh.extents.round(5).tolist(),
        "bounds_mm": mesh.bounds.round(5).tolist(),
        "dihedral_deg": dict(zip(("median", "p95", "p99", "max"),
                                 np.percentile(angles, [50, 95, 99, 100]).round(3).tolist(),
                                 strict=True)),
    }


def checked_stl(path: Path, expected_parts: int) -> tuple[Mesh, dict]:
    # STL stores independent float32 triangles. Weld them but do not repair the
    # saved file in memory: a failed round trip must stop publication.
    m = trimesh.load_mesh(path, process=False)
    if m.is_empty or not np.isfinite(m.vertices).all():
        raise ValueError(f"{path.name}: empty or non-finite mesh")
    m.merge_vertices()
    if (not m.is_volume or m.body_count != expected_parts or
            not m.nondegenerate_faces().all() or not m.unique_faces().all()):
        raise ValueError(f"{path.name}: invalid solid, degenerate faces or unexpected component count")
    result = stats(m)
    if not result["vertex_manifold"] or result["self_intersection_pairs"]:
        raise ValueError(f"{path.name}: non-manifold vertices or {result['self_intersection_pairs']} intersecting pairs")
    if m.body_count > 1:
        for part in m.split(only_watertight=False, repair=False):
            if part.volume <= 0:
                raise ValueError(f"{path.name}: inverted shell")
            if abs(part.bounds[0, 2]) > 1e-5:
                raise ValueError(f"{path.name}: a shell is floating above the bed")
    if not np.allclose(m.bounds.mean(0)[:2], 0, atol=1e-5) or abs(m.bounds[0, 2]) > 1e-5:
        raise ValueError(f"{path.name}: object is not centered on the bed")
    result.update(file=path.name, file_size_mb=round(path.stat().st_size / 1e6, 3))
    return m, result


def export_set(out: Path, meshes: dict[str, Mesh], metadata: dict, *,
               scale: float, target_mm: float | None, preview=None, single: bool = False) -> dict:
    """Stage all outputs and check the serialized geometry before replacing any file."""
    scale = target_mm / max(float(m.extents.max()) for m in meshes.values()) if target_mm else scale
    if (not math.isfinite(scale) or scale <= 0
            or any(float(m.extents.max()) * scale > np.finfo(np.float32).max for m in meshes.values())):
        raise ValueError("Invalid output size for a float32 STL")
    report = {"units": "mm", "scale": scale, **metadata, "meshes": {}}
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        files = []
        final = {}
        for name, mesh in meshes.items():
            stl = stage / f"{safe_name(name)}.stl"
            on_bed(mesh, scale).export(stl)
            final[name], info = checked_stl(stl, mesh.body_count)
            report["meshes"][name] = info
            files.append(stl)
        stem = f"{next(iter(meshes))}_" if single else ""
        if single:
            info = next(iter(report.pop("meshes").values()))
            report.update(mesh=info, file=info["file"], file_size_mb=info["file_size_mb"])
        if preview:
            png = stage / (f"{stem}preview.png" if single else "printable_preview.png")
            preview(final, png)
            files.append(png)
        summary = stage / (f"{stem}stats.json" if single else "mesh_stats.json")
        summary.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        for file in files + [summary]:
            file.replace(out / file.name)
        print(f"Validated {len(meshes)} STL file(s) in {out}")
    return report
