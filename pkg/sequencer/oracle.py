# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender's sequencer makes of a timeline, for the checks in parity.json.

A case lists strips and what is done to them; checks.blood builds the same from it:
    size, fps, percent, scene (more settings of the scene), now (the current frame),
    strips  [{type, name, channel, start, length, file or files, inputs, parent, props, modifiers, keys, retime}],
    of, props  settings of one strip, or of a "strip/modifier", which the check is about,
    select, active, ops [[operator, properties, editor settings]],
    frames  the frames to render,
    read    "strips" for where the strips lie and what is set on them.
"""
import os

import bpy
import mathutils

import items

FILES = {"IMAGE", "MOVIE", "SOUND"}
SKIP = {"rna_type", "transform", "crop", "proxy", "modifiers", "strips", "channels", "elements", "sound", "scene", "input_1", "input_2", "retiming_keys",
        "stereo_3d_format", "colorspace_settings", "connections", "type", "name", "directory", "filepath", "textbox_state", "font", "duration", "frame_duration",
        "frame_start", "frame_final_start", "frame_final_end", "frame_final_duration", "frame_offset_start", "frame_offset_end", "animation_offset_start",
        "animation_offset_end", "input_count", "fps", "scene_camera", "properties", "node_group", "content_end", "mask", "clip", "scene_input", "use_annotations"}


def put(owner, props):
    for k, v in props.items():
        now = getattr(owner, k)
        if isinstance(v, dict):
            put(now, v)
        elif isinstance(v, list) and v and isinstance(v[0], dict):
            for i, x in enumerate(v):
                put(now[i], x)
        else:
            setattr(owner, k, v)


def curves(mapping, spec):
    for i, points in enumerate(spec):
        c = mapping.curves[i]
        for n, (x, y) in enumerate(points):
            if n < 2 and len(c.points) == 2 and n == 0:
                c.points[0].location = (x, y)
            elif n == len(points) - 1:
                c.points[len(c.points) - 1].location = (x, y)
            else:
                c.points.new(x, y)
    mapping.update()


def make(case):
    scene = bpy.context.scene
    if scene.sequence_editor:
        scene.sequence_editor_clear()
    scene.animation_data_clear()
    r = scene.render
    r.resolution_x, r.resolution_y = case.get("size", [64, 48])
    r.resolution_percentage, r.fps, r.fps_base = case.get("percent", 100), case.get("fps", 24), case.get("fps_base", 1.0)
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    scene.frame_start, scene.frame_end = 1, 250
    r.use_sequencer, r.use_compositing, r.film_transparent = True, False, True
    put(scene, case.get("scene", {}))
    editor = scene.sequence_editor_create()
    editor.show_missing_media = False
    # Its cache puts a picture under the next frame's number, when a speed strip asks for a part of a frame.
    editor.use_cache_raw = False
    made = {}
    for s in case["strips"]:
        kind, name, at = s["type"], s["name"], (s.get("channel", 1), s.get("start", 1))
        owner = made[s["parent"]].strips if s.get("parent") else editor.strips
        inputs = [made[n] for n in s.get("inputs", [])]
        if kind == "IMAGE":
            files = s.get("files") or [s["file"]]
            x = owner.new_image(name, os.path.abspath(files[0]), *at, fit_method=s.get("fit", "ORIGINAL"))
            for f in files[1:]:
                x.elements.append(os.path.basename(f))
        elif kind == "MOVIE":
            x = owner.new_movie(name, os.path.abspath(s["file"]), *at, fit_method=s.get("fit", "ORIGINAL"))
        elif kind == "SOUND":
            x = owner.new_sound(name, os.path.abspath(s["file"]), *at)
        elif kind == "META":
            x = owner.new_meta(name, *at)
        elif kind == "SCENE":
            other = bpy.data.scenes.new(s["scene"]["name"])
            x = owner.new_scene(name, other, *at)
        else:
            x = owner.new_effect(name, kind, at[0], at[1], length=s.get("length", 25), **dict(zip(("input1", "input2"), inputs)))
        made[name] = x
        if s.get("files"):
            pass
        elif kind == "IMAGE":
            x.right_handle = at[1] + s.get("length", 25)
        put(x, dict(s.get("props", {}), **(case.get("props", {}) if case.get("of") == name else {})))
        for m in s.get("modifiers", []):
            y = x.modifiers.new(m["name"], m["type"])
            if m.get("mask"):
                y.input_mask_strip = made[m["mask"]]
            if m.get("curves"):
                curves(y.curve_mapping, m["curves"])
            put(y, dict(m.get("props", {}), **(case.get("props", {}) if case.get("of") == name + "/" + m["name"] else {})))
        for path, keys in s.get("keys", {}).items():
            for frame, value in keys:
                setattr(x, path, value)
                x.keyframe_insert(path, frame=frame)
            for c in scene.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                if c.data_path.endswith("." + path):
                    for k in c.keyframe_points:
                        k.interpolation = "LINEAR"
    for x in editor.strips_all:
        x.select = x.select_left_handle = x.select_right_handle = False
    for name in case.get("select", []):
        name, _, handle = name.partition(":")
        made[name].select = True
        if handle:
            setattr(made[name], "select_%s_handle" % handle, True)
    editor.active_strip = made[case["active"]] if case.get("active") else None
    scene.frame_set(case.get("now", 1))
    return scene, editor, made


def editing(kind="SEQUENCER"):
    window = bpy.context.window or bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    area.type = "SEQUENCE_EDITOR"
    area.spaces.active.view_type = kind
    window.workspace.sequencer_scene = bpy.context.scene
    region = next(r for r in area.regions if r.type == ("WINDOW" if kind == "SEQUENCER" else "PREVIEW"))
    return bpy.context.temp_override(window=window, area=area, region=region)


def told(v):
    if isinstance(v, (mathutils.Vector, mathutils.Color)) or hasattr(v, "__len__") and not isinstance(v, str):
        return [float(n) for n in v]
    return v


def settings(owner, skip):
    words, numbers = [], []
    for p in sorted(owner.bl_rna.properties, key=lambda p: p.identifier):
        if p.identifier in skip or p.is_hidden and p.identifier not in ("content_start",):
            continue
        v = told(getattr(owner, p.identifier))
        if isinstance(v, float):
            numbers.append((p.identifier, [v]))
        elif isinstance(v, list):
            numbers.append((p.identifier, v))
        else:
            words.append("%s=%s" % (p.identifier, v if isinstance(v, str) else int(v)))
    return words, numbers


def told_strips(editor, w):
    """Every strip: what it is in words, and its numbers."""
    lines, numbers = [], []

    def tell(s, parent):
        lines.append("%s %s in '%s' of '%s' '%s'" % (s.type, s.name, parent, s.input_1.name if getattr(s, "input_1", None) else "", s.input_2.name if getattr(s, "input_2", None) else ""))
        words, found = settings(s, SKIP)
        lines.extend("  " + x for x in words)
        for part in ("transform", "crop"):
            if hasattr(s, part):
                a, b = settings(getattr(s, part), {"rna_type"})
                lines.extend("  %s.%s" % (part, x) for x in a)
                found += [("%s.%s" % (part, k), v) for k, v in b]
        for m in s.modifiers:
            lines.append("  modifier %s %s" % (m.type, m.name))
        for k in getattr(s, "retiming_keys", []):
            found.append(("key", [k.timeline_frame]))
        lines.append("  tied to %s" % sorted(x.name for x in s.connections if x != s))
        lines.append("  numbers " + " ".join(k for k, _ in found))
        for _, v in found:
            numbers.extend(v)
        for x in sorted(getattr(s, "strips", []), key=lambda x: x.name):
            tell(x, s.name)

    for s in sorted(editor.strips, key=lambda x: x.name):
        tell(s, "")
    lines.append("active %s" % (editor.active_strip.name if editor.active_strip else ""))
    lines.append("open %s" % [m.name for m in editor.meta_stack])
    return {"strips": items.text(lines), "numbers": items.values(numbers or [0], w)}


def timeline(case, w):
    scene, editor, made = make(case)
    out = {}
    for op in case.get("ops", []):
        with editing((op + [{}, {}])[2].get("view", "SEQUENCER")):
            name = op[0].split(".")
            done = getattr(getattr(bpy.ops, name[0]), name[1])(**(op + [{}])[1])
            if "FINISHED" not in done:
                raise RuntimeError("%s: %s" % (op[0], done))
    editor = scene.sequence_editor
    if "strips" in case.get("read", []):
        out.update(told_strips(editor, w))
    if "scene" in case.get("read", []):
        out["scene"] = items.text(["frame %d" % scene.frame_current, "range %d %d" % (scene.frame_start, scene.frame_end), "size %d %d" % (scene.render.resolution_x, scene.render.resolution_y)])
    how = scene.render.image_settings
    how.media_type = "IMAGE"
    how.file_format, how.color_mode, how.color_depth, how.exr_codec = "OPEN_EXR", "RGBA", "32", "ZIP"
    for f in case.get("frames", []):
        scene.frame_set(int(f))
        scene.render.filepath = os.path.join(w.folder, "%s.exr" % w.case)
        bpy.ops.render.render(write_still=True)
        out["frame %s" % f] = items.image_file(scene.render.filepath, w)
    for s in list(bpy.data.scenes):
        if s != scene:
            bpy.data.scenes.remove(s)
    return out
