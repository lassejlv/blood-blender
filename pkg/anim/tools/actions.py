# SPDX-License-Identifier: GPL-3.0-or-later
"""Records what editing slots, curves and groups of actions gives, and keying into actions."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from common import dump
from curves_common import KEYTYPE, keys, modifier

random.seed(5)
u = random.uniform
scene = bpy.context.scene
act = bpy.data.actions.new("a")
slot = act.slots.new("OBJECT", "s")
bag = act.layers.new("l").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)


def state():
    return {"curves": [{"path": f.data_path, "index": f.array_index, "group": f.group.name if f.group else ""} for f in bag.fcurves],
            "groups": [{"name": g.name, "count": len(g.channels)} for g in bag.groups]}


GROUPS = ["", "Loc", "Rot", "Arm", "Arm.001", "Arm.7"]
edits = []
for _ in range(160):
    n = len(bag.fcurves)
    kind = random.choice(["new", "new", "new", "group", "assign", "remove_group", "remove"]) if n else "new"
    e = {"kind": kind, "path": "", "index": 0, "group": "", "curve": 0}
    if kind == "new":
        e["path"], e["index"], e["group"] = random.choice(["a", "b", "c", "d", "e"]), random.randrange(4), random.choice(GROUPS)
        if bag.fcurves.find(e["path"], index=e["index"]):
            continue
        bag.fcurves.new(e["path"], index=e["index"], group_name=e["group"])
    elif kind == "group":
        e["group"] = random.choice(GROUPS)
        bag.groups.new(e["group"])
    elif kind == "assign":
        if not len(bag.groups):
            continue
        e["curve"], g = random.randrange(n), random.choice(list(bag.groups))
        e["group"] = g.name
        bag.fcurves[e["curve"]].group = g
    elif kind == "remove_group":
        if not len(bag.groups):
            continue
        e["curve"] = random.randrange(len(bag.groups))
        bag.groups.remove(bag.groups[e["curve"]])
    elif kind == "remove":
        e["curve"] = random.randrange(n)
        bag.fcurves.remove(bag.fcurves[e["curve"]])
    e["after"] = state()
    edits.append(e)

names = []
slots = bpy.data.actions.new("slots")
for _ in range(25):
    kind, name = random.choice(["OBJECT", "MESH"]), random.choice(["Cube", "Cube", "Slot", "Cube.001", "x.9", ".5", "7", "a.099", "a"])
    s = slots.slots.new(kind, name)
    names.append({"type": s.identifier[:2], "name": name, "identifier": s.identifier, "handle": s.handle})

assigns = []
for n in range(60):
    a = bpy.data.actions.new("assign")
    for _ in range(random.randint(0, 3)):
        s = a.slots.new(random.choice(["OBJECT", "OBJECT", "MESH"]), random.choice(["Cube", "Ball", "Other"]))
        if random.random() < 0.4:
            s.identifier = "XX" + s.identifier[2:]
    ob = bpy.data.objects.new(random.choice(["Cube", "Ball"]), None)
    ad = ob.animation_data_create()
    ad.last_slot_identifier = random.choice(["", "OBCube", "OBOther", "XXBall", "XXOther"])
    r = {"slots": [s.identifier for s in a.slots], "name": ob.name, "last": ad.last_slot_identifier}
    ad.action = a
    r["chosen"] = ad.action_slot_handle and list(s.handle for s in a.slots).index(ad.action_slot_handle)
    r["none"] = ad.action_slot is None
    assigns.append(r)
    bpy.data.objects.remove(ob)
    bpy.data.actions.remove(a)

ob = bpy.data.objects.new("keyed", None)
scene.collection.objects.link(ob)
keying = []
for n in range(40):
    a = bpy.data.actions.new("k")
    ad = ob.animation_data_create()
    ad.action = a
    ad.action_slot = a.slots.new("OBJECT", "k")
    cyclic = n % 2 == 0
    if cyclic:
        a.use_frame_range = a.use_cyclic = True
        a.frame_start, a.frame_end = 3, 3 + random.randint(4, 20)
    steps = []
    for _ in range(5):
        index, frame, value = random.randrange(3), float(random.randint(-20, 40)), u(-3, 3)
        ob.location[index] = value
        opts = {"INSERTKEY_CYCLE_AWARE"} if cyclic else random.choice([set(), {"INSERTKEY_REPLACE"}])
        group = random.choice(["", "G"])
        try:
            ob.keyframe_insert("location", index=index, frame=frame, options=opts, **({"group": group} if group else {}))
        except RuntimeError:
            pass
        b = a.layers[0].strips[0].channelbag(ad.action_slot) if a.layers else None
        steps.append({"index": index, "frame": frame, "value": value, "replace": "INSERTKEY_REPLACE" in opts, "group": group,
                      "curves": [{"index": f.array_index, "group": f.group.name if f.group else "", "keys": keys(f), "cycles": len(f.modifiers)} for f in b.fcurves] if b else []})
    keying.append({"cycle": [a.frame_start, a.frame_end] if cyclic else [], "steps": steps,
                   "range": list(a.frame_range), "curve_range": list(a.curve_frame_range)})
dump("actions.json", {"edits": edits, "names": names, "assigns": assigns, "keying": keying})
