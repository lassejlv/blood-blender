# SPDX-License-Identifier: GPL-3.0-or-later
"""Records the constraints that only need matrices, on objects and on bones, with random settings,
in random spaces, on frames of an animated scene. Also the defaults of all types."""
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from constraint_common import *

random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
KEYS = [1, 11, 21, 31, 41]
FRAMES = [4, 13, 26, 38]

place = link("place", mode="YXZ")
custom = link("custom", mode="ZYX")
mother = link("mother")
owners = {
    "free": [link("free" + t) for t in ("", "0")],
    "quat": [link("quat" + t, mode="QUATERNION") for t in ("", "0")],
}
child = [link("child", mode="ZXY", parent=mother)]
child.append(link("child0", mode="ZXY"))
child[1].parent, child[1].matrix_parent_inverse = mother, child[0].matrix_parent_inverse
owners["child"] = child
targets = [link("target", mode="YZX"), link("led", mode="AXIS_ANGLE", parent=mother)]

HERO = [{"name": "root", "mode": "XYZ"}, {"name": "stray", "mode": "ZXY", "use_local_location": False}]
for i, scale in enumerate(SCALE):
    HERO.append({"name": "turn" + str(i), "parent": "root", "inherit_scale": scale, "mode": ORDERS[i], "use_local_location": i != 2})
    HERO.append({"name": "still" + str(i), "parent": "root", "inherit_scale": scale, "use_inherit_rotation": False, "use_local_location": i != 4})
hero = rig("hero", HERO, mode="XZY", parent=mother, twins=2)
other = rig("other", [
    {"name": "one", "mode": "YXZ"}, {"name": "two", "parent": "one", "inherit_scale": "ALIGNED"},
    {"name": "bend", "parent": "one", "bbone_segments": 4, "bbone_curveinx": 0.4, "bbone_curveoutz": -0.5, "bbone_rollout": 0.7},
    {"name": "bow", "bbone_segments": 3, "bbone_curveinz": 0.6, "bbone_curveoutx": 0.3, "mode": "ZYX"},
])[0]

cube = bpy.data.meshes.new("cloud")
cube.from_pydata([vec(-1, 1) for _ in range(9)], [], [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 4, 8)])
cloud = link("cloud", cube)
group = cloud.vertex_groups.new(name="some")
for v in (0, 2, 4, 5, 8):
    group.add([v], u(0.1, 1), "REPLACE")
lattice = bpy.data.lattices.new("net")
lattice.points_u = 3
net = link("net", lattice)
near, far = net.vertex_groups.new(name="near"), net.vertex_groups.new(name="far")
near.add([0, 3, 7, 10], 0.5, "REPLACE")
far.add([3, 7, 8], 1.0, "REPLACE")

for item in [place, custom, mother, *targets, other, cloud, net]:
    animate([item], KEYS, flip=item is targets[0])
for pair in [*owners.values(), hero]:
    animate(pair, KEYS)
for b in HERO:
    animate([ob.pose.bones[b["name"]] for ob in hero], KEYS, 1.0, (0.6, 1.5))
for b in other.pose.bones:
    animate([b], KEYS, 1.0, (0.6, 1.5))

learn_defaults(place)
RANGES = {
    "COPY_LOCATION": {"head_tail": (0, 1)},
    "COPY_SCALE": {"power": (-1.5, 2.5)},
    "COPY_TRANSFORMS": {"head_tail": (0, 1)},
    "LIMIT_DISTANCE": {"head_tail": (0, 1), "distance": (0.5, 6)},
    "LIMIT_LOCATION": {"_x": (-2, 2), "_y": (-2, 2), "_z": (-2, 2)},
    "LIMIT_ROTATION": {"_x": (-4, 4), "_y": (-4, 4), "_z": (-4, 4)},
    "LIMIT_SCALE": {"_x": (0.2, 2), "_y": (0.2, 2), "_z": (0.2, 2)},
    "MAINTAIN_VOLUME": {"volume": (0.2, 2)},
    "TRANSFORM": {"_rot": (-3, 3), "_scale": (0.2, 2), "_x": (-3, 3), "_y": (-3, 3), "_z": (-3, 3)},
    "DAMPED_TRACK": {"head_tail": (0, 1)},
    "LOCKED_TRACK": {"head_tail": (0, 1)},
    "STRETCH_TO": {"head_tail": (0, 1), "rest_length": (0.5, 5), "bulge": (0.2, 2.5), "bulge_min": (0, 1), "bulge_max": (1, 2.5), "bulge_smooth": (0, 1)},
    "TRACK_TO": {"head_tail": (0, 1)},
    "CHILD_OF": {},
    "FLOOR": {"offset": (-2, 2)},
    "PIVOT": {"head_tail": (0, 1), "offset": (-2, 2)},
}
KEPT = {"LIMIT_DISTANCE": "distance", "STRETCH_TO": "rest_length"}
NO_TARGET = {"LIMIT_LOCATION", "LIMIT_ROTATION", "LIMIT_SCALE", "MAINTAIN_VOLUME"}
BONES = [b["name"] for b in HERO]
AIMS = [(targets[0], ""), (targets[1], ""), (other, "one"), (other, "two"), (other, "bend"), (other, "bow"), (cloud, "some"), (net, "near"), (cloud, "")]
OWNER_SPACES = ["WORLD", "CUSTOM", "LOCAL"], ["WORLD", "CUSTOM", "LOCAL", "POSE", "LOCAL_WITH_PARENT"]
TARGET_SPACES = ["WORLD", "CUSTOM", "LOCAL"], ["WORLD", "CUSTOM", "LOCAL", "POSE", "LOCAL_WITH_PARENT", "LOCAL_OWNER_ORIENT"]
layer = bpy.context.view_layer


def pick_owner(i, bone):
    if bone:
        name = BONES[i % len(BONES)]
        return hero[0].pose.bones[name], (hero[1], name)
    pair = list(owners.values())[i % 3]
    return pair[0], (pair[1], "")


def add(owner, kind, aim=None, spaces=("WORLD", "WORLD"), space=(custom, "")):
    con = owner.constraints.new(kind)
    if kind not in NO_TARGET and aim:
        con.target = aim[0]
        con.subtarget = aim[1]
        con.target_space = spaces[1]
    con.owner_space = spaces[0]
    if "CUSTOM" in spaces:
        con.space_object = space[0]
        con.space_subtarget = space[1]
    return con


def axes_differ(c):
    a, b = {"TRACK_TO": ("track_axis", "up_axis"), "LOCKED_TRACK": ("track_axis", "lock_axis")}.get(c.type, (None, None))
    return not a or getattr(c, a)[-1] != getattr(c, b)[-1]


def read(owner):
    if isinstance(owner, bpy.types.PoseBone):
        return flat(hero[0].evaluated_get(layer.depsgraph).pose.bones[owner.name].matrix)
    return flat(owner.evaluated_get(layer.depsgraph).matrix_world)


def record(scene, cons, owner, twin, aims, space=(custom, "")):
    case = {
        "stack": [settings(c) for c in cons], "owner": scene.target(*twin),
        "targets": [[scene.target(*a)] if a and c.type not in NO_TARGET else [] for c, a in zip(cons, aims)],
    }
    if any("CUSTOM" in (c.owner_space, c.target_space) for c in cons):
        case["space"] = scene.target(*space)
    layer.update()
    assert all(c.is_valid == axes_differ(c) for c in cons), [c.type for c in cons]
    case["got"] = read(owner)
    for c, s in zip(cons, case["stack"]):
        if c.type == "CHILD_OF" and s["set"].get("set_inverse_pending", True):
            case["kept"] = flat(c.inverse_matrix)
        if c.type in KEPT and KEPT[c.type] not in s["set"] and len(cons) == 1:
            case["kept"] = [getattr(c, KEPT[c.type])]
    for c in list(owner.constraints):
        owner.constraints.remove(c)
    return case


scenes, cases, spaces, stacks = [], [], [], []
for n, frame in enumerate(FRAMES):
    bpy.context.scene.frame_set(frame)
    scene = Scene()

    for k, kind in enumerate(RANGES | {"COPY_ROTATION": {}}):
        for bone in (False, True):
            for i in range(4):
                owner, twin = pick_owner(random.randrange(100), bone)
                aim = AIMS[(n * 2 + i + k) % len(AIMS)]
                if kind == "PIVOT" and i == 3:
                    aim = None
                ts = random.choice(TARGET_SPACES[bool(aim and aim[0] is other)])
                con = add(owner, kind, aim, (random.choice(OWNER_SPACES[bone]), ts))
                if kind == "CHILD_OF":
                    con.owner_space = "POSE" if bone else "WORLD"
                shuffle(con, RANGES.get(kind, {}))
                if kind == "CHILD_OF":
                    con.inverse_matrix = Matrix.LocRotScale(vec(-1, 1), rotation("QUATERNION"), vec(0.5, 1.5))
                    con.set_inverse_pending = i == 3  # setting the matrix clears it
                if kind in ("LIMIT_DISTANCE", "STRETCH_TO") and i == 3:
                    setattr(con, "distance" if kind == "LIMIT_DISTANCE" else "rest_length", 0)
                if i < 2:
                    con.influence = u(0.1, 0.9)
                cases.append({"scene": n} | record(scene, [con], owner, twin, [aim]))

    for a, aim in enumerate([targets[n % 2], (other, "two"), (other, "bend")]):
        aim = aim if isinstance(aim, tuple) else (aim, "")
        for bone in (False, True):
            for o, os_ in enumerate(OWNER_SPACES[bone]):
                for t, ts in enumerate(TARGET_SPACES[aim[0] is other]):
                    if (a + o + t) % 2 != n % 2:
                        continue
                    owner, twin = pick_owner(o * 6 + t + n * 5 + a, bone)
                    space = [(custom, ""), (other, "one"), (cloud, "some"), (mother, "")][(o + t + a) % 4]
                    con = add(owner, "COPY_TRANSFORMS", aim, (os_, ts), space)
                    con.mix_mode = ["REPLACE", "BEFORE_FULL", "AFTER_SPLIT"][(o + t + n) % 3]
                    spaces.append({"scene": n} | record(scene, [con], owner, twin, [aim], space))

    for i in range(12):
        bone = i % 2 == 1
        owner, twin = pick_owner(random.randrange(100), bone)
        cons, aims = [], []
        for kind in random.sample([k for k in RANGES if k != "CHILD_OF"], 5):
            aim = random.choice(AIMS)
            con = add(owner, kind, aim, (random.choice(OWNER_SPACES[bone]), random.choice(TARGET_SPACES[aim[0] is other])))
            shuffle(con, RANGES[kind])
            con.influence = random.choice([0.0, 1.0, u(0, 1)])
            con.mute = random.random() < 0.15
            cons.append(con)
            aims.append(aim)
        stacks.append({"scene": n} | record(scene, cons, owner, twin, aims))
    scenes.append(scene.dump())

for s in scenes:
    s["groups"] = {}
group_scenes = []
for frame in FRAMES:
    bpy.context.scene.frame_set(frame)
    world = cloud.evaluated_get(layer.depsgraph)
    group_scenes.append({
        "some": {
            "positions": [list(v.co) for v in world.data.vertices], "normals": [list(v.vector) for v in world.data.vertex_normals],
            "weights": [sum(g.weight for g in v.groups if g.group == 0) for v in cube.vertices],
        },
        "near": {
            "positions": [list(p.co_deform) for p in lattice.points], "weights": [sum(g.weight for g in p.groups if g.group == 0) for p in lattice.points],
            "counts": [len(p.groups) for p in lattice.points],
        },
    })
for s, g in zip(scenes, group_scenes):
    s["groups"] = g

dump("constraint_transform.json", {"scenes": scenes, "cases": cases})
dump("constraint_stack.json", {"spaces": spaces, "stacks": stacks})

defaults = []
for bone in (False, True):
    owner = hero[0].pose.bones["root"] if bone else owners["free"][0]
    for item in bpy.types.Constraint.bl_rna.properties["type"].enum_items:
        if not bone and item.identifier in ("IK", "SPLINE_IK"):
            continue
        con = owner.constraints.new(item.identifier)
        defaults.append({"bone": bone} | settings(con, True))
        owner.constraints.remove(con)
dump("constraint_defaults.json", defaults)
