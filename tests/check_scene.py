"""Run inside Blender with the saved .blend open. Pass the reference STL after --."""
import sys
from pathlib import Path

import bpy
import numpy as np


def check_framing(scene, cameras, vertices):
    """Use the saved camera frames to catch cropped or off-center hemispheres."""
    if scene.camera not in cameras or {c.name[:2] for c in cameras} != {"01", "02", "03", "04"}:
        raise ValueError("Expected the studio views and a saved active camera")
    for cam in cameras:
        if cam.data.type != "ORTHO":
            raise ValueError(f"Unexpected projection in {cam.name}")
        frame = np.asarray(cam.data.view_frame(scene=scene))[:, :2]
        inverse = np.asarray(cam.matrix_world.inverted())
        local = np.einsum("ij,kj->ik", vertices, inverse[:3, :3]) + inverse[:3, 3]
        depth = -local[:, 2]
        if not (cam.data.clip_start < depth.min() and depth.max() < cam.data.clip_end):
            raise ValueError(f"Depth clipping in {cam.name}")
        uv = (local[:, :2] - frame.min(0)) / np.ptp(frame, axis=0)
        if not np.allclose(uv.min(0) + uv.max(0), 1, atol=.005):
            raise ValueError(f"Off-center cortex in {cam.name}")
        fill = np.ptp(uv, axis=0).max()
        # Only the fourth camera deliberately crops the mesh for a close-up.
        low, high = (1.2, 1.9) if cam.name.startswith("04") else (.75, .97)
        if not low < fill < high:
            raise ValueError(f"Unexpected coverage in {cam.name} ({fill:.1%})")


def check_scene(stl):
    scene = bpy.context.scene
    if (scene.render.engine != "CYCLES" or not scene.render.filepath.startswith("//")
            or scene.render.use_stamp_filename):
        raise ValueError("Expected a portable Cycles setup")
    if not np.isclose(scene.unit_settings.scale_length, 0.001):
        raise ValueError("Scene is not set to millimeters")
    cameras = [o for o in scene.objects if o.type == "CAMERA"]
    meshes = [o for o in scene.objects if o.type == "MESH" and o.get("source") == stl.name]
    if len(cameras) != 4 or not scene.camera or len(meshes) != 1:
        raise ValueError("Missing camera or cortex")
    model = meshes[0]
    if (not model.active_material or not model.active_material.use_nodes or model.modifiers
            or not np.allclose(model.matrix_world, np.eye(4))):
        raise ValueError("Unexpected material, transform or geometry modifier")
    if bpy.data.libraries or any(im.source == "FILE" and not im.packed_file for im in bpy.data.images):
        raise ValueError("Unexpected external data dependency")
    smooth = np.empty(len(model.data.polygons), dtype=np.bool_)
    model.data.polygons.foreach_get("use_smooth", smooth)
    if not smooth.all():
        raise ValueError("Flat-shaded triangles on the cortex")
    for layer in (obj for obj in scene.objects if obj.type == "CURVE"):
        if layer.parent != model or not layer.data.splines or layer.data.bevel_depth <= 0:
            raise ValueError("Missing or detached illustrative vessel geometry")
        if any(len(s.points) < 2 or not 0 < s.points[-1].radius < s.points[0].radius
               for s in layer.data.splines):
            raise ValueError("Expected tapered vessel branches")

    records = np.memmap(stl, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")]),
                        mode="r", offset=84)
    coords = np.empty(len(model.data.vertices) * 3, dtype=np.float32)
    model.data.vertices.foreach_get("co", coords)
    vertices, indices = np.unique(coords.reshape(-1, 3), axis=0, return_inverse=True)
    check_framing(scene, cameras, vertices)
    reference, expected = np.unique(records["v"].reshape(-1, 3), axis=0, return_inverse=True)
    if len(records) != len(model.data.polygons) or not np.array_equal(vertices, reference):
        raise ValueError("Blender mesh differs from the printable STL")
    loops = np.empty(len(model.data.loops), dtype=np.int32)
    model.data.loops.foreach_get("vertex_index", loops)

    def ordered(faces):
        # Blender can reorder triangles and rotate the first corner of a face.
        tri = faces.reshape(-1, 3)
        start = tri.argmin(axis=1)
        tri = np.take_along_axis(tri, (start[:, None] + np.arange(3)) % 3, axis=1)
        return tri[np.lexsort(tri.T)]

    if not np.array_equal(ordered(indices.reshape(-1)[loops]), ordered(expected)):
        raise ValueError("Blender triangle connectivity or winding differs from the STL")
    print(f"Verified {stl.name} ({len(vertices)} unique positions, {len(records)} triangles, 4 cameras)")


if __name__ == "__main__":
    check_scene(Path(sys.argv[sys.argv.index("--") + 1]))
