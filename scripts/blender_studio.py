"""Run in Blender 4.3+ with --background --factory-startup --python-exit-code 1."""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree


def load_stl(path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.stl_import(filepath=str(path.resolve()))
    obj = bpy.context.object
    if not obj or not len(obj.data.polygons):
        raise ValueError("No triangles imported")
    obj.name = obj.data.name = path.stem
    obj.data.shade_smooth()
    return obj


def polish(folder: Path):
    for src in sorted(folder.glob("*.stl")):
        if src.name.startswith(".") or src.name.endswith(".fine.stl"):
            continue
        obj = load_stl(src)
        mod = obj.modifiers.new("Relax the control mesh", "SMOOTH")
        mod.factor = 0.65
        mod.iterations = 3
        subd = obj.modifiers.new("Cortical surface", "SUBSURF")
        subd.subdivision_type = "CATMULL_CLARK"
        subd.levels = subd.render_levels = 1
        bpy.ops.wm.stl_export(filepath=str(src.with_suffix(".fine.stl")), apply_modifiers=True)


def tissue_material(span):
    """Procedural optical texture only. The printable geometry stays untouched."""
    mat = bpy.data.materials.new("Pia | warm tissue")
    mat.diffuse_color = (0.78, 0.40, 0.34, 1)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.location = (800, 100)
    nodes.get("Material Output").location = (1160, 100)
    shader.inputs["Subsurface Weight"].default_value = 0.35
    shader.inputs["Subsurface Radius"].default_value = (1.0, 0.42, 0.26)
    shader.inputs["Subsurface Scale"].default_value = span * 0.018
    shader.inputs["IOR"].default_value = 1.38
    shader.inputs["Roughness"].default_value = 0.36
    shader.inputs["Coat Weight"].default_value = 0.24
    shader.inputs["Coat Roughness"].default_value = 0.18

    def node(kind, label, x, y):
        n = nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        n.label = label
        return n

    coord = node("TexCoord", "Native coordinates", -1280, 50)

    def noise(label, y, scale, detail):
        tex = node("TexNoise", label, -980, y)
        links.new(coord.outputs["Generated"], tex.inputs["Vector"])
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = detail
        tex.inputs["Roughness"].default_value = 0.61
        return tex.outputs["Fac"]

    tone = noise("Tissue variation", 430, 5.7, 5)
    ramp = node("ValToRGB", "Rose and ivory", -670, 450)
    links.new(tone, ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.19
    ramp.color_ramp.elements[0].color = (0.47, 0.133, 0.099, 1)
    ramp.color_ramp.elements[1].position = 0.81
    ramp.color_ramp.elements[1].color = (0.925, 0.661, 0.548, 1)
    ao = node("AmbientOcclusion", "Depth of folds", -610, 110)
    ao.samples = 8
    ao.inputs["Distance"].default_value = span * 0.086
    depth = node("ValToRGB", "Warm folds", -320, 110)
    links.new(ao.outputs["AO"], depth.inputs["Fac"])
    depth.color_ramp.elements[0].color = (0.47, 0.19, 0.157, 1)
    depth.color_ramp.elements[1].color = (1, 1, 1, 1)
    mix = node("MixRGB", "Diffuse tint", 80, 400)
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 0.79
    links.new(ramp.outputs["Color"], mix.inputs[1])
    links.new(depth.outputs["Color"], mix.inputs[2])
    # A thin, broken contour in 3-D texture space. It has no correspondence
    # to a measured vessel tree and does not displace the print surface.
    capillaries = noise("Illustrative capillaries", 960, 7.5, 2.0)
    strand = node("Math", "Contour distance", -640, 940)
    strand.operation = "SUBTRACT"
    strand.inputs[1].default_value = 0.5
    links.new(capillaries, strand.inputs[0])
    absolute = node("Math", "Both sides", -430, 940)
    absolute.operation = "ABSOLUTE"
    links.new(strand.outputs[0], absolute.inputs[0])
    falloff = node("MapRange", "Soft vascular tint", -220, 940)
    falloff.inputs["From Max"].default_value = 0.007
    falloff.inputs["To Min"].default_value = 0.17
    falloff.inputs["To Max"].default_value = 0
    links.new(absolute.outputs[0], falloff.inputs["Value"])
    opacity = node("MapRange", "Vary density", -190, 650)
    opacity.inputs["From Min"].default_value = 0.37
    opacity.inputs["From Max"].default_value = 0.64
    links.new(tone, opacity.inputs["Value"])
    alpha = node("Math", "Variable depth", 90, 860)
    alpha.operation = "MULTIPLY"
    links.new(falloff.outputs[0], alpha.inputs[0])
    links.new(opacity.outputs[0], alpha.inputs[1])
    tint = node("MixRGB", "Pial tint", 440, 430)
    tint.blend_type = "MULTIPLY"
    links.new(alpha.outputs[0], tint.inputs[0])
    links.new(mix.outputs[0], tint.inputs[1])
    tint.inputs[2].default_value = (0.63, 0.058, 0.11, 1)
    links.new(tint.outputs[0], shader.inputs["Base Color"])
    grain = noise("Surface moisture", -60, 49, 5)
    rough = node("MapRange", "Soft highlights", -300, -200)
    rough.inputs["To Min"].default_value = 0.22
    rough.inputs["To Max"].default_value = 0.5
    links.new(grain, rough.inputs["Value"])
    links.new(rough.outputs[0], shader.inputs["Roughness"])
    texture = noise("Fine texture", -550, 195, 3.5)
    bump = node("Bump", "Microsurface", 55, -410)
    bump.inputs["Strength"].default_value = 0.29
    bump.inputs["Distance"].default_value = span * 0.0012
    links.new(texture, bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def vascular_detail(scene, cortex, span):
    """Optional illustrative layer. Trace branching curves on the actual surface."""
    rng = random.Random(41)
    surface = BVHTree.FromObject(cortex, bpy.context.evaluated_depsgraph_get())
    paths = bpy.data.curves.new("Pial tracery", "CURVE")
    paths.dimensions = "3D"
    paths.bevel_depth = span * 0.00245
    paths.bevel_resolution = 2
    paths.use_fill_caps = True
    layer = bpy.data.objects.new("Illustrative vessels | hide for bare surface", paths)
    scene.collection.objects.link(layer)
    layer.parent = cortex
    layer["source"] = "Procedural illustration only. No angiographic measurements."
    for name, color in (("Rose", (0.50, 0.138, 0.107, 1)), ("Wine", (0.27, 0.092, 0.11, 1))):
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = color
        mat.use_nodes = True
        shader = mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = color
        shader.inputs["Roughness"].default_value = 0.39
        shader.inputs["Subsurface Weight"].default_value = 0.32
        shader.inputs["Subsurface Scale"].default_value = span * 0.002
        paths.materials.append(mat)

    def trace(pos, normal, direction, steps, radius, material, depth=0):
        step = span * 0.0028
        points = []
        turn = 0.0
        side = rng.choice([-1, 1])
        branch = rng.randint(12, 21)
        for i in range(steps):
            r = radius * (1 - i / steps) ** 0.72
            points.append((pos - normal * (0.54 * paths.bevel_depth * r), r))
            if i == branch and depth < 2 and steps - i > 11:
                fork = Quaternion(normal, side * rng.uniform(0.48, 1.05)) @ direction
                trace(pos, normal, fork, int((steps - i) * rng.uniform(0.32, 0.72)),
                      r * rng.uniform(0.40, 0.72), material, depth + 1)
                branch += rng.randint(14, 27)
                side *= -1
            turn = 0.66 * turn + rng.gauss(0, 0.054)
            direction = Quaternion(normal, turn) @ direction
            point, axis, _, gap = surface.find_nearest(pos + step * direction)
            # Terminate at sharp folds. Never jump across the medial gap.
            if point is None or gap > step * 0.48 or normal.dot(axis) < 0.78:
                break
            direction = (direction - axis * axis.dot(direction)).normalized()
            pos, normal = point, axis
        if len(points) < 6:
            return
        spline = paths.splines.new("POLY")
        spline.material_index = material
        spline.points.add(len(points) - 1)
        for index, (control, (p, r)) in enumerate(zip(spline.points, points, strict=True)):
            control.co = (*p, 1.0)
            # Taper even if the trace ended early at a fold.
            control.radius = r * min(1, (len(points) - index) / 6)

    def seed():
        face = rng.choice(cortex.data.polygons)
        p, n = face.center, face.normal
        tangent = Quaternion(n, rng.random() * math.tau) @ n.orthogonal().normalized()
        # Favor shallow valleys as the roots of the illustrative branches.
        across = n.cross(tangent) * (0.021 * span)
        curvature = sum((surface.find_nearest(p + d)[0] - p).dot(n) for d in (across, -across))
        return curvature, p, n, tangent

    for _ in range(25):
        _, point, normal, tangent = max((seed() for _ in range(4)), key=lambda item: item[0])
        radius = rng.uniform(0.6, 1.04)
        kind = int(rng.random() < 0.29)
        for direction in (tangent, -tangent):
            trace(point, normal, direction, rng.randint(68, 136), radius, kind)


def area(scene, name, position, target, span, power, size, color):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = power * span**2
    light.shape = "DISK"
    light.size = size * span
    light.color = color
    obj = bpy.data.objects.new(name, light)
    scene.collection.objects.link(obj)
    obj.location = target + Vector(position) * span
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def camera(scene, obj, name, angle, span, zoom=1.0):
    data = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name, data)
    scene.collection.objects.link(cam)
    aim = Vector(angle).normalized()
    rot = (-aim).to_track_quat("-Z", "Y")
    coords = np.empty(3 * len(obj.data.vertices), dtype=np.float32)
    obj.data.vertices.foreach_get("co", coords)
    # Blender 4.3 on Apple Silicon can emit spurious matmul warnings for
    # this N-by-3 projection. Contract the three components explicitly.
    local = np.einsum("ij,jk->ik", coords.reshape(-1, 3), np.asarray(rot.to_matrix()))
    if not np.isfinite(local).all():
        raise ValueError("Cannot frame a mesh with non-finite camera coordinates")
    center = rot @ Vector((local.max(0) + local.min(0)) / 2)
    cam.location = center + aim * (span * 2.7)
    cam.rotation_euler = rot.to_euler()
    data.type = "ORTHO"
    aspect = scene.render.resolution_x / scene.render.resolution_y
    data.ortho_scale = max(np.ptp(local[:, 0]), aspect * np.ptp(local[:, 1])) * 1.16 / zoom
    data.clip_start = span * 0.005
    data.clip_end = span * 60
    return cam


def studio(args):
    """Build a self-contained, editable scene from the final validated STL."""
    obj = load_stl(args.mesh)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = args.width
    scene.render.resolution_y = round(args.width * 0.72)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    # Blender also writes these fields as PNG metadata when the visible
    # watermark is off. Never export an absolute path to the .blend file.
    scene.render.use_stamp_filename = False
    scene.render.use_stamp_date = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.world = bpy.data.worlds.new("Midnight")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.164, 0.204, 0.28, 1)
    bg.inputs["Strength"].default_value = 0.29
    span = max(obj.dimensions)
    target = sum((Vector(p) for p in obj.bound_box), Vector((0, 0, 0))) / 8
    obj.data.materials.append(tissue_material(span))
    obj["source"] = args.mesh.name
    obj["geometry"] = "Validated STL in mm. Material texture is illustrative."
    if args.vessels:
        vascular_detail(scene, obj, span)
    azimuth = math.radians(args.azimuth)
    x, y = math.cos(azimuth), math.sin(azimuth)
    cams = {
        "oblique": camera(scene, obj, "01   Three quarter", (x, y, 0.83), span),
        "dorsal": camera(scene, obj, "02   Superior", (0, -0.0001, 1), span),
        "side": camera(scene, obj, "03   Lateral", (-1, 0, 0.21), span),
        "macro": camera(scene, obj, "04   Detail", (x, y, 1.12), span, zoom=1.74),
    }
    views = list(dict.fromkeys(args.view))
    scene.camera = cams[views[0]]
    area(scene, "Key | large softbox", (-0.83, -1.02, 1.53), target, span, 33, 1.04, (1, 0.95, 0.91))
    area(scene, "Fill | cool", (-0.41, 1.32, 1.01), target, span, 12, 1.31, (0.73, 0.86, 1))
    area(scene, "Rim | copper", (0.94, 0.49, 0.7), target, span, 29, 0.54, (1, 0.55, 0.43))
    area(scene, "Edge | blue", (0.95, -0.82, 0.71), target, span, 21, 0.59, (0.50, 0.80, 1.0))
    area(scene, "Bounce | low", (-1.52, 0.12, 0.04), target, span, 3.1, 1.8, (1, 0.79, 0.72))
    bottom = min(p[2] for p in obj.bound_box)
    bpy.ops.mesh.primitive_plane_add(size=span * 70, location=(target.x, target.y, bottom - 0.002 * span))
    floor = bpy.context.object
    floor.name = "Studio floor"
    slate = bpy.data.materials.new("Slate")
    slate.use_nodes = True
    base = slate.node_tree.nodes.get("Principled BSDF")
    base.inputs["Base Color"].default_value = (0.003, 0.0095, 0.015, 1)
    base.inputs["Roughness"].default_value = 0.68
    base.inputs["Specular IOR Level"].default_value = 0.06
    floor.data.materials.append(slate)
    floor.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for screen in bpy.data.screens:
        for view in screen.areas:
            # File browsers in inactive workspaces also store their last directory.
            for space in view.spaces:
                if space.type == "FILE_BROWSER" and space.params is not None:
                    # A shorter assignment alone leaves old bytes after the NUL
                    # terminator of Blender's on-disk fixed-length field.
                    space.params.directory = b"/" * len(space.params.directory)
                    space.params.directory = b"//"
            if view.type == "VIEW_3D":
                view.spaces.active.region_3d.view_perspective = "CAMERA"
                view.spaces.active.overlay.show_overlays = False
                view.spaces.active.shading.color_type = "MATERIAL"
    folder = args.out_dir.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = f"//{args.mesh.stem}_{views[0]}.png"
    if not args.render_only:
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / f"{args.mesh.stem}.blend"),
                                   compress=True, relative_remap=False)
    for view in views:
        scene.camera = cams[view]
        scene.render.filepath = str(folder / f"{args.mesh.stem}_{view}.png")
        bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="action", required=True)
    mesh = cmds.add_parser("polish")
    mesh.add_argument("folder", type=Path)
    render = cmds.add_parser("studio")
    render.add_argument("mesh", type=Path)
    render.add_argument("--out-dir", type=Path, required=True)
    render.add_argument("--width", type=int, default=1920)
    render.add_argument("--samples", type=int, default=64)
    render.add_argument("--azimuth", type=float, default=144,
                        help="oblique and macro camera direction in degrees from +X towards +Y")
    render.add_argument("--view", nargs="+", choices=("oblique", "dorsal", "side", "macro"),
                        default=["oblique"], help="render one or more views, starting with the saved camera")
    render.add_argument("--render-only", action="store_true")
    render.add_argument("--vessels", action="store_true", help="add an illustrative, editable vessel layer")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.action == "polish":
        polish(args.folder.resolve())
    else:
        if not 128 <= args.width <= 8192 or not 1 <= args.samples <= 4096:
            parser.error("Use 128–8192 pixels and 1–4096 samples")
        if not math.isfinite(args.azimuth):
            parser.error("--azimuth must be a finite angle")
        studio(args)


if __name__ == "__main__":
    main()
