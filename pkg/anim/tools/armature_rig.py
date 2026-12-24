# SPDX-License-Identifier: GPL-3.0-or-later
"""Random armatures, and how the armature fixtures write bones and pose channels."""
import math
import random

import bpy
from common import flat
from mathutils import Matrix, Vector

u = random.uniform
INHERIT = ["FULL", "FIX_SHEAR", "AVERAGE", "NONE", "NONE_LEGACY", "ALIGNED"]
MODES = ["AXIS_ANGLE", "QUATERNION", "XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"]
HANDLES = ["AUTO", "ABSOLUTE", "RELATIVE", "TANGENT"]


def vec(size=1.0, n=3):
    return [u(-size, size) for _ in range(n)]


def matrix(loc=1.0, low=0.4, high=1.8, shear=0.0):
    m = Matrix.LocRotScale(Vector(vec(loc)), Matrix.Rotation(u(-3, 3), 3, Vector(vec())), Vector([u(low, high) for _ in range(3)]))
    if shear:
        m = m @ Matrix([[1, u(-shear, shear), u(-shear, shear), 0], [0, 1, u(-shear, shear), 0], [0, 0, 1, 0], [0, 0, 0, 1]])
    return m


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def new_object(name, data):
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    return ob


def edit(ob):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    return ob.data.edit_bones


def done():
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def new_rig(count, connect=0.4, root=0.15):
    """An armature object with a random tree of bones."""
    ob = new_object("rig", bpy.data.armatures.new("rig"))
    bones = edit(ob)
    made = []
    for i in range(count):
        b = bones.new("b%d" % i)
        parent = random.choice(made[-4:]) if made and u(0, 1) > root else None
        b.parent = parent
        joined = parent is not None and u(0, 1) < connect
        b.head = parent.tail.copy() if joined else Vector(vec(2.0))
        b.tail = b.head + Vector(vec()).normalized() * u(0.2, 1.5)
        b.use_connect = joined
        b.roll = u(-4, 4)
        b.envelope_distance, b.envelope_weight = u(0.05, 0.8), u(0.1, 1)
        b.head_radius, b.tail_radius = u(0.02, 0.4), u(0.02, 0.4)
        b.bbone_x, b.bbone_z = u(0.02, 0.4), u(0.02, 0.4)
        made.append(b)
    done()
    return ob


def random_flags(arm):
    for b in arm.bones:
        b.inherit_scale = random.choice(INHERIT)
        b.use_inherit_rotation = u(0, 1) > 0.3
        b.use_local_location = u(0, 1) > 0.3


def random_pose(ob, loc=1.0, low=0.5, high=1.6):
    for p in ob.pose.bones:
        p.rotation_mode = random.choice(MODES)
        p.location = vec(loc)
        p.scale = [u(low, high) for _ in range(3)]
        p.rotation_quaternion = vec(1, 4)
        p.rotation_euler = vec(4)
        p.rotation_axis_angle = [u(-4, 4)] + vec()


def shape(b):
    return [b.bbone_rollin, b.bbone_rollout, b.bbone_curveinx, b.bbone_curveinz, b.bbone_curveoutx, b.bbone_curveoutz,
            b.bbone_easein, b.bbone_easeout, *b.bbone_scalein, *b.bbone_scaleout]


def bone(arm, b):
    names = arm.bones.keys()
    at = lambda x: names.index(x.name) if x else -1
    return {
        "name": b.name, "parent": at(b.parent),
        "flags": [int(b.use_connect), int(b.use_inherit_rotation), int(b.use_local_location), int(b.use_relative_parent),
                  int(b.use_deform), int(b.use_envelope_multiply), INHERIT.index(b.inherit_scale), b.bbone_segments,
                  int(b.bbone_mapping_mode == "CURVED"),
                  HANDLES.index(b.bbone_handle_type_start), HANDLES.index(b.bbone_handle_type_end),
                  sum(int(v) << i for i, v in enumerate(b.bbone_handle_use_scale_start)) + 8 * int(b.bbone_handle_use_ease_start),
                  sum(int(v) << i for i, v in enumerate(b.bbone_handle_use_scale_end)) + 8 * int(b.bbone_handle_use_ease_end),
                  at(b.bbone_custom_handle_start) + 1, at(b.bbone_custom_handle_end) + 1,
                  int(b.use_endroll_as_inroll), int(b.use_scale_easing)],
        "rest": [*b.head, *b.tail, *b.head_local, *b.tail_local, b.length, b.envelope_distance, b.envelope_weight,
                 b.head_radius, b.tail_radius, b.bbone_x, b.bbone_z],
        "mat": flat(b.matrix), "arm_mat": flat(b.matrix_local), "shape": shape(b),
    }


def bones(arm):
    return [bone(arm, b) for b in arm.bones]


def channel(p):
    """What a person sets on a pose bone."""
    return {"mode": MODES.index(p.rotation_mode) - 1,
            "values": [*p.location, *p.scale, *p.rotation_quaternion, *p.rotation_euler, *p.rotation_axis_angle],
            "shape": shape(p)}


def result(p):
    """What evaluating it gives."""
    return [*flat(p.matrix), *flat(p.matrix_channel), *p.head, *p.tail]


def evaluated(ob):
    bpy.context.view_layer.update()
    return ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
