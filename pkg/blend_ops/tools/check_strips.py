# SPDX-License-Identifier: GPL-3.0-or-later
"""Whether the real Blender finds the same timeline in a file after this program wrote it anew.

    ~/blender/blender -b --factory-startup -P pkg/blend_ops/tools/check_strips.py -- MAKE FILE.blend
    blend_ops.anew.main FILE.blend NEW.blend
    ~/blender/blender -b --factory-startup -P pkg/blend_ops/tools/check_strips.py -- FILE.blend NEW.blend
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = os.path.join(HERE, "..", "..", "sequencer", "fixtures")
A, B = sys.argv[sys.argv.index("--") + 1:][:2]


def make(path):
    s = bpy.context.scene
    other = bpy.data.scenes.new("Other")
    e = s.sequence_editor_create()
    st = e.strips
    F = lambda n: os.path.abspath(os.path.join(FILES, n))
    im = st.new_image("day", F("day.png"), 1, 1)
    im.right_handle = 30
    im.transform.offset_x, im.transform.rotation, im.crop.max_x = 12.5, 0.3, 4
    im.blend_alpha, im.color_multiply, im.use_flip_x, im.alpha_mode = 0.4, 1.5, True, "PREMUL"
    run = st.new_image("run", F("run1.png"), 2, 5)
    for i in range(2, 9):
        run.elements.append("run%d.png" % i)
    run.color_tag, run.strobe, run.use_proxy = "COLOR_03", 2.0, True
    run.proxy.build_50 = run.proxy.build_25 = True
    mo = st.new_movie("film", os.path.abspath(os.path.join(HERE, "../../video/fixtures/h264.mp4")), 3, 1)
    mo.left_handle_offset, mo.use_deinterlace, mo.lock = 2, True, True
    so = st.new_sound("tone", F("tone.wav"), 4, 10)
    so.volume, so.pan, so.sound_offset, so.show_waveform = 0.7, -0.3, 0.125, True
    so.sound.use_mono = True
    st.new_sound("chord", F("chord.wav"), 5, 10).sound.pack()
    x = st.new_effect("mix", "CROSS", 6, 1, input1=im, input2=run)
    x.use_default_fade, x.effect_fader = False, 0.3
    w = st.new_effect("wipe", "WIPE", 7, 1, input1=im, input2=run)
    w.transition_type, w.direction, w.angle, w.blur_width = "CLOCK", "IN", 0.6, 0.2
    g = st.new_effect("glow", "GLOW", 8, 1, input1=im)
    g.threshold, g.quality, g.use_only_boost = 0.3, 4, True
    c = st.new_effect("mixed", "COLORMIX", 9, 1, input1=im, input2=run)
    c.blend_effect, c.factor = "OVERLAY", 0.6
    sp = st.new_effect("speed", "SPEED", 10, 1, input1=run)
    sp.speed_control, sp.speed_factor, sp.use_frame_interpolate = "MULTIPLY", 1.7, True
    b = st.new_effect("blur", "GAUSSIAN_BLUR", 11, 1, input1=im)
    b.size_x, b.size_y = 3, 7
    t = st.new_effect("title", "TEXT", 12, 1, length=40)
    t.text, t.font_size, t.color, t.location, t.use_shadow, t.anchor_y = "Two\nlines", 33, (1, 0.5, 0.2, 0.9), (0.4, 0.6), True, "BOTTOM"
    k = st.new_effect("ink", "COLOR", 13, 1, length=40)
    k.color = (0.1, 0.2, 0.3)
    st.new_effect("cam", "MULTICAM", 14, 1, length=40).multicam_source = 3
    st.new_effect("fix", "ADJUSTMENT", 15, 1, length=40)
    m = st.new_meta("box", 16, 1)
    inner = m.strips.new_image("in", F("card.png"), 2, 3)
    deep = m.strips.new_meta("deep", 3, 3)
    deep.strips.new_effect("low", "COLOR", 1, 3, length=5)
    m.channels["Channel 2"].mute = True
    m.right_handle = 20
    st.new_scene("shot", other, 17, 1).scene_input = "SEQUENCER"
    tree = bpy.data.node_groups.new("Look", "CompositorNodeTree")
    for name, side, kind in (("Image", "INPUT", "Color"), ("Mask", "INPUT", "Color"), ("Stops", "INPUT", "Float"), ("On", "INPUT", "Bool"), ("Image", "OUTPUT", "Color")):
        tree.interface.new_socket(name, in_out=side, socket_type="NodeSocket" + kind)
    exposure = tree.nodes.new("CompositorNodeExposure")
    tree.links.new(tree.nodes.new("NodeGroupInput").outputs[0], exposure.inputs[0])
    tree.links.new(exposure.outputs[0], tree.nodes.new("NodeGroupOutput").inputs[0])
    look = st.new_effect("look", "COMPOSITOR", 18, 1, input1=im)
    look.node_group = tree
    look.properties.inputs.Socket_1.value = (0.1, 0.4, 0.2, 0.5)
    graded = run.modifiers.new("graded", "COMPOSITOR")
    graded.node_group = tree
    graded.properties.inputs.Socket_2.value = -1.5
    graded.properties.inputs.Socket_3.value = True
    shape = bpy.data.masks.new("Shape")
    shape.layers.new(name="Layer").splines.new().points.add(3)
    shape.frame_end = 30
    st.new_mask("hidden", shape, 19, 1).use_float = True
    st.new_clip("shotclip", bpy.data.movieclips.load(F("run1.png")), 20, 1).undistort = True
    held = run.modifiers.new("held", "BRIGHT_CONTRAST")
    held.input_mask_type, held.input_mask_id, held.mask_time = "ID", shape, "ABSOLUTE"
    bc = im.modifiers.new("light", "BRIGHT_CONTRAST")
    bc.bright, bc.enable = 0.4, False
    cb = im.modifiers.new("balance", "COLOR_BALANCE")
    cb.color_balance.lift, cb.color_balance.invert_gain, cb.color_multiply = (0.9, 1.1, 1.2), True, 1.3
    cu = im.modifiers.new("curve", "CURVES")
    cu.curve_mapping.curves[1].points.new(0.4, 0.7)
    cu.curve_mapping.curves[1].points[1].handle_type = "VECTOR"
    cu.curve_mapping.update()
    im.modifiers.new("hue", "HUE_CORRECT")
    im.modifiers.new("white", "WHITE_BALANCE").white_value = (0.8, 0.9, 1)
    tm = im.modifiers.new("tone", "TONEMAP")
    tm.tonemap_type, tm.gamma = "RH_SIMPLE", 0.6
    im.modifiers.new("masked", "BRIGHT_CONTRAST").input_mask_strip = run
    window = bpy.context.window_manager.windows[0]
    area = window.screen.areas[0]
    area.type = "SEQUENCE_EDITOR"
    window.workspace.sequencer_scene = s
    with bpy.context.temp_override(window=window, area=area, region=next(r for r in area.regions if r.type == "WINDOW")):
        e.active_strip = so
        for kind in ("ECHO", "PITCH", "SOUND_EQUALIZER"):
            bpy.ops.sequencer.strip_modifier_add(type=kind)
        for y in e.strips_all:
            y.select = y in (run, so)
        bpy.ops.sequencer.connect()
        for y in e.strips_all:
            y.select = y == run
        e.active_strip = run
        s.frame_set(8)
        bpy.ops.sequencer.retiming_key_add()
        bpy.ops.sequencer.retiming_segment_speed_set(speed=60)
    so.modifiers[0].delay, so.modifiers[1].semitones, so.modifiers[1].quality = 0.3, 5, "FAST"
    so.modifiers[2].clear_soundeqs()
    so.modifiers[2].new_graphic(100, 900).curve_mapping.curves[0].points[0].location = (100, 12)
    e.channels["Channel 5"].name = "Music"
    e.channels["Music"].lock = True
    e.show_missing_media, e.show_overlay_frame, e.overlay_frame = True, True, 7
    e.active_strip = t
    im.keyframe_insert("blend_alpha", frame=3)
    bpy.ops.wm.save_as_mainfile(filepath=path)


SKIP = {"rna_type", "is_frame_mapped", "system_properties", "path_menu"}


def told(x, depth=0):
    if depth > 7:
        return "..."
    if isinstance(x, bpy.types.ID):
        return "%s/%s" % (type(x).__name__, x.name)
    if isinstance(x, bpy.types.bpy_prop_collection):
        return [told(y, depth + 1) for y in x]
    if isinstance(x, bpy.types.bpy_struct):
        out = {}
        for p in x.bl_rna.properties:
            if p.identifier in SKIP:
                continue
            v = getattr(x, p.identifier)
            out[p.identifier] = v.name if isinstance(v, bpy.types.Strip) else told(v, depth + 1)
        return out
    if hasattr(x, "__len__") and not isinstance(x, (str, set)):
        return [told(y, depth + 1) for y in x]
    return round(x, 5) if isinstance(x, float) else x


def facts(path):
    bpy.ops.wm.open_mainfile(filepath=path)
    s = bpy.data.scenes["Scene"]
    out = {"editor": told(s.sequence_editor, 1)}
    for x in bpy.data.sounds:
        out["sound " + x.name] = {k: told(getattr(x, k), 6) for k in ("filepath", "use_mono", "use_memory_cache", "samplerate", "channels")}
        out["sound " + x.name]["packed"] = x.packed_file.size if x.packed_file else 0
    out["curves"] = sorted(f.data_path for f in s.animation_data.action.layers[0].strips[0].channelbags[0].fcurves) if s.animation_data else []
    return out


def differ(a, b, at, say):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a:
            differ(a[k], b.get(k, "nothing"), at + "." + k, say)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            differ(x, y, "%s[%s]" % (at, x["name"] if isinstance(x, dict) and "name" in x else i), say)
    elif a != b:
        say.append("%s: %s, now %s" % (at, str(a)[:120], str(b)[:120]))


if A == "MAKE":
    make(B)
else:
    say = []
    differ(facts(A), facts(B), "", say)
    for x in say[:60]:
        print("DIFFERS", x)
    print("STRIPS", len(say), "differences")
