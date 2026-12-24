# SPDX-License-Identifier: GPL-3.0-or-later
"""Records F-curves: handles, values, modifiers and key editing."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from common import dump

random.seed(7)
u = random.uniform

action = bpy.data.actions.new("a")
slot = action.slots.new("OBJECT", "ob")
bag = action.layers.new("l").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
made = 0


def enum(owner, prop, name):
    return owner.bl_rna.properties[prop].enum_items[name].value


def new_curve():
    global made
    made += 1
    return bag.fcurves.new('["p%d"]' % made)


INTERP = ["CONSTANT", "LINEAR", "BEZIER", "BACK", "BOUNCE", "CIRC", "CUBIC", "ELASTIC", "EXPO", "QUAD", "QUART", "QUINT", "SINE"]
EASING = ["AUTO", "EASE_IN", "EASE_OUT", "EASE_IN_OUT"]
HANDLE = ["FREE", "AUTO", "VECTOR", "ALIGNED", "AUTO_CLAMPED"]
KEYTYPE = ["KEYFRAME", "EXTREME", "BREAKDOWN", "JITTER", "MOVING_HOLD", "GENERATED"]


def key(k):
    return [*k.handle_left, *k.co, *k.handle_right, float(k.back), float(k.amplitude), float(k.period),
            enum(k, "interpolation", k.interpolation), enum(k, "easing", k.easing),
            HANDLE.index(k.handle_left_type), HANDLE.index(k.handle_right_type), KEYTYPE.index(k.type),
            int(k.select_left_handle), int(k.select_control_point), int(k.select_right_handle)]


def keys(fc):
    return [key(k) for k in fc.keyframe_points]


def fill(fc, n, start=0.0, gap=(0.5, 12), amp=10, handles=None, interp=None):
    fc.keyframe_points.add(n)
    x = start
    flat = random.random() < 0.2
    for k in fc.keyframe_points:
        k.co = (x, 1.0 if flat and random.random() < 0.6 else u(-amp, amp))
        x += u(*gap)
        k.handle_left_type = random.choice(handles or HANDLE)
        k.handle_right_type = random.choice(handles or HANDLE)
        k.handle_left = (k.co[0] - u(0, 6), k.co[1] + u(-5, 5))
        k.handle_right = (k.co[0] + u(0, 6), k.co[1] + u(-5, 5))
        k.interpolation = random.choice(interp or INTERP)
        k.easing = random.choice(EASING)
        k.back = u(0, 3)
        k.amplitude = random.choice([0.0, u(0, 3), u(5, 20)])
        k.period = random.choice([0.0, u(0.5, 8)])
        sel = random.random() < 0.5
        k.select_left_handle = k.select_control_point = k.select_right_handle = sel


def record(fc, before, count=60):
    ks = fc.keyframe_points
    a = ks[0].co[0] - 9.37 if len(ks) else 0.0
    b = ks[-1].co[0] + 9.61 if len(ks) else 50.0
    step = (b - a) / count
    times = [a + step * i for i in range(count)] + [k.co[0] for k in ks] + [round(a + step * i) for i in range(0, count, 7)]
    return {"extend": 0 if fc.extrapolation == "CONSTANT" else 1, "smooth": fc.auto_smoothing == "CONT_ACCEL",
            "before": before, "after": keys(fc), "times": times, "values": [fc.evaluate(t) for t in times]}


curves = []
for n in range(90):
    fc = new_curve()
    fc.extrapolation = random.choice(["CONSTANT", "LINEAR"])
    fc.auto_smoothing = random.choice(["NONE", "CONT_ACCEL"])
    if n < 39:
        fill(fc, random.randint(2, 5), interp=[INTERP[n % 13]])
    elif n < 65:
        fill(fc, random.randint(2, 9), handles=["AUTO", "AUTO_CLAMPED"], interp=["BEZIER"])
    elif n < 68:
        fill(fc, 1)
    else:
        fill(fc, random.randint(2, 9), interp=["BEZIER"])
    before = keys(fc)
    fc.update()
    curves.append(record(fc, before))
dump("curves.json", curves)


def modifier(m):
    d = {"type": m.type, "mute": m.mute, "use_range": m.use_restricted_range, "use_influence": m.use_influence,
         "f": [m.frame_start, m.frame_end, m.blend_in, m.blend_out, m.influence], "p": [], "i": []}
    if m.type == "GENERATOR":
        d["i"] = [int(m.mode == "POLYNOMIAL_FACTORISED"), int(m.use_additive)]
        d["p"] = list(m.coefficients)
    elif m.type == "FNGENERATOR":
        d["i"] = [enum(m, "function_type", m.function_type), int(m.use_additive)]
        d["p"] = [m.amplitude, m.phase_multiplier, m.phase_offset, m.value_offset]
    elif m.type == "ENVELOPE":
        d["p"] = [m.reference_value, m.default_min, m.default_max]
        for c in m.control_points:
            d["p"] += [c.min, c.max, c.frame]
    elif m.type == "CYCLES":
        d["i"] = [enum(m, "mode_before", m.mode_before), enum(m, "mode_after", m.mode_after), m.cycles_before, m.cycles_after]
    elif m.type == "NOISE":
        d["i"] = [enum(m, "blend_type", m.blend_type), m.depth, int(m.use_legacy_noise)]
        d["p"] = [m.scale, m.strength, m.phase, m.offset, m.lacunarity, m.roughness]
    elif m.type == "LIMITS":
        d["i"] = [int(m.use_min_x), int(m.use_max_x), int(m.use_min_y), int(m.use_max_y)]
        d["p"] = [m.min_x, m.max_x, m.min_y, m.max_y]
    elif m.type == "STEPPED":
        d["i"] = [int(m.use_frame_start), int(m.use_frame_end)]
        d["p"] = [m.frame_step, m.frame_offset, m.frame_start, m.frame_end]
    elif m.type == "SMOOTH":
        d["i"] = [m.filter_width]
        d["p"] = [m.sigma]
    return d


def randomize(m, n):
    if m.type == "GENERATOR":
        m.mode = ["POLYNOMIAL", "POLYNOMIAL_FACTORISED"][n % 2]
        m.poly_order = random.randint(1, 4)
        m.coefficients = [u(-1.5, 1.5) for _ in m.coefficients]
        m.use_additive = random.random() < 0.5
    elif m.type == "FNGENERATOR":
        m.function_type = ["SIN", "COS", "TAN", "SQRT", "LN", "SINC"][n % 6]
        m.use_additive = random.random() < 0.5
        m.amplitude, m.phase_multiplier, m.phase_offset, m.value_offset = u(-3, 3), u(-1, 1), u(-3, 3), u(-2, 2)
    elif m.type == "ENVELOPE":
        m.reference_value, m.default_min, m.default_max = u(-1, 1), u(-3, -0.5), u(0.5, 3)
        for t in sorted(u(-5, 40) for _ in range(random.randint(0, 4))):
            c = m.control_points.add(t)
            c.min, c.max = u(-4, 0), u(0, 4)
    elif m.type == "CYCLES":
        modes = ["NONE", "REPEAT", "REPEAT_OFFSET", "MIRROR"]
        m.mode_before, m.mode_after = modes[n % 4], modes[(n // 4 + n) % 4]
        m.cycles_before, m.cycles_after = random.choice([0, 0, 1, 2]), random.choice([0, 0, 1, 2])
    elif m.type == "NOISE":
        m.blend_type = ["REPLACE", "ADD", "SUBTRACT", "MULTIPLY"][n % 4]
        m.scale, m.strength, m.phase, m.offset = random.choice([u(0.3, 9), 0.0 if n % 9 == 8 else 1.0]), u(0, 5), u(-50, 50), u(-20, 20)
        m.depth, m.lacunarity, m.roughness, m.use_legacy_noise = random.randint(0, 5), u(1, 4), u(0, 1), n % 3 == 0
    elif m.type == "LIMITS":
        m.use_min_x, m.use_max_x, m.use_min_y, m.use_max_y = [random.random() < 0.6 for _ in range(4)]
        m.min_x, m.max_x, m.min_y, m.max_y = u(-3, 5), u(10, 30), u(-5, 0), u(0, 5)
    elif m.type == "STEPPED":
        m.use_frame_start, m.use_frame_end = random.random() < 0.5, random.random() < 0.5
        m.frame_step, m.frame_offset, m.frame_start, m.frame_end = u(0.5, 6), u(-3, 3), u(-3, 5), u(10, 30)
    elif m.type == "SMOOTH":
        m.sigma, m.filter_width = u(0.1, 2), random.randint(1, 9)
    if m.type != "CYCLES" and random.random() < 0.3:
        m.use_restricted_range = True
        m.frame_start, m.frame_end = u(-5, 8), u(12, 40)
        m.blend_in, m.blend_out = random.choice([0, u(0, 5)]), random.choice([0, u(0, 5)])
    if random.random() < 0.3:
        m.use_influence = True
        m.influence = u(0, 1)
    if random.random() < 0.06:
        m.mute = True


TYPES = ["GENERATOR", "FNGENERATOR", "ENVELOPE", "CYCLES", "NOISE", "LIMITS", "STEPPED", "SMOOTH"]
modified = []
for n in range(110):
    fc = new_curve()
    fc.extrapolation = random.choice(["CONSTANT", "LINEAR"])
    fc.auto_smoothing = random.choice(["NONE", "CONT_ACCEL"])
    fill(fc, random.randint(2, 6), handles=["AUTO", "AUTO_CLAMPED"] if n % 3 else None, interp=["BEZIER", "BEZIER", "LINEAR"])
    before = keys(fc)
    if n < 72:
        kinds = [TYPES[n % 8]]
    else:
        kinds = random.sample(TYPES, random.randint(2, 4))
        kinds.sort(key=lambda t: t != "CYCLES")
    mods = []
    for i, t in enumerate(kinds):
        m = fc.modifiers.new(t)
        randomize(m, n // 8 + i)
        mods.append(modifier(m))
    fc.update()
    r = record(fc, before, 50)
    r["modifiers"] = mods
    modified.append(r)
dump("curve_modifiers.json", modified)

ob = bpy.data.objects.new("ob", None)
bpy.context.scene.collection.objects.link(ob)
ob.animation_data_create().action = action
ob.animation_data.action_slot = slot

edits = []
for n in range(50):
    cyclic = n % 3 == 0
    fc = bag.fcurves.find("location", index=0)
    if fc:
        bag.fcurves.remove(fc)
    fc = bag.fcurves.new("location", index=0)
    fc.auto_smoothing = random.choice(["NONE", "CONT_ACCEL"])
    count = random.randint(2 if cyclic else 0, 6)
    if count:
        fill(fc, count, gap=(2, 9), handles=["AUTO", "AUTO_CLAMPED"] if cyclic else None,
             interp=["BEZIER", "BEZIER", "BEZIER", "LINEAR", "SINE"])
    mods = []
    if cyclic:
        m = fc.modifiers.new("CYCLES")
        m.mode_before, m.mode_after = random.choice([("REPEAT", "REPEAT"), ("REPEAT_OFFSET", "REPEAT"), ("REPEAT_OFFSET", "REPEAT_OFFSET")])
        mods.append(modifier(m))
    fc.update()
    before = keys(fc)
    steps = []
    for _ in range(6):
        names = ("NEEDED", "REPLACE", "CYCLE_AWARE") if cyclic else ("NEEDED", "REPLACE", "FAST")
        opts = {o for o in names if random.random() < (0.7 if o == "CYCLE_AWARE" else 0.25)}
        ks = fc.keyframe_points
        frame = random.choice([u(-10, 45), float(random.randint(-5, 40)), ks[random.randrange(len(ks))].co[0] if len(ks) else 3.0])
        value = random.choice([u(-10, 10), fc.evaluate(frame)])
        kt = random.choice(KEYTYPE)
        if cyclic:
            ob.location[0] = value
            ob.keyframe_insert("location", index=0, frame=frame, options={"INSERTKEY_" + o for o in opts}, keytype=kt)
        else:
            fc.keyframe_points.insert(frame, value, options=opts, keyframe_type=kt)
        steps.append({"at": [frame, value], "options": [o in opts for o in ("NEEDED", "REPLACE", "FAST", "CYCLE_AWARE")],
                      "key_type": KEYTYPE.index(kt), "keys": keys(fc)})
    edits.append({"smooth": fc.auto_smoothing == "CONT_ACCEL", "before": before, "modifiers": mods, "steps": steps})
dump("curve_edits.json", edits)

sorts = []
for n in range(20):
    fc = new_curve()
    fill(fc, random.randint(2, 12), interp=["BEZIER", "LINEAR"])
    for k in fc.keyframe_points:
        k.co[0] = random.choice([u(0, 20), float(random.randint(0, 8)), random.randint(0, 8) + 0.004])
    before = keys(fc)
    fc.update()
    sorts.append({"smooth": True, "before": before, "after": keys(fc)})
dump("curve_sorts.json", sorts)

# Editing through the graph editor's operators, one curve at a time.
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
window = bpy.context.window_manager.windows[0]
area = max(window.screen.areas, key=lambda a: a.width * a.height)
area.type = "GRAPH_EDITOR"
region = next(r for r in area.regions if r.type == "WINDOW")


def run(op, **kw):
    with bpy.context.temp_override(window=window, area=area, region=region):
        return op(**kw)


ops = []
for n in range(60):
    for old in list(bag.fcurves):
        bag.fcurves.remove(old)
    fc = bag.fcurves.new("location", index=0)
    fc.auto_smoothing = random.choice(["NONE", "CONT_ACCEL"])
    kind = ["clean", "bake_keys", "bake", "samples", "delete", "snap"][n % 6]
    fill(fc, random.randint(2, 9), gap=(0.1, 0.8) if kind == "snap" else (0.7, 9), interp=["BEZIER"])
    fc.update()
    if kind == "clean":
        for i, k in enumerate(fc.keyframe_points):
            if i and random.random() < 0.6:
                k.co[1] = fc.keyframe_points[i - 1].co[1] + random.choice([0, 0.02])
        fc.update()
    fc.select = True
    before = keys(fc)
    args = []
    if kind == "clean":
        t = random.choice([0.001, 0.05])
        args = [t]
        run(bpy.ops.graph.clean, threshold=t, channels=False)
    elif kind == "bake_keys":
        run(bpy.ops.graph.bake_keys)
    elif kind == "bake":
        a, b, step, outside = random.randint(-3, 5), random.randint(8, 40), random.choice([1.0, 2.0, 0.5]), random.random() < 0.5
        args = [a, b, step, int(outside)]
        run(bpy.ops.anim.channels_bake, use_scene_range=False, range=(a, b), step=step, remove_outside_range=outside, interpolation_type="BEZIER")
    elif kind == "samples":
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 30
        run(bpy.ops.graph.keys_to_samples)
        middle = [list(p.co) for p in fc.sampled_points]
        args = [fc.evaluate(t) for t in (-3, 1, 7.25, 12.5, 29.99, 30, 44)]
        run(bpy.ops.graph.samples_to_keys)
        ops.append({"kind": "to_samples", "smooth": fc.auto_smoothing == "CONT_ACCEL", "before": before, "args": args, "after": middle})
        fc = bag.fcurves[0]
        ops.append({"kind": "to_keys", "smooth": fc.auto_smoothing == "CONT_ACCEL", "before": before, "args": [], "after": keys(fc)})
        continue
    elif kind == "snap":
        run(bpy.ops.graph.snap, type="NEAREST_FRAME")
    elif kind == "delete":
        run(bpy.ops.graph.delete, confirm=False)
    after = keys(bag.fcurves[0]) if len(bag.fcurves) else []
    ops.append({"kind": kind, "smooth": fc.auto_smoothing == "CONT_ACCEL" if len(bag.fcurves) else False, "before": before, "args": args, "after": after})

for n in range(60):
    for old in list(bag.fcurves):
        bag.fcurves.remove(old)
    fc = bag.fcurves.new("location", index=0)
    fc.auto_smoothing = random.choice(["NONE", "CONT_ACCEL"])
    kind = ["drag", "action_snap", "drag", "drag_keys"][n % 4]
    area.type = "DOPESHEET_EDITOR" if kind == "action_snap" else "GRAPH_EDITOR"
    region = next(r for r in area.regions if r.type == "WINDOW")
    fill(fc, random.randint(2, 9), gap=(0.1, 0.8) if kind == "action_snap" else (0.7, 9), interp=["BEZIER"])
    for k in fc.keyframe_points:
        k.co[0] = round(k.co[0]) if kind != "action_snap" else k.co[0]
        k.handle_left_type, k.handle_right_type = random.choice(HANDLE), random.choice(HANDLE)
    fc.update()
    fc.select = True
    for k in fc.keyframe_points:
        k.select_control_point = random.random() < 0.4
        k.select_left_handle, k.select_right_handle = random.random() < 0.4, random.random() < 0.4
    before, args = keys(fc), []
    if kind == "action_snap":
        run(bpy.ops.action.snap, type="NEAREST_FRAME")
    else:
        area.spaces[0].show_handles = kind == "drag"
        args = [float(random.randint(-6, 6)), round(random.uniform(-2, 2), 2)]
        run(bpy.ops.transform.translate, value=(*args, 0))
    ops.append({"kind": kind, "smooth": fc.auto_smoothing == "CONT_ACCEL", "before": before, "args": args, "after": keys(fc)})
dump("curve_ops.json", ops)
