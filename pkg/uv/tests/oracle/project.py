# SPDX-License-Identifier: GPL-3.0-or-later
"""Cube, sphere, cylinder and view projections, reset, and follow active quads."""
import itertools
import math
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

import fix

out = {}


def matrix(m):
    return np.array([m[r][c] for c in range(4) for r in range(4)], np.float32)


def view_3d():
    """The context of the 3D view, and its region."""
    window = bpy.context.window_manager.windows[0]
    area = next(a for a in window.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region), area.spaces.active, region


def run(key, ob, call):
    """Run an operator on the selected faces and keep the UVs. Every run starts from zero."""
    ob.data.uv_layers.active.uv.foreach_set("vector", np.zeros(len(ob.data.loops) * 2, np.float32))
    bpy.ops.object.mode_set(mode="EDIT")
    assert call() == {"FINISHED"}, key
    bpy.ops.object.mode_set(mode="OBJECT")
    out[key] = fix.uvs(ob.data)


def place(ob):
    ob.matrix_world = Matrix.LocRotScale(Vector((0.4, -1.0, 2.0)), Euler((0.5, -0.8, 1.1)), Vector((1.2, 0.7, 1.0)))
    bpy.context.view_layer.update()


DIRECTIONS = ("VIEW_ON_EQUATOR", "VIEW_ON_POLES", "ALIGN_TO_OBJECT")
ALIGNS = ("POLAR_ZX", "POLAR_ZY")
ROUND = {"sphere": bpy.ops.uv.sphere_project, "cylinder": bpy.ops.uv.cylinder_project}

for name in ("sphere", "torus", "monkey", "star", "cube_cut"):
    ob = fix.add(name, fix.torus(12, 8) if name == "torus" else fix.MESHES[name]())
    fix.edit(ob)
    fix.done(ob)
    out |= fix.mesh(name, ob.data)
    run(f"{name}.cube", ob, lambda: bpy.ops.uv.cube_project(correct_aspect=False))
    run(f"{name}.cube_size", ob, lambda: bpy.ops.uv.cube_project(cube_size=1.3, correct_aspect=False, clip_to_bounds=True))
    run(f"{name}.cube_scale", ob, lambda: bpy.ops.uv.cube_project(cube_size=1.3, correct_aspect=False, scale_to_bounds=True))
    run(f"{name}.reset", ob, bpy.ops.uv.reset)
    for kind, op in ROUND.items():
        every = {"sphere": 1, "monkey": 12}.get(name, 5)
        for i, (d, a, pole, seam) in enumerate(itertools.product(DIRECTIONS, ALIGNS, ("PINCH", "FAN"), (False, True))):
            # Every combination on the sphere, which has poles; a few on the others.
            if i % every == every // 2:
                kw = {"radius": 0.8} if kind == "cylinder" else {}
                run(f"{name}.{kind}.{d}.{a}.{pole}.{int(seam)}", ob,
                    lambda: op(direction=d, align=a, pole=pole, seam=seam, correct_aspect=False, **kw))

# Some faces only, in a 3D view, with a turned and scaled object.
ob = fix.add("part", fix.torus(12, 8))
part = np.arange(len(ob.data.polygons)) % 5 < 3
bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
ob.data.polygons.foreach_set("select", part)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.object.mode_set(mode="OBJECT")
assert (fix.get(ob.data.polygons, "select", 1, bool) == part).all()
place(ob)
out |= fix.mesh("part", ob.data)
out["part.faces"] = part
out["part.object"] = matrix(ob.matrix_world)
context, space, region = view_3d()
r3d = space.region_3d
with context:
    out["part.view"] = matrix(r3d.view_matrix)
    out["part.persmat"] = matrix(r3d.perspective_matrix)
    out["part.size"] = np.array([region.width, region.height], np.float32)
    bpy.context.scene.tool_settings.transform_pivot_point = "MEDIAN_POINT"
    run("part.cube", ob, lambda: bpy.ops.uv.cube_project(cube_size=2.0, correct_aspect=False))
    for d, a in itertools.product(DIRECTIONS, ALIGNS):
        run(f"part.sphere.{d}.{a}", ob, lambda: bpy.ops.uv.sphere_project(direction=d, align=a, pole="FAN", correct_aspect=False))
        run(f"part.cylinder.{d}.{a}", ob, lambda: bpy.ops.uv.cylinder_project(direction=d, align=a, radius=1.7, correct_aspect=False))
    run("part.view_uvs", ob, lambda: bpy.ops.uv.project_from_view(correct_aspect=False))
    run("part.ortho_uvs", ob, lambda: bpy.ops.uv.project_from_view(orthographic=True, correct_aspect=False))

    # Images of different shapes on different faces.
    for i, (w, h) in enumerate(((512, 256), (100, 300))):
        mat = bpy.data.materials.new(f"m{i}")
        mat.use_nodes = True
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.new(f"i{i}", w, h)
        mat.node_tree.nodes.active = node
        ob.data.materials.append(mat)
    use = np.arange(len(part)) % 2
    ob.data.polygons.foreach_set("material_index", use.astype(np.int32))
    out["part.aspect"] = np.where(use == 0, 512 / 256, 100 / 300).astype(np.float32)
    run("part.aspect_uvs", ob, lambda: bpy.ops.uv.cube_project(cube_size=2.0, correct_aspect=True))

    # Through cameras.
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    cam.matrix_world = Matrix.LocRotScale(Vector((3.0, -6.0, 4.0)), Euler((1.0, 0.1, 0.4)), Vector((2.0, 1.0, 0.5)))
    cam.data.lens, cam.data.sensor_width, cam.data.shift_x, cam.data.shift_y = 42.0, 32.0, 0.1, -0.2
    cam.data.ortho_scale = 7.5
    bpy.context.view_layer.update()
    out["part.camera"] = matrix(cam.matrix_world)
    render = bpy.context.scene.render
    render.resolution_x, render.resolution_y, render.pixel_aspect_x = 1280, 720, 1.5
    r3d.view_perspective = "CAMERA"
    for kind in ("PERSP", "ORTHO", "PANO"):
        cam.data.type = kind
        for limit in (False, True):
            run(f"part.{kind}.{int(limit)}", ob, lambda: bpy.ops.uv.project_from_view(camera_bounds=limit, correct_aspect=False))

# Follow active quads, from a quad that is not a square.
for name, make, active in (("hills", fix.hills, 40), ("tube", lambda: fix.torus(9, 7), 11), ("monkey", fix.monkey, 70)):
    ob = fix.add(name, make())
    me = ob.data
    while len(me.polygons[active].vertices) != 4:
        active += 1
    key = "follow." + name
    out |= fix.mesh(key, me)
    me.polygons.active = active
    out[key + ".active"] = [active]
    start = np.zeros((len(me.loops), 2), np.float32)
    first = me.polygons[active].loop_start
    start[first:first + 4] = ((0.1, 0.1), (0.3, 0.12), (0.32, 0.25), (0.08, 0.2))
    out[key + ".start"] = start
    fix.edit(ob)
    me = fix.done(ob)
    me.polygons.active = active
    for mode in ("EVEN", "LENGTH", "LENGTH_AVERAGE"):
        me.uv_layers.active.uv.foreach_set("vector", start.ravel())
        bpy.ops.object.mode_set(mode="EDIT")
        assert bpy.ops.uv.follow_active_quads(mode=mode) == {"FINISHED"}
        bpy.ops.object.mode_set(mode="OBJECT")
        out[f"{key}.{mode}"] = fix.uvs(me)
fix.write("project", out)
