# SPDX-License-Identifier: GPL-3.0-or-later
"""Records whole rigs over a range of frames: bones keyed with F-curves, random constraints, IK, Spline
IK and B-Bones, and a mesh that follows them. Bones named C0 to C3 are free controls; the others may
depend on any bone made before them.

Some rigs are unsteady: a chain that does not reach its goal, or a B-Bone that is folded over, turns
the last bit of a key into a visible change. So every frame also has how far Blender itself moves
when the keys change by one bit. The test allows no more than a few times that."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy
from armature_rig import INHERIT, bones, channel, clear, done, edit, new_object
from common import dump, flat
from constraint_common import learn_defaults, settings, shuffle
from mathutils import Matrix, Vector

random.seed(int(os.environ.get("SEED", "7")))
u = random.uniform
FRAMES = 12
RANGES = {"head_tail": (0, 1), "influence": (0.3, 1), "power": (0.5, 1.5), "volume": (0.6, 1.5), "distance": (0.3, 2), "rest_length": (0.4, 1.5),
          "bulge": (0, 1.5), "bulge_min": (0.5, 1), "bulge_max": (1, 1.5), "bulge_smooth": (0, 1), "offset": (-0.5, 0.5),
          "min_x": (-1, 0), "min_y": (-1, 0), "min_z": (-1, 0), "max_x": (0, 1), "max_y": (0, 1), "max_z": (0, 1),
          "_rot": (-1.5, 1.5), "_scale": (0.5, 1.5), "from_min_x": (-1, 0), "from_max_x": (0.1, 1), "to_min_x": (-1, 0), "to_max_x": (0, 1)}
KINDS = ["COPY_LOCATION", "COPY_ROTATION", "COPY_SCALE", "COPY_TRANSFORMS", "LIMIT_LOCATION", "LIMIT_ROTATION", "LIMIT_SCALE", "LIMIT_DISTANCE",
         "MAINTAIN_VOLUME", "TRANSFORM", "DAMPED_TRACK", "LOCKED_TRACK", "STRETCH_TO", "TRACK_TO", "FLOOR", "PIVOT", "CHILD_OF", "ARMATURE"]
FREE = {"LIMIT_LOCATION", "LIMIT_ROTATION", "LIMIT_SCALE", "MAINTAIN_VOLUME"}
SPACES = ["WORLD", "POSE", "LOCAL_WITH_PARENT", "LOCAL", "LOCAL_OWNER_ORIENT", "CUSTOM"]


def vec(a, b, n=3):
    return [u(a, b) for _ in range(n)]


def turn(limit):
    return Matrix.Rotation(u(-limit, limit), 3, Vector(vec(-1, 1)))


def build(count):
    """Four controls, and chains that carry on from bone to bone and branch now and then."""
    ob = new_object("rig", bpy.data.armatures.new("rig"))
    ob.matrix_world = Matrix.LocRotScale(vec(-1, 1), turn(3), [u(0.7, 1.4)] * 3)
    made = []
    chains = []
    all_bones = edit(ob)
    for i in range(4):
        b = all_bones.new("C%d" % i)
        b.head = vec(-1.5, 1.5)
        b.tail = b.head + Vector(vec(-1, 1)).normalized() * 0.5
        b.roll = u(-3, 3)
    for i in range(count):
        b = all_bones.new("B%d" % i)
        if not made or random.random() < 0.2:
            parent, chain = (random.choice(made) if made else None), []
            chains.append(chain)
        else:
            chain = random.choice(chains[-2:])
            parent = all_bones[chain[-1]]
        b.parent = parent
        joined = bool(chain) and random.random() < 0.7
        b.head = parent.tail.copy() if joined else (parent.tail + Vector(vec(-0.2, 0.2)) if parent else Vector(vec(-0.5, 0.5)))
        b.tail = b.head + (Vector((0, 0.3, 1)) + Vector(vec(-0.8, 0.8))).normalized() * u(0.3, 0.8)
        b.use_connect = joined
        b.roll = u(-3, 3)
        b.bbone_x = b.bbone_z = 0.05
        chain.append(b.name)
        made.append(b)
    done()
    return ob, [c for c in chains if c]


def key(ob, curves):
    """Keys on everything that moves a bone, as (bone, channel, index, [frame, value, ...])."""
    names = ob.pose.bones.keys()
    for p in ob.pose.bones:
        free = p.name.startswith("C")
        p.rotation_mode = random.choice(["QUATERNION", "XYZ", "ZXY"])
        rot = "rotation_quaternion" if p.rotation_mode == "QUATERNION" else "rotation_euler"
        frames = sorted(random.sample(range(1, FRAMES + 1), 3))
        for path, make in (("location", lambda: vec(-0.6, 0.6) if free else vec(-0.1, 0.1)),
                           (rot, lambda: turn(2.0 if free else 0.7).to_quaternion() if rot != "rotation_euler" else vec(-0.6, 0.6)),
                           ("scale", lambda: vec(0.8, 1.25))):
            if path == "scale" and random.random() < 0.5:
                continue
            values = [make() for _ in frames]
            for f, v in zip(frames, values):
                setattr(p, path, v)
                p.keyframe_insert(path, frame=f)
            for i in range(len(values[0])):
                curves.append([names.index(p.name), path, i, [x for f, v in zip(frames, values) for x in (f, v[i])]])


def shape_flags(ob):
    for b in ob.data.bones:
        if b.name.startswith("B"):
            if random.random() < 0.3:
                b.inherit_scale = random.choice(INHERIT)
            b.use_inherit_rotation = random.random() > 0.1
            b.use_local_location = random.random() > 0.2
            if random.random() < 0.3:
                b.bbone_segments = random.randint(2, 6)
                b.bbone_mapping_mode = random.choice(["STRAIGHT", "CURVED"])


def pick_space(con, side):
    """Which spaces a constraint offers depends on its type, its owner and its target."""
    for space in random.sample(SPACES, len(SPACES)):
        try:
            setattr(con, side, space)
            return
        except TypeError:
            pass


def constrain(ob, name, kind, before, outside, controls_only):
    con = ob.pose.bones[name].constraints.new(kind)
    shuffle(con, RANGES, skip=("set_inverse_pending", "use_bbone_shape", "use_legacy_behavior"))
    con.influence = random.choice([1.0, u(0.2, 1)])
    pick_space(con, "owner_space")
    pick = ["C0", "C1", "C2", "C3"] if controls_only else before
    if kind == "CHILD_OF":
        con.set_inverse_pending = False
        con.inverse_matrix = Matrix.LocRotScale(vec(-1, 1), turn(3), None)
    if kind == "ARMATURE":
        for t in random.sample(pick, min(len(pick), 2)):
            new = con.targets.new()
            new.target, new.subtarget, new.weight = ob, t, u(0.2, 1)
    elif kind not in FREE:
        if random.random() < 0.8:
            con.target, con.subtarget = ob, random.choice(pick)
            if hasattr(con, "head_tail"):
                con.head_tail = random.choice([0, u(0, 1)])
                con.use_bbone_shape = random.random() < 0.5
        else:
            con.target = outside
        pick_space(con, "target_space")
    if "CUSTOM" in (con.owner_space, con.target_space):
        con.space_object, con.space_subtarget = ob, random.choice(pick)
    return con


def limits(p):
    for a in "xyz":
        if random.random() < 0.15:
            setattr(p, "lock_ik_" + a, True)
        elif random.random() < 0.2:
            setattr(p, "use_ik_limit_" + a, True)
            setattr(p, "ik_min_" + a, u(-1.5, -0.2))
            setattr(p, "ik_max_" + a, u(0.2, 1.5))
        if random.random() < 0.3:
            setattr(p, "ik_stiffness_" + a, u(0, 0.8))
    if random.random() < 0.3:
        p.ik_stretch = u(0.02, 0.4)


def solver(ob, chain, outside, kind):
    con = ob.pose.bones[chain[-1]].constraints.new(kind)
    con.influence = random.choice([1.0, u(0.4, 1)])
    con.chain_count = random.randint(min(2, len(chain)), len(chain))
    if kind == "SPLINE_IK":
        data = bpy.data.curves.new("path", "CURVE")
        data.dimensions = "3D"
        spline = data.splines.new("POLY")
        spline.points.add(6)
        at = Vector(vec(-0.5, 0.5))
        for p in spline.points:
            p.co, p.radius = (*at, 1), u(0.6, 1.4)
            at += (Vector((0.3, 0.2, 1)) + Vector(vec(-0.6, 0.6))) * 0.4
        con.target = new_object("path", data)
        con.target.matrix_world = Matrix.LocRotScale(vec(-0.5, 0.5), turn(2), [u(0.8, 1.2)] * 3)
        con.y_scale_mode = random.choice(["NONE", "FIT_CURVE", "BONE_ORIGINAL"])
        con.xz_scale_mode = random.choice(["NONE", "BONE_ORIGINAL", "INVERSE_PRESERVE", "VOLUME_PRESERVE"])
        return con
    for name in chain:
        limits(ob.pose.bones[name])
    con.iterations = random.choice([20, 100, 500])
    con.use_stretch = random.random() < 0.6
    con.use_rotation = random.random() < 0.3
    con.use_tail = len(chain) < 3 or random.random() < 0.8
    if random.random() < 0.8:
        con.target, con.subtarget = ob, random.choice(["C0", "C1"])
    else:
        con.target = outside
    if random.random() < 0.4:
        con.pole_target, con.pole_subtarget, con.pole_angle = ob, random.choice(["C2", "C3"]), u(-3, 3)
    return con


def aim(ob, target, name, weight=1.0):
    if target == ob:
        return {"bone": ob.pose.bones.find(name), "weight": weight}
    return {"world": flat(target.matrix_world), "weight": weight}


def stack(ob, p):
    out = []
    for c in p.constraints:
        r = settings(c)
        if c.type == "ARMATURE":
            r["targets"] = [aim(ob, t.target, t.subtarget, t.weight) for t in c.targets]
        elif c.type == "SPLINE_IK":
            pts = c.target.data.splines[0].points
            r["curve"] = {"points": [list(q.co[:3]) for q in pts], "radii": [q.radius for q in pts], "matrix": flat(c.target.matrix_world)}
        elif c.type not in FREE:
            r["targets"] = [aim(ob, c.target, c.subtarget)]
            if c.type == "IK" and c.pole_target:
                r["targets"].append(aim(ob, c.pole_target, c.pole_subtarget))
        if c.space_object:
            r["space"] = aim(ob, c.space_object, c.space_subtarget)
        out.append(r)
    return out


def ik(p):
    flag = 0
    for i, a in enumerate("xyz"):
        flag |= getattr(p, "lock_ik_" + a) << i | getattr(p, "use_ik_limit_" + a) << (3 + i)
    return {"flag": flag, "min": [getattr(p, "ik_min_" + a) for a in "xyz"], "max": [getattr(p, "ik_max_" + a) for a in "xyz"],
            "stiffness": [getattr(p, "ik_stiffness_" + a) for a in "xyz"], "stretch": p.ik_stretch}


def skin(ob):
    names = ob.pose.bones.keys()
    mesh = bpy.data.meshes.new("skin")
    points = [vec(-1.5, 1.5) for _ in range(24)]
    mesh.from_pydata(points, [], [])
    out = new_object("skin", mesh)
    out.matrix_world = Matrix.LocRotScale(vec(-0.5, 0.5), turn(1), vec(0.8, 1.2))
    for n in names:
        out.vertex_groups.new(name=n)
    weights = [[[g, u(0.1, 1)] for g in sorted(random.sample(range(len(names)), 3))] for _ in points]
    for i, w in enumerate(weights):
        for g, x in w:
            out.vertex_groups[g].add([i], x, "REPLACE")
    mod = out.modifiers.new("armature", "ARMATURE")
    mod.object = ob
    mod.use_deform_preserve_volume = random.random() < 0.5
    return out, {"world": flat(out.matrix_world), "points": points, "weights": weights, "volume": mod.use_deform_preserve_volume}


def undefined_order(ob):
    """Whether two solvers share bones and Blender may run them either way round.

    It makes the solver further from the root wait for the other one only when that one belongs to an
    earlier bone (`build_inter_ik_chains`). Otherwise the threads race: such a rig has two or more poses
    for the same frame.
    """
    chains = []
    for p in ob.pose.bones:
        for c in p.constraints:
            if c.type not in ("IK", "SPLINE_IK"):
                continue
            b, chain = p if c.type == "SPLINE_IK" or c.use_tail else p.parent, []
            while b and (c.chain_count == 0 or len(chain) < c.chain_count):
                chain.append(b.name)
                b = b.parent
            if any(before[-1] in chain[:-1] for before in chains):
                return True
            chains.append(chain)
    return False


def rows(m):
    return [m[r][c] for c in range(4) for r in range(3)]


def frames(ob, out):
    r = []
    for f in range(1, FRAMES + 1):
        bpy.context.scene.frame_set(f)
        graph = bpy.context.evaluated_depsgraph_get()
        r.append({"pose": [x for p in ob.evaluated_get(graph).pose.bones for x in rows(p.matrix)],
                  "skin": [x for v in out.evaluated_get(graph).data.vertices for x in v.co]})
    return r


def record(n):
    clear()
    ob, chains = build(12)
    learn_defaults(ob)
    outside = new_object("outside", None)
    outside.matrix_world = Matrix.LocRotScale(vec(-1.5, 1.5), turn(3), None)
    curves = []
    key(ob, curves)
    shape_flags(ob)
    chains.sort(key=len, reverse=True)
    solved = set()
    for i, chain in enumerate(chains[:1 + n % 3]):
        if len(chain) < 2:
            continue
        solver(ob, chain, outside, "SPLINE_IK" if n % 4 == 3 and i == 0 else "IK")
        solved |= set(chain)
    names = [b for b in ob.pose.bones.keys() if b.startswith("B")]
    names.sort(key=lambda x: int(x[1:]))
    for i, name in enumerate(names):
        before = ["C0", "C1", "C2", "C3"] + names[:i]
        for _ in range(random.choice([0, 0, 1, 2])):
            constrain(ob, name, random.choice(KINDS), before, outside, name in solved)
    if undefined_order(ob):
        return None
    out, mesh = skin(ob)
    bpy.context.view_layer.update()
    r = {"world": flat(ob.matrix_world), "bones": bones(ob.data), "channels": [channel(p) for p in ob.pose.bones], "ik": [ik(p) for p in ob.pose.bones],
         "stacks": [stack(ob, p) for p in ob.pose.bones], "curves": curves, "skin": mesh, "frames": []}
    r["frames"] = frames(ob, out)
    fcurves = ob.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
    for _ in range(4):
        old = [[k.co[1] for k in f.keyframe_points] for f in fcurves]
        for f in fcurves:
            for k in f.keyframe_points:
                k.co[1] = float(numpy.nextafter(numpy.float32(k.co[1]), numpy.float32(random.choice([-9, 9]))))
            f.update()
        for want, got in zip(r["frames"], frames(ob, out)):
            for what in ("pose", "skin"):
                d = max(abs(x - y) / max(1, abs(x)) for x, y in zip(want[what], got[what]))
                want[what + "_spread"] = float(numpy.maximum(want.get(what + "_spread", 0.0), d))
        for f, values in zip(fcurves, old):
            for k, v in zip(f.keyframe_points, values):
                k.co[1] = v
            f.update()
    return r


COUNT = int(os.environ.get("COUNT", "8"))
rigs, tries = [], 0
while len(rigs) < COUNT:
    r = record(tries)
    tries += 1
    if r:
        r["number"] = tries - 1
    # A scale of zero can end in a NaN, which JSON cannot hold.
    if r and all(numpy.isfinite(f["pose"] + f["skin"] + [f["pose_spread"], f["skin_spread"]]).all() for f in r["frames"]):
        rigs.append(r)
dump(os.environ.get("OUT", "rig.json"), rigs)
