# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise Blender's dependency graph with a two-bone IK or Spline IK rig."""
import bpy
import drivers
import items


def matrices(ob):
    return [x for b in ob.pose.bones for row in b.matrix for x in row]


def run(case, w):
    kind = case["feature"].split(".")[1]
    data = None
    if kind == "SPLINE_IK":
        data = bpy.data.curves.new("Path", "CURVE")
        data.dimensions = '3D'
        data.use_path = True
        spline = data.splines.new("POLY")
        spline.points.add(3)
        for i, p in enumerate(spline.points):
            p.co = (*case["points"][i], 1)
            p.radius = 1 - i * .125
    target = drivers.add_object("Goal", data)
    target.location = case["location"]
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.armature_add(enter_editmode=True)
    ob = bpy.context.object
    bpy.context.scene.cursor.location = (.35, 0, 2)
    bpy.ops.armature.click_extrude()
    bpy.ops.object.mode_set(mode="POSE")
    bpy.context.view_layer.update()
    before = matrices(ob)
    c = ob.pose.bones[1].constraints.new(kind)
    c.target = target
    for name, value in case["props"].items():
        setattr(c, name, value)
    bpy.context.scene.frame_set(3)
    result = matrices(ob)
    return {"out": {"matrices": items.values(result, w)}, "changed": before != result}
