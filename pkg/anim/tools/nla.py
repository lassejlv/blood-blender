# SPDX-License-Identifier: GPL-3.0-or-later
"""Records NLA stacks: what they evaluate to over a range of frames, and which values keying puts
into the edited action for a wanted result."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from common import dump
from curves_common import keys

random.seed(11)
u = random.uniform
scene = bpy.context.scene
PROPS = [("location", 3), ("scale", 3), ("rotation_quaternion", 4), ("rotation_axis_angle", 4), ('["x"]', 1)]
BLEND = ["REPLACE", "ADD", "SUBTRACT", "MULTIPLY", "COMBINE"]
EXTEND = ["HOLD", "HOLD_FORWARD", "NOTHING"]
ob = bpy.data.objects.new("ob", None)
scene.collection.objects.link(ob)
ob["x"] = 0.5
ob.rotation_mode = "QUATERNION"
actions = []


def curve(bag, path, index, a, b):
    fc = bag.fcurves.new(path, index=index)
    fc.auto_smoothing = random.choice(["NONE", "CONT_ACCEL"])
    x = a
    n = random.randint(1, 4)
    fc.keyframe_points.add(n)
    for i, k in enumerate(fc.keyframe_points):
        v = u(-2, 2) if path != "scale" else u(0.2, 2.5)
        k.co = (a if n == 1 else a + (b - a) * i / (n - 1), v)
        k.interpolation = random.choice(["BEZIER", "LINEAR"])
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    fc.extrapolation = random.choice(["CONSTANT", "LINEAR"])
    fc.update()


def curves(bag):
    return [{"path": f.data_path, "index": f.array_index, "extend": int(f.extrapolation == "LINEAR"), "smooth": f.auto_smoothing == "CONT_ACCEL", "keys": keys(f)} for f in bag.fcurves]


for n in range(14):
    act = bpy.data.actions.new("act%d" % n)
    slot = act.slots.new("OBJECT", "ob")
    bag = act.layers.new("l").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    a = float(random.randint(-3, 6))
    b = a + random.randint(5, 25)
    for path, length in PROPS:
        if random.random() < 0.7:
            for i in range(length):
                if path == "rotation_quaternion" or random.random() < 0.8:
                    curve(bag, path, i, a, b)
    if not bag.fcurves:
        curve(bag, "location", 0, a, b)
    actions.append((act, slot, bag))


def strip_data(s):
    return {"name": s.name, "kind": ["CLIP", "TRANSITION", "META", "SOUND"].index(s.type),
            "action": [x[0] for x in actions].index(s.action) if s.action else -1,
            "strips": [strip_data(c) for c in s.strips], "curves": [
                {"path": f.data_path, "index": 0, "extend": int(f.extrapolation == "LINEAR"), "smooth": f.auto_smoothing == "CONT_ACCEL", "keys": keys(f)} for f in s.fcurves],
            "f": [s.frame_start, s.frame_end, s.action_frame_start, s.action_frame_end, s.repeat, s.scale, s.blend_in, s.blend_out, s.influence, s.strip_time],
            "blend": BLEND.index(s.blend_type), "extend": EXTEND.index(s.extrapolation),
            "flags": [s.use_animated_influence, s.use_animated_time, s.use_animated_time_cyclic, s.use_sync_length, s.use_auto_blend, s.use_reverse, s.mute]}


def read():
    dg = bpy.context.evaluated_depsgraph_get()
    e = ob.evaluated_get(dg)
    return [*e.location, *e.scale, *e.rotation_quaternion, *e.rotation_axis_angle, e["x"]]


def set_all(v):
    ob.location, ob.scale, ob.rotation_quaternion, ob.rotation_axis_angle, ob["x"] = v[0:3], v[3:6], v[6:10], v[10:14], v[14]


window = bpy.context.window_manager.windows[0]
area = max(window.screen.areas, key=lambda a: a.width * a.height)
area.type = "NLA_EDITOR"
region = next(r for r in area.regions if r.type == "WINDOW")
bpy.context.view_layer.objects.active = ob
ob.select_set(True)


def run(op, **kw):
    with bpy.context.temp_override(window=window, area=area, region=region):
        return op(**kw)


ad = ob.animation_data_create()
cases = []
keyed = []
for n in range(70):
    if ad.use_tweak_mode:
        ad.use_tweak_mode = False
    for t in list(ad.nla_tracks):
        t.is_solo = False  # Blender keeps soloing after the solo track is gone
        ad.nla_tracks.remove(t)
    ad.action = None
    ad.use_nla = True
    for ti in range(random.randint(1, 4)):
        t = ad.nla_tracks.new()
        x = random.randint(-5, 15)
        for si in range(random.randint(1, 3)):
            act, slot, _ = random.choice(actions)
            s = t.strips.new("s", int(-(-x // 1)), act)
            s.action_slot = slot
            if random.random() < 0.4:
                s.scale = random.choice([0.5, 1.7, 2.0])
            if random.random() < 0.4:
                s.repeat = random.choice([2.0, 1.5, 0.7])
            s.use_reverse = random.random() < 0.25
            s.blend_type = random.choice(BLEND)
            s.extrapolation = random.choice(EXTEND)
            if random.random() < 0.4:
                s.blend_in, s.blend_out = u(0, 6), u(0, 6)
            if random.random() < 0.25:
                s.use_animated_influence = True
                f = s.fcurves.find("influence")
                f.keyframe_points[0].co = (s.frame_start, u(0, 1))
                f.keyframe_points.insert(s.frame_end, u(0, 1.4))
            if random.random() < 0.12:
                s.use_animated_time = True
                f = s.fcurves.find("strip_time")
                f.keyframe_points.insert(s.frame_start, u(-3, 5))
                f.keyframe_points.insert(s.frame_end, u(10, 60))
                s.use_animated_time_cyclic = random.random() < 0.5
            s.mute = random.random() < 0.06
            x = s.frame_end + random.choice([0, 0, 3, 7])
        t.mute = random.random() < 0.08
        if random.random() < 0.05:
            t.is_solo = True
    if n % 3 == 1:
        for t in ad.nla_tracks:
            for i, s in enumerate(t.strips):
                s.select = i < 2
        try:
            run(bpy.ops.nla.transition_add)
        except RuntimeError:
            pass
    if n % 4 == 2:
        t = ad.nla_tracks[0]
        for o in ad.nla_tracks:
            for s in o.strips:
                s.select = o == t
        run(bpy.ops.nla.meta_add)
        for s in t.strips:
            s.blend_type, s.extrapolation = random.choice(BLEND), random.choice(EXTEND)
    top = -1
    if random.random() < 0.6:
        top = random.randrange(len(actions))
        ad.action = actions[top][0]
        ad.action_slot = actions[top][1]
        ad.action_blend_type = random.choice(BLEND)
        ad.action_extrapolation = random.choice(EXTEND)
        ad.action_influence = random.choice([1.0, u(0, 1)])
    rest = [u(-1, 1) for _ in range(15)]
    frames = []
    times = [float(random.randint(-10, 90)) + random.choice([0, 0, 0.5]) for _ in range(12)]
    set_all(rest)
    for t in times:
        scene.frame_set(int(t // 1), subframe=t % 1)
        frames.append(read())
    # A power of a negative scale is not a number; JSON has no word for that.
    good = [i for i, f in enumerate(frames) if all(x == x for x in f)]
    times, frames = [times[i] for i in good], [frames[i] for i in good]
    tracks = [{"mute": t.mute, "solo": t.is_solo, "strips": [strip_data(s) for s in t.strips]} for t in ad.nla_tracks]
    cases.append({"tracks": tracks, "action": top, "blend": BLEND.index(ad.action_blend_type), "extend": EXTEND.index(ad.action_extrapolation),
                  "influence": ad.action_influence, "times": times, "frames": frames})

    # Key a wanted pose into a fresh copy of the edited action, or of the strip being tweaked.
    if top < 0 or any(t.is_solo for t in ad.nla_tracks):
        continue
    copy = actions[top][0].copy()
    ad.action = copy
    ad.action_slot = copy.slots[0]
    for t in times[:3]:
        t = float(int(t))
        scene.frame_set(int(t))
        want = [u(0.2, 2) for _ in range(15)]
        wants = {"location": want[0:3], "scale": want[3:6], "rotation_quaternion": want[6:10], "rotation_axis_angle": want[10:14], '["x"]': want[14:15]}
        for path, length in PROPS:
            index = random.choice([-1, random.randrange(length)]) if length > 1 else -1
            set_all(want)
            cb = copy.layers[0].strips[0].channelbag(copy.slots[0])
            for f in [f for f in cb.fcurves if f.data_path == path]:
                cb.fcurves.remove(f)
            try:
                ob.keyframe_insert(path, index=index, frame=t)
            except RuntimeError:
                pass
            got = {f.array_index: next(k.co[1] for k in f.keyframe_points if abs(k.co[0] - t) < 0.01) for f in cb.fcurves if f.data_path == path and len(f.keyframe_points)}
            if any(x != x for x in got.values()):
                continue
            keyed.append({"case": n, "time": t, "path": path, "index": index, "want": wants[path], "mask": [i in got for i in range(length)],
                          "keys": [got.get(i, 0.0) for i in range(length)]})
    ad.action = None
    bpy.data.actions.remove(copy)

dump("nla.json", {"actions": [{"slot": s.handle, "curves": curves(b)} for _, s, b in actions], "cases": cases, "keyed": keyed})

# Arranging strips, and playing while one is tweaked.


def track_data():
    return [{"mute": t.mute, "solo": t.is_solo, "strips": [strip_data(s) for s in t.strips]} for t in ad.nla_tracks]


def stack(blends):
    if ad.use_tweak_mode:
        run(bpy.ops.nla.tweakmode_exit)
    for t in list(ad.nla_tracks):
        t.is_solo = False
        ad.nla_tracks.remove(t)
    ad.action = None
    ad.action_influence = 1.0
    ad.action_blend_type, ad.action_extrapolation = "REPLACE", "HOLD"
    for ti in range(random.randint(2, 3)):
        t = ad.nla_tracks.new()
        x = random.randint(-5, 15)
        for si in range(random.randint(1, 3)):
            act, slot, _ = random.choice(actions)
            s = t.strips.new("s", int(-(-x // 1)), act)
            s.action_slot = slot
            s.blend_type = random.choice(BLEND)
            s.use_sync_length = random.random() < 0.7
            s.use_auto_blend = blends and random.random() < 0.8
            s.select = False
            x = s.frame_end + random.choice([0, 1, 3, 7])


edits = []
for n in range(60):
    stack(True)
    kind = ["scale", "repeat", "push_down", "metas", "tweak"][n % 5]
    t = random.randrange(len(ad.nla_tracks))
    i = random.randrange(len(ad.nla_tracks[t].strips))
    s = ad.nla_tracks[t].strips[i]
    e = {"kind": kind, "track": t, "strip": i, "value": 0.0, "action": -1, "influence": 1.0, "before": [], "after": [], "times": [], "frames": [], "upper": False}
    if kind in ("scale", "repeat"):
        ad.nla_tracks[0].strips[0].repeat = 1.0  # settles the automatic blends
        e["before"] = track_data()
        e["value"] = random.choice([0.5, 1.5, 2.0, 3.0])
        setattr(s, kind, e["value"])
    elif kind == "push_down":
        for tr in ad.nla_tracks:
            for st in tr.strips:
                st.use_auto_blend = False
        e["action"] = random.randrange(len(actions))
        ad.action, ad.action_slot = actions[e["action"]][0], actions[e["action"]][1]
        ad.action_influence = e["influence"] = random.choice([1.0, 0.4])
        e["before"] = track_data()
        run(bpy.ops.nla.action_pushdown, track_index=-1)
    elif kind == "metas":
        for st in ad.nla_tracks[t].strips:
            st.use_auto_blend = False
            st.select = random.random() < 0.8
        for tr in ad.nla_tracks:
            for st in tr.strips:
                st.use_auto_blend = False
        e["selected"] = [st.select for st in ad.nla_tracks[t].strips]
        if not any(e["selected"]):
            continue
        e["before"] = track_data()
        run(bpy.ops.nla.meta_add)
    elif kind == "tweak":
        e["action"] = random.randrange(len(actions))
        ad.action, ad.action_slot = actions[e["action"]][0], actions[e["action"]][1]
        ad.action_influence = e["influence"] = u(0.2, 1)
        for tr in ad.nla_tracks:
            tr.select = tr == ad.nla_tracks[t]
            for st in tr.strips:
                st.use_auto_blend = False
        ad.nla_tracks.active = ad.nla_tracks[t]
        s.select = True
        e["before"] = track_data()
        e["upper"] = n % 2 == 0
        run(bpy.ops.nla.tweakmode_enter, use_upper_stack_evaluation=e["upper"])
        if not ad.use_tweak_mode:
            print("no tweak mode")
            continue
        for _ in range(8):
            f = random.randint(-10, 80)
            set_all([0.25] * 15)
            scene.frame_set(f)
            r = read()
            if all(x == x for x in r):
                e["times"].append(float(f))
                e["frames"].append(r)
        run(bpy.ops.nla.tweakmode_exit)
    e["after"] = track_data()
    e.setdefault("selected", [])
    edits.append(e)
dump("nla_edits.json", {"actions": [{"slot": s.handle, "curves": curves(b)} for _, s, b in actions], "cases": edits})
