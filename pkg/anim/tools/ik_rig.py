# SPDX-License-Identifier: GPL-3.0-or-later
"""Random armatures for the IK fixtures, and how a rig is written down."""
import bpy
from common import flat
from mathutils import Matrix, Quaternion, Vector


def fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_object(name, data=None):
    ob = bpy.data.objects.new(name, data)
    ob.rotation_mode = "QUATERNION"
    bpy.context.scene.collection.objects.link(ob)
    return ob


def build(parents, points, connected, rolls, prefix="B"):
    """An armature object with bones B0, B1 .. from point pairs, parents first."""
    arm = bpy.data.armatures.new("Rig")
    ob = add_object("Rig", arm)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    made = []
    for i, (p, (head, tail)) in enumerate(zip(parents, points)):
        b = arm.edit_bones.new(prefix + str(i))
        b.head, b.tail, b.roll = head, tail, rolls[i]
        if p >= 0:
            b.parent = made[p]
            b.use_connect = connected[i]
        made.append(b)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def random_rig(rng, count, straight=False, branch=0.0, scale=1.0, prefix="B"):
    """Bones that carry on from each other; some start off the parent's tail, some branch."""
    parents, points, connected, rolls = [], [], [], []
    for i in range(count):
        p = i - 1
        if i > 1 and rng.random() < branch:
            p = rng.randrange(0, i - 1)
        length = scale * (0.5 if straight else rng.uniform(0.3, 1.2))
        if straight:
            d = Vector((0, 0, 1))
        else:
            d = (Vector((0, 0.4, 1)) + Vector([rng.uniform(-0.7, 0.7) for _ in range(3)])).normalized()
        head = points[p][1].copy() if p >= 0 else Vector((0, 0, 0))
        joined = p >= 0 and (straight or rng.random() < 0.8)
        if p >= 0 and not joined:
            head += Vector([rng.uniform(-0.2, 0.2) * scale for _ in range(3)])
        parents.append(p)
        points.append((head, head + d * length))
        connected.append(joined)
        rolls.append(0.0 if straight else rng.uniform(-3, 3))
    return build(parents, points, connected, rolls, prefix)


def quat(rng, amount=1.0):
    return Quaternion([1.0] + [rng.uniform(-amount, amount) for _ in range(3)]).normalized()


def flat43(m):
    """The first three rows of a 4x4 matrix, column after column."""
    return [m[r][c] for c in range(4) for r in range(3)]


def bones_of(ob):
    names = {b.name: i for i, b in enumerate(ob.pose.bones)}
    out = []
    for p in ob.pose.bones:
        b = p.bone
        out.append({
            "parent": names[p.parent.name] if p.parent else -1, "connected": b.use_connect,
            "head": list(b.head), "length": b.length, "bone_mat": flat(b.matrix), "arm_mat": flat43(b.matrix_local),
        })
    return out


def channels_of(ob):
    out = []
    for p in ob.pose.bones:
        flag = 0
        for i, axis in enumerate("xyz"):
            flag |= getattr(p, "lock_ik_" + axis) << i
            flag |= getattr(p, "use_ik_limit_" + axis) << (3 + i)
        flag |= p.use_ik_rotation_control << 6
        out.append({
            "loc": list(p.location), "quat": list(p.rotation_quaternion), "scale": list(p.scale), "flag": flag,
            "min": [p.ik_min_x, p.ik_min_y, p.ik_min_z], "max": [p.ik_max_x, p.ik_max_y, p.ik_max_z],
            "stiffness": [p.ik_stiffness_x, p.ik_stiffness_y, p.ik_stiffness_z],
            "stretch": p.ik_stretch, "rotweight": p.ik_rotation_weight,
        })
    return out


def matrices_of(ob):
    """The first three rows of every pose matrix, bone after bone."""
    out = []
    for p in ob.pose.bones:
        out += flat43(p.matrix)
    return out


def ik_settings(ob, con, bone):
    kinds = {"COPY_POSE": "CopyPose", "DISTANCE": "Distance"}
    modes = {"LIMITDIST_INSIDE": "Inside", "LIMITDIST_OUTSIDE": "Outside", "LIMITDIST_ONSURFACE": "OnSurface"}
    return {
        "bone": bone, "enabled": not con.mute, "influence": con.influence, "has_target": con.target is not None,
        "has_pole": con.pole_target is not None, "pole_angle": con.pole_angle, "iterations": con.iterations,
        "chain_count": con.chain_count, "use_tail": con.use_tail, "use_stretch": con.use_stretch,
        "use_location": con.use_location, "use_rotation": con.use_rotation,
        "weight": con.weight, "orient_weight": con.orient_weight,
        "kind": kinds[con.ik_type], "distance_mode": modes[con.limit_mode], "distance": con.distance,
        "lock_location": [con.lock_location_x, con.lock_location_y, con.lock_location_z],
        "lock_rotation": [con.lock_rotation_x, con.lock_rotation_y, con.lock_rotation_z],
        "target_axes": con.reference_axis == "TARGET",
    }


def in_armature(ob, other):
    """The matrix of an object in the space of the armature. Exact when the armature has not moved."""
    if other is None:
        return flat43(Matrix.Identity(4))
    if ob.matrix_world == Matrix.Identity(4):
        return flat43(other.matrix_world)
    return flat43(ob.matrix_world.inverted() @ other.matrix_world)
