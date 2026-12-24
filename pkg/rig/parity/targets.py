# SPDX-License-Identifier: GPL-3.0-or-later
"""Evaluated armature targets, slotted Action and shrinkwrap constraints."""
import bpy
import drivers
import items


def armature():
    bpy.ops.object.armature_add(enter_editmode=True)
    ob = bpy.context.object
    ob.data.edit_bones[0].tail = (0, 1, 0)
    bpy.ops.object.mode_set(mode="POSE")
    return ob


KEYS = {"FLOAT": "value", "INT": "value", "BOOLEAN": "value", "FLOAT_COLOR": "color", "FLOAT_VECTOR": "vector",
        "QUATERNION": "value", "FLOAT4X4": "value"}


def geometry(case):
    """A cube, two curves or three points with one more attribute, moved, turned and scaled."""
    if case["shape"] == "MESH":
        bpy.ops.mesh.primitive_cube_add(size=2)
        ob = bpy.context.object
    else:
        if case["shape"] == "CURVES":
            data = bpy.data.hair_curves.new("Curves")
            data.add_curves([2, 3])
        else:
            data = bpy.data.pointclouds.new("Points")
            data.resize(3)
        data.attributes["position"].data.foreach_set("vector", case["positions"])
        ob = drivers.add_object("Curves", data)
    if "values" in case:
        kind = case["type"]
        a = ob.data.attributes.new("extra", kind, case["on"])
        a.data.foreach_set(KEYS[kind], case["values"])
    ob.location, ob.rotation_euler, ob.scale = (.3, -.2, .5), (.1, .2, .3), (1.1, .9, 1.3)
    return ob


def run(case, w):
    kind = case["feature"].split(".")[1]
    bpy.context.scene.cursor.location = (0, 0, 0)
    owner = drivers.add_object("Owner", None)
    owner.location = (.15, -.25, .3)
    target = None
    if kind == "ARMATURE":
        rigs = []
        for i in range(2):
            rig = armature()
            b = rig.pose.bones[0]
            b.location = (.1, .2, -.25) if i == 0 else (-.5, .7, .12)
            b.rotation_quaternion = (.8, .6, 0, 0) if i == 0 else (.8, 0, 0, .6)
            bpy.ops.object.mode_set(mode="OBJECT")
            rigs.append(rig)
    if kind == "ACTION":
        target = drivers.add_object("Reference", None)
        target.rotation_euler = (.1, .2, .3)
        target.scale = (1.15, 1.3, 1.45)
        for frame, z in [(1, .25), (13, 1.25)]:
            target.location = (.15, .55, z)
            target.keyframe_insert("location", index=2, frame=frame)
    if kind == "SHRINKWRAP":
        bpy.ops.mesh.primitive_cube_add(size=2)
        target = bpy.context.object
        rig = armature()
        owner = rig.pose.bones[0]
        owner.location = case["position"]
    if kind == "GEOMETRY_ATTRIBUTE":
        target = geometry(case)
        owner.rotation_euler, owner.scale = (.4, -.3, .2), (1.2, .8, 1.5)
    bpy.context.scene.frame_set(4)
    read = lambda: list(x for row in (owner.matrix if kind == "SHRINKWRAP" else owner.matrix_world) for x in row)
    before = read()
    c = owner.constraints.new(kind)
    if kind == "ARMATURE":
        for rig, weight in zip(rigs, (.2, .8)):
            t = c.targets.new()
            t.target, t.subtarget, t.weight = rig, "Bone", weight
    else:
        c.target = target
    if kind == "ACTION":
        c.action = target.animation_data.action
        c.action_slot = target.animation_data.action_slot
    if case["props"].get("project_axis_space") == "CUSTOM":
        c.space_object = target
    for name, value in case["props"].items():
        setattr(c, name, value)
    bpy.context.scene.frame_set(4)
    result = read()
    return {"out": {"matrix": items.values(result, w)}, "changed": result != before}
