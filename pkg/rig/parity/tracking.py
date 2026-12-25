# SPDX-License-Identifier: GPL-3.0-or-later
"""Constraints that read a clip Blender solved, kept in solved.blend by tools/solved_clip.py."""
import sys
import tempfile
from pathlib import Path

import bpy
import drivers
import items

sys.path.insert(0, str(Path(__file__).parent))
import targets


def camera(name, case, rotation):
    data = bpy.data.cameras.new(name)
    for key, value in case.get("view", {}).items():
        setattr(data, key, value)
    ob = drivers.add_object(name, data)
    ob.location, ob.rotation_euler = (.4, -.6, 3.5), rotation
    return ob


def run(case, w):
    with bpy.data.libraries.load(str(Path(__file__).with_name("solved.blend"))) as (_, into):
        into.movieclips = ["Solved"]
    clip = into.movieclips[0]
    # Without its frames a clip has no size, which Fit, Crop and the lens need.
    folder = Path(tempfile.mkdtemp())
    image = bpy.data.images.new("frame", *case["clip"]["size"])
    image.file_format = "PNG"
    for i in range(12):
        image.filepath_raw = str(folder / ("%04d.png" % (i + 1)))
        image.save()
    clip.filepath = str(folder / "0001.png")
    clip.display_aspect = case.get("display_aspect", (1, 1))
    for key, value in case.get("lens", {}).items():
        setattr(clip.tracking.camera, key, value)
    scene = bpy.context.scene
    render = scene.render
    render.resolution_x, render.resolution_y, render.pixel_aspect_x, render.pixel_aspect_y = case.get("render", (1920, 1080, 1, 1))
    scene.active_clip = clip
    first, other = camera("Lens", case, (.1, .2, -.3)), camera("Other", case, (-.2, .3, .1))
    other.location.x = 2
    scene.camera = first
    if case.get("solved_camera"):
        first.constraints.new("CAMERA_SOLVER")
    wall = None
    if case.get("wall"):
        bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -6), rotation=(.2, .1, 0))
        wall = bpy.context.object
    if case.get("bone"):
        ob = targets.armature()
        owner = ob.pose.bones[0]
        owner.location = (.3, .2, -2)
    else:
        ob = owner = drivers.add_object("Owner", None)
        owner.location, owner.rotation_euler, owner.scale = (.15, -.25, -2.3), (.3, .1, .2), (1.2, .8, 1.1)
    read = lambda: [x for row in (owner.matrix if case.get("bone") else owner.matrix_world) for x in row]
    scene.frame_set(case["frame"], subframe=case.get("subframe", 0))
    before = read()
    kind = "OBJECT_SOLVER" if case["feature"].startswith("op.") else case["feature"].split(".")[1]
    c = owner.constraints.new(kind)
    c.name = "Track"
    for key, value in case.get("props", {}).items():
        setattr(c, key, value)
    if case.get("own"):
        c.use_active_clip, c.clip, scene.active_clip = False, clip, None
        if kind != "CAMERA_SOLVER":
            c.camera = other
    if wall:
        c.depth_object = wall
    out = []
    bpy.context.view_layer.update()
    if case["feature"].startswith("op."):
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        where = {"constraint": "Track", "owner": "BONE" if case.get("bone") else "OBJECT"}
        if case.get("bone"):
            ob.data.bones.active = ob.data.bones[0]
        assert bpy.ops.constraint.objectsolver_set_inverse(**where) == {"FINISHED"}
        bpy.context.view_layer.update()
        out += read()
        if case["feature"].endswith("clear_inverse"):
            before = read()
            assert bpy.ops.constraint.objectsolver_clear_inverse(**where) == {"FINISHED"}
            bpy.context.view_layer.update()
            out += read()
    out += read()
    scene.frame_set(case["frame"] + 3)
    out += read()
    return {"out": {"matrix": items.values(out, w)}, "changed": out[-32:-16] != before or out[-16:] != before}
