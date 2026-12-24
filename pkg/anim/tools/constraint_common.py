# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared by the `constraint_*.py` scripts: a stage of animated objects and rigs, and writing down
what `constraint_fixture_tests.blood` reads.

Each owner of constraints has a twin without any, which gives the state before them. A scene is one
frame of the animation; cases point at the objects and bones of their scene by number.
"""
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import flat
from mathutils import Matrix, Vector

u = random.uniform
ORDERS = ["XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"]
MODES = {"AXIS_ANGLE": -1, "QUATERNION": 0, "XYZ": 1, "XZY": 2, "YXZ": 3, "YZX": 4, "ZXY": 5, "ZYX": 6}
SCALE = {"FULL": 0, "FIX_SHEAR": 1, "AVERAGE": 2, "NONE": 3, "NONE_LEGACY": 4, "ALIGNED": 5}
BASE = set(bpy.types.Constraint.bl_rna.properties.keys())
SKIP = {"action_slot_handle", "last_slot_identifier", "joint_bindings"}


def vec(a, b, n=3):
    return [u(a, b) for _ in range(n)]


def rotation(mode):
    m = Matrix.Rotation(u(-3, 3), 3, Vector(vec(-1, 1)))
    return m.to_quaternion() if mode in ("QUATERNION", "AXIS_ANGLE") else m.to_euler(mode)


def set_rotation(item, value):
    if item.rotation_mode == "QUATERNION":
        item.rotation_quaternion = value
        return "rotation_quaternion"
    if item.rotation_mode == "AXIS_ANGLE":
        axis, angle = value.to_axis_angle()
        item.rotation_axis_angle = [angle, *axis]
        return "rotation_axis_angle"
    item.rotation_euler = value
    return "rotation_euler"


def animate(items, frames, spread=3.0, sizes=(0.4, 1.8), flip=False):
    """The same random keys for every item, which all have the same rotation mode."""
    for f in frames:
        loc, rot, size = vec(-spread, spread), rotation(items[0].rotation_mode), vec(*sizes)
        if flip:
            size[random.randrange(3)] *= -1
        for item in items:
            item.location = loc
            item.scale = size
            path = set_rotation(item, rot)
            for p in ("location", path, "scale"):
                item.keyframe_insert(p, frame=f)


def link(name, data=None, mode="XYZ", parent=None):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_mode = mode
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = Matrix.LocRotScale(vec(-1, 1), Matrix.Rotation(u(-3, 3), 3, Vector(vec(-1, 1))), vec(0.7, 1.4))
    return ob


def rig(name, bones, mode="XYZ", parent=None, twins=1):
    """`bones` is a list of dicts with Bone settings, `parent` a name and `mode` a rotation mode."""
    arm = bpy.data.armatures.new(name)
    obs = [link(name + "0" * i, arm, mode) for i in range(twins)]
    if parent:
        obs[0].parent = parent
        obs[0].matrix_parent_inverse = Matrix.LocRotScale(vec(-1, 1), Matrix.Rotation(u(-3, 3), 3, Vector(vec(-1, 1))), vec(0.7, 1.4))
        for ob in obs[1:]:
            ob.parent = parent
            ob.matrix_parent_inverse = obs[0].matrix_parent_inverse
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    for b in bones:
        e = arm.edit_bones.new(b["name"])
        e.head = vec(-1, 1)
        e.tail = e.head + Vector(vec(-1, 1)).normalized() * u(0.6, 1.6)
        e.roll = u(-3, 3)
        e.envelope_distance = u(0.5, 3)
        e.head_radius = u(0.1, 0.8)
        e.tail_radius = u(0.1, 0.8)
        if b.get("parent"):
            e.parent = arm.edit_bones[b["parent"]]
            if b.get("connect"):
                e.head = e.parent.tail
                e.use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in bones:
        for k, v in b.items():
            if k not in ("name", "parent", "mode", "connect"):
                setattr(arm.bones[b["name"]], k, v)
        for ob in obs:
            ob.pose.bones[b["name"]].rotation_mode = b.get("mode", "QUATERNION")
    return obs


class Scene:
    """The numbers of one frame, collected while cases ask for them."""

    def __init__(self):
        self.graph = bpy.context.evaluated_depsgraph_get()
        self.index = {}
        self.objects = []
        self.bones = []

    def object(self, ob):
        key = (ob.name, None)
        if key not in self.index:
            e = ob.evaluated_get(self.graph)
            rec = {"world": flat(e.matrix_world), "basis": flat(e.matrix_basis), "rotmode": MODES[ob.rotation_mode]}
            if ob.parent:
                p = ob.parent.evaluated_get(self.graph)
                rec["parent"] = flat(p.matrix_world @ ob.matrix_parent_inverse)
            self.index[key] = len(self.objects)
            self.objects.append(rec)
        return self.index[key]

    def bone(self, ob, name):
        key = (ob.name, name)
        if key not in self.index:
            pb = ob.evaluated_get(self.graph).pose.bones[name]
            b = pb.bone
            rec = {
                "object": self.object(ob), "pose": flat(pb.matrix), "arm": flat(b.matrix_local), "deform": flat(pb.matrix_channel),
                "head": list(pb.head), "tail": list(pb.tail), "connected": b.use_connect,
                "inherit_rotation": b.use_inherit_rotation, "local_location": b.use_local_location,
                "inherit_scale": SCALE[b.inherit_scale], "rotmode": MODES[pb.rotation_mode],
                "arm_head": list(b.head_local), "arm_tail": list(b.tail_local), "length": b.length,
                "dist": b.envelope_distance, "rad_head": b.head_radius, "rad_tail": b.tail_radius,
                "envelope_multiply": b.use_envelope_multiply,
            }
            if b.parent:
                offset = b.matrix.to_4x4()
                offset.translation = b.head
                offset.translation[1] += b.parent.length
                rec["parent"] = {"offset": flat(offset), "arm": flat(b.parent.matrix_local), "pose": flat(pb.parent.matrix)}
            if b.bbone_segments > 1:
                n = b.bbone_segments + 1
                rec["bbone"] = {
                    "pose": [flat(pb.bbone_segment_matrix(i, rest=False)) for i in range(n)],
                    "rest": [flat(pb.bbone_segment_matrix(i, rest=True)) for i in range(n)],
                    "curved": b.bbone_mapping_mode == "CURVED",
                }
            self.index[key] = len(self.bones)
            self.bones.append(rec)
        return self.index[key]

    def target(self, ob, name="", weight=1.0):
        """What a case says about a target, or an owner: a bone, a vertex group or the object."""
        if name and ob.type == "ARMATURE":
            return {"bone": self.bone(ob, name), "weight": weight}
        return {"object": self.object(ob)} | ({"group": name} if name else {})

    def dump(self):
        return {"objects": self.objects, "bones": self.bones}


def value(con, p):
    v = getattr(con, p.identifier)
    if isinstance(v, Matrix):
        return flat(v)
    return list(v) if getattr(p, "is_array", False) else v


def props(con, everything=False):
    """The settings of a constraint, without those that still have their first value."""
    out = {}
    for p in con.bl_rna.properties:
        if p.identifier in BASE or p.identifier in SKIP or p.type in ("POINTER", "COLLECTION"):
            continue
        if p.identifier in ("subtarget", "pole_subtarget") or (con.type == "COPY_ROTATION" and p.identifier == "use_offset"):
            continue
        out[p.identifier] = value(con, p)
    if not everything:
        first = FIRST[con.type]
        out = {k: v for k, v in out.items() if v != first[k]}
    return out


FIRST = {}


def learn_defaults(ob):
    for item in bpy.types.Constraint.bl_rna.properties["type"].enum_items:
        con = ob.constraints.new(item.identifier)
        FIRST[item.identifier] = props(con, True)
        ob.constraints.remove(con)


def settings(con, everything=False):
    s = {"type": con.type, "set": props(con, everything)}
    if con.type == "ACTION":
        s["set"]["mix_mode"] = con.mix_mode  # its default is another one on bones
    for key, first in (("name", None), ("mute", False), ("influence", 1.0), ("owner_space", "WORLD"), ("target_space", "WORLD")):
        if key == "name" and not everything:
            continue
        v = getattr(con, key)
        if everything or v != first:
            s[key] = v
    return s


def shuffle(con, ranges, skip=()):
    """A random value for every setting. `ranges` has the limits of numbers by name, or by the end of
    the name; other numbers stay."""
    for p in con.bl_rna.properties:
        k = p.identifier
        if k in BASE or k in SKIP or k in skip or p.type in ("POINTER", "COLLECTION", "STRING") or p.is_readonly:
            continue
        if con.type == "COPY_ROTATION" and k == "use_offset":
            continue
        if p.type == "BOOLEAN":
            setattr(con, k, random.random() < 0.5)
        elif p.type == "ENUM":
            setattr(con, k, random.choice([e.identifier for e in p.enum_items]))
        else:
            found = [v for e, v in ranges.items() if k == e] or [v for e, v in ranges.items() if k.endswith(e)]
            if found:
                lo, hi = found[0]
                if getattr(p, "is_array", False):
                    setattr(con, k, [u(lo, hi) for _ in range(p.array_length)])
                else:
                    setattr(con, k, random.randint(lo, hi) if p.type == "INT" else u(lo, hi))
