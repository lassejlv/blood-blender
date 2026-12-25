# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender's sequencer makes of a timeline, for the checks in parity.json.

A case lists strips and what is done to them; checks.blood builds the same from it:
    size, fps, percent, scene (more settings of the scene), now (the current frame),
    strips  [{type, name, channel, start, length, file or files, inputs, parent, props, modifiers, keys, retime}],
    of, props  settings of one strip, or of a "strip/modifier", which the check is about,
    groups  node groups: their inputs, outputs, nodes and links. A strip or a modifier names its "group" and what is "set",
    clip, mask  the movie clip that clip strips show and the mask of mask strips, as pkg/compositor/oracle.py makes them,
    markers  frames of timeline markers,
    select, active, ops [[operator, properties, editor settings]],
    frames  the frames to render,
    read    "strips" for where the strips lie and what is set on them, "media" for their files and curves,
            "scene" for the scene around them,
    scenes  [name, first frame, last frame] of scenes beside this one,
    mix     mixes the sound of the scene down: its rate, channels and accuracy,
    movie   renders the strips into a movie, whose sound is compared,
    heard   sound files that an operator writes to "@/", which are listened to,
    saved   the document has a file, and its sounds lie beside it,
    written what an operator writes to "@/out" is read back,
    with    files that come along; "@/" in the properties of an operator is their folder.

No case sets the speed of several selected retiming keys: Blender walks them in the order of their addresses and
reallocates them on the way, so 60 equal runs in one Blender 5.3.1 gave 3 results. The port goes from left to right.

No case renders a movie with a volume that changes. While Blender renders it does not know the volume of the next
frame, so it holds each one for a block of the audio codec. The port reads the curve, as Blender's own mixdown does.

No case starts a sound at a place in its file where FFMPEGReader::seek is one sample late: it cuts the fraction off a
place it has divided and multiplied by the rate, and so takes sample 1559 of a file with 12000 a second for 1558.

A compositor strip without inputs that takes how far it is gets its first frame set in its props. Blender divides by
"enddisp - startdisp", two fields kept for old versions, and the first one is 0 until something moves the strip: a new
strip from 2 to 10 goes up by a tenth each frame. The port divides by the length.
"""
import importlib.util
import os
import shutil

import aud
import bpy
import numpy as np

import items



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


def compositor():
    """The oracle of pkg/compositor, which makes movie clips and masks."""
    place = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "compositor", "oracle.py")
    spec = importlib.util.spec_from_file_location("compositor_oracle", place)
    it = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(it)
    return it


def groups(case):
    """The node groups of a case; "in" and "out" are the ends of one."""
    trees = {}
    for name, spec in case.get("groups", {}).items():
        t = trees[name] = bpy.data.node_groups.new(name, "CompositorNodeTree")
        for side in ("inputs", "outputs"):
            for row in spec.get(side, []):
                x = t.interface.new_socket(row[0], in_out=side[:-1].upper(), socket_type="NodeSocketColor" if row[1] == "COLOR" else "NodeSocketFloat")
                if len(row) > 2:
                    x.default_value = row[2]
        nodes = {"in": t.nodes.new("NodeGroupInput"), "out": t.nodes.new("NodeGroupOutput")}
        for key, kind, props in spec.get("nodes", []):
            n = nodes[key] = t.nodes.new(kind)
            for k, v in props.items():
                next(s for s in (n.outputs if kind == "CompositorNodeRGB" else n.inputs) if s.identifier == k).default_value = v
        for a, b, c, d in spec.get("links", []):
            t.links.new(next(s for s in nodes[a].outputs if s.identifier == b), next(s for s in nodes[c].inputs if s.identifier == d))
    return trees


def grouped(owner, trees, spec):
    owner.node_group = trees[spec["group"]]
    for k, v in spec.get("set", {}).items():
        getattr(owner.properties.inputs, k).value = v


def make(case):
    scene = bpy.context.scene
    if scene.sequence_editor:
        scene.sequence_editor_clear()
    scene.animation_data_clear()
    r = scene.render
    scene.tool_settings.sequencer_tool_settings.fit_method = "FIT"
    for x in list(bpy.data.sounds):
        bpy.data.sounds.remove(x)
    r.resolution_x, r.resolution_y = case.get("size", [64, 48])
    r.resolution_percentage, r.fps, r.fps_base = case.get("percent", 100), case.get("fps", 24), case.get("fps_base", 1.0)
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    scene.frame_start, scene.frame_end = 1, 250
    scene.audio_volume, scene.use_audio = 1, True
    r.use_sequencer, r.use_compositing, r.film_transparent = True, False, True
    scene.timeline_markers.clear()
    for frame in case.get("markers", []):
        scene.timeline_markers.new("M", frame=frame)
    put(scene, case.get("scene", {}))
    for name, first, last in case.get("scenes", []):
        other = bpy.data.scenes.new(name)
        other.frame_start, other.frame_end = first, last
    editor = scene.sequence_editor_create()
    editor.show_missing_media = False
    # Its cache puts a picture under the next frame's number, when a speed strip asks for a part of a frame.
    editor.use_cache_raw = False
    trees = groups(case)
    shown = {}
    if "clip" in case:
        shown["MOVIECLIP"] = compositor().tracked_clip(case["clip"])
        shown["MOVIECLIP"].frame_offset = case["clip"].get("frame_offset", 0)
        shown["MOVIECLIP"].name = "clip"
    if "mask" in case:
        shown["MASK"] = compositor().made_mask({k: v for k, v in case["mask"].items() if k not in ("first", "last")})
        shown["MASK"].frame_start, shown["MASK"].frame_end = case["mask"].get("first", 1), case["mask"].get("last", 100)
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
            x.sound.use_mono = s.get("mono", False)
        elif kind == "META":
            x = owner.new_meta(name, *at)
        elif kind in ("MOVIECLIP", "MASK"):
            x = (owner.new_clip if kind == "MOVIECLIP" else owner.new_mask)(name, shown[kind], *at)
        elif kind == "SCENE":
            x = owner.new_scene(name, bpy.data.scenes[s["scene"]], *at)
        else:
            x = owner.new_effect(name, kind, at[0], at[1], length=s.get("length", 25), **dict(zip(("input1", "input2"), inputs)))
        made[name] = x
        if s.get("group"):
            grouped(x, trees, s)
        if s.get("files"):
            pass
        elif kind == "IMAGE":
            x.right_handle = at[1] + s.get("length", 25)
        put(x, dict(s.get("props", {}), **(case.get("props", {}) if case.get("of") == name else {})))
        for m in s.get("modifiers", []):
            if kind == "SOUND":
                # Python cannot add these.
                editor.active_strip = x
                with editing():
                    bpy.ops.sequencer.strip_modifier_add(type=m["type"])
                y = x.modifiers[-1]
                y.name = m["name"]
            else:
                y = x.modifiers.new(m["name"], m["type"])
            if m.get("group"):
                grouped(y, trees, m)
            if m.get("shape"):
                y.input_mask_type, y.input_mask_id = "ID", shown["MASK"]
            if m.get("mask"):
                y.input_mask_strip = made[m["mask"]]
            if m.get("graphs"):
                y.clear_soundeqs()
                for g in m["graphs"]:
                    curves(y.new_graphic(*g["range"]).curve_mapping, [g["points"]])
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


def told_strips(editor, scene, w):
    """Every strip: what it is in words, and its numbers."""
    lines, numbers = [], []
    yes = lambda x: "true" if x else "false"

    def tell(strips, parent):
        for s in sorted(strips, key=lambda x: x.name):
            one, two = getattr(s, "input_1", None), getattr(s, "input_2", None)
            lines.append("%s %s in '%s' of '%s' '%s'" % (s.type, s.name, parent, one.name if one else "", two.name if two else ""))
            lines.append("  blend %s tag %s row %d left %d right %d" % (s.blend_type, s.color_tag, s.channel, s.left_handle, s.right_handle))
            lines.append("  select %s %s %s mute %s lock %s frames %d" % (yes(s.select), yes(s.select_left_handle), yes(s.select_right_handle), yes(s.mute), yes(s.lock), s.content_duration))
            lines.append("  files %d trim %d %d" % (len(getattr(s, "elements", [])), getattr(s, "content_trim_start", 0), getattr(s, "content_trim_end", 0)))
            for m in s.modifiers:
                lines.append("  modifier %s %s by '%s' on %s %s active %s" % (m.type, m.name, m.input_mask_strip.name if m.input_mask_strip else "", yes(m.enable), yes(m.show_preview), yes(m.is_active)))
            lines.append("  tied to " + ", ".join(sorted(x.name for x in s.connections if x != s)))
            t = getattr(s, "transform", None)
            numbers.extend([s.content_start] + ([0, 0] if one or two else [s.left_handle_offset, s.right_handle_offset]) + [s.blend_alpha])
            numbers.extend([t.offset_x, t.offset_y, t.scale_x, t.scale_y, t.rotation] if t else [0, 0, 1, 1, 0])
            numbers.extend(k.timeline_frame for k in getattr(s, "retiming_keys", []))
            tell(getattr(s, "strips", []), s.name)

    tell(editor.strips, "")
    lines.append("active " + (editor.active_strip.name if editor.active_strip else ""))
    lines.append("open " + ", ".join(m.name for m in editor.meta_stack))
    return {"strips": items.text(lines), "numbers": items.values(numbers or [0], w)}


def told_media(editor, scene, w):
    """The files, sounds and curves of the strips, and what an operator sets on the scene for them."""
    yes = lambda x: "true" if x else "false"
    lines, numbers = [], []
    for s in editor.strips_all:
        folder, names = getattr(s, "directory", ""), [e.filename for e in getattr(s, "elements", [])]
        if s.type == "MOVIE":
            path = s.filepath
            folder, names = path[:path.rfind("/") + 1], [path[path.rfind("/") + 1:]]
        lines.append("%s: %s %s" % (s.name, folder, ", ".join(names)))
        if s.type == "MOVIE":
            lines.append("  stream %d fields %s" % (s.stream_index, yes(s.use_deinterlace)))
            numbers.append(s.elements[0].orig_fps)
        if s.type == "IMAGE":
            lines.append("  alpha %s" % s.alpha_mode)
        if s.type in ("IMAGE", "MOVIE") and s.elements:
            lines.append("  size %d %d" % (s.elements[0].orig_width, s.elements[0].orig_height))
        if s.type == "SOUND":
            x = s.sound
            lines.append("  sound %s %s one %s kept %s rate %d channels %s waveform %s pitch %s" % (x.name, x.filepath, yes(x.use_mono), yes(x.use_memory_cache), x.samplerate, x.channels, yes(s.show_waveform), yes(s.pitch_correction)))
        if s.type in ("SOUND", "SCENE", "META"):
            numbers.append(s.volume)
        if s.type == "SCENE":
            lines.append("  scene %s" % s.scene.name)
        if s.type == "MULTICAM":
            lines.append("  camera %d" % s.multicam_source)
        if s.type == "TEXT":
            lines.append("  text %s" % s.text)
        if s.type == "COLOR":
            lines.append("  size %d %d" % (s.width, s.height))
            numbers.extend(s.color)
    lines.sort()
    data = scene.animation_data
    for c in data.action.layers[0].strips[0].channelbags[0].fcurves if data and data.action and data.action.layers else []:
        lines.append("curve %s %d" % (c.data_path, len(c.keyframe_points)))
        for k in c.keyframe_points:
            numbers.extend([*k.co, *k.handle_left, *k.handle_right])
    lines.append("rate %d fit %s" % (scene.render.fps, scene.tool_settings.sequencer_tool_settings.fit_method))
    numbers.append(scene.render.fps_base)
    return {"media": items.text(lines), "media numbers": items.values(numbers, w)}


def placed(v, folder):
    if isinstance(v, str):
        return folder + v[2:] if v.startswith("@/") else v
    if isinstance(v, list):
        return [placed(x, folder) for x in v]
    return {k: placed(x, folder) for k, x in v.items()} if isinstance(v, dict) else v


def told_scene(s):
    yes = lambda x: "true" if x else "false"
    return items.text(["frame %d" % s.frame_current, "range %d %d" % (s.frame_start, s.frame_end),
                       "preview %s %d %d" % (yes(s.use_preview_range), s.frame_preview_start, s.frame_preview_end),
                       "size %d %d" % (s.render.resolution_x, s.render.resolution_y), "markers " + " ".join(str(m.frame) for m in s.timeline_markers)])


def told_sound(w, rate=48000, channels="STEREO", accuracy=1024):
    path = os.path.join(w.folder, "mix.wav")
    bpy.ops.sound.mixdown(filepath=path, check_existing=False, container="WAV", codec="PCM", format="F32", mixrate=rate,
                          channels=channels, accuracy=accuracy)
    with open(path, "rb") as f:
        data = f.read()
    at = data.index(b"data") + 8
    # FFMPEGWriter writes the last piece of a PCM file a second time when it closes it.
    s = bpy.context.scene
    n = int((s.frame_end - s.frame_start + 1) * rate / (s.render.fps / s.render.fps_base)) * {"MONO": 1, "STEREO": 2}.get(channels, 6)
    return items.values(np.frombuffer(data[at:at + n * 4], "<f4"), w)


def told_sounds():
    def yes(b):
        return "true" if b else "false"

    lines = []
    for x in bpy.data.sounds:
        path = x.filepath if x.filepath.startswith("//") else os.path.basename(x.filepath)
        lines.append("%s %s mono %s kept %s packed %d rate %d channels %s" % (x.name, path, yes(x.use_mono), yes(x.use_memory_cache), x.packed_file.size if x.packed_file else 0, x.samplerate, x.channels))
    return items.text(lines)


def told_file(path, case, w):
    """The sound in a file that was mixed down."""
    x = aud.Sound(path)
    data = x.data()
    s = bpy.context.scene
    rate, n = x.specs
    if case["props"].get("codec") == "PCM":
        # FFMPEGWriter writes the last piece of a PCM file a second time when it closes it.
        data = data[:int((s.frame_end - s.frame_start + 1) * rate / (s.render.fps / s.render.fps_base))]
    return {"specs": items.text(["rate %d channels %d" % (rate, n)]), "heard": items.values(data.ravel(), w)}


def told_movie(scene, w, rate=48000, volume=1.0, mono=False):
    """The sound of a movie that shows the strips."""
    r = scene.render
    r.image_settings.media_type = "VIDEO"
    r.ffmpeg.format, r.ffmpeg.codec, r.ffmpeg.audio_codec = "MKV", "FFV1", "FLAC"
    r.ffmpeg.audio_mixrate, r.ffmpeg.audio_volume, r.ffmpeg.audio_channels = rate, volume, "MONO" if mono else "STEREO"
    r.filepath = os.path.join(w.folder, "%s_" % w.case)
    bpy.ops.render.render(animation=True)
    x = aud.Sound(r.frame_path(frame=scene.frame_start))
    n = int((scene.frame_end - scene.frame_start + 1) * rate / (r.fps / r.fps_base))
    return items.values(x.data()[:n].ravel(), w)


def views(case, w):
    """A case in a Blender whose windows are as they come."""
    bpy.ops.wm.read_factory_settings()
    out = timeline(case, w)
    bpy.ops.wm.read_factory_settings()
    return out


def timeline(case, w):
    # The clipboard is a file there, and other Blenders run at the same time.
    bpy.context.preferences.filepaths.temporary_directory = w.folder
    if case.get("saved"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(w.folder, "saved.blend"))
        for s in case["strips"]:
            s["file"] = shutil.copy(s["file"], w.folder)
    scene, editor, made = make(case)
    out = {}
    steps = [list(x) for x in case.get("ops", [])]
    if case["feature"].startswith("op."):
        steps.append([case["feature"][3:], case.get("props", {}), case.get("editor", {})])
    for op in steps:
        with editing((op + [{}, {}])[2].get("view", "SEQUENCER")):
            name = op[0].split(".")
            folder = w.folder + "/" if case.get("written") or case.get("heard") else os.path.dirname(os.path.abspath(case["with"][0])) + "/" if case.get("with") else ""
            if name[1].endswith("add_node_group"):
                op[1] = {"session_uid": bpy.data.node_groups[op[1]["name"]].session_uid}
            done = getattr(getattr(bpy.ops, name[0]), name[1])(**placed((op + [{}])[1], folder))
            if "FINISHED" not in done:
                raise RuntimeError("%s: %s" % (op[0], done))
    editor = scene.sequence_editor
    if "strips" in case.get("read", []):
        out.update(told_strips(editor, scene, w))
    if case.get("written"):
        with open(os.path.join(w.folder, case["written"])) as f:
            out["file"] = items.text(f.read().split("\n"))
    if case.get("movie"):
        out["movie"] = told_movie(scene, w, **case["movie"])
    if case.get("heard"):
        for name in case["heard"]:
            for k, v in told_file(os.path.join(w.folder, name), case, w).items():
                out["%s %s" % (k, name)] = v
    if "proxies" in case.get("read", []):
        lines = []
        for x in sorted(editor.strips_all, key=lambda x: x.name):
            q = getattr(x, "proxy", None)
            lines.append("%s %s %s" % (x.name, bool(getattr(x, "use_proxy", False)), " ".join(str(v) for v in (q.build_25, q.build_50, q.build_75, q.build_100, q.use_overwrite, q.quality)) if q else "none"))
        out["proxies"] = items.text(lines)
    if "cursor" in case.get("read", []):
        with editing("PREVIEW"):
            out["cursor"] = items.values(bpy.context.space_data.cursor_location, w)
    if "equalizer" in case.get("read", []):
        out["equalizer"] = items.values([n for g in editor.active_strip.modifiers[0].graphics for p in g.curve_mapping.curves[0].points for n in p.location], w)
    if "sounds" in case.get("read", []):
        out["sounds"] = told_sounds()
    if "media" in case.get("read", []):
        out.update(told_media(editor, scene, w))
    if case.get("mix"):
        out["sound"] = told_sound(w, **case["mix"])
    if "view" in case.get("read", []):
        with editing():
            r, v = bpy.context.region, bpy.context.region.view2d
            out["view"] = items.values([*v.region_to_view(0, 0), *v.region_to_view(r.width - 1, r.height - 1)], w)
    if "scene" in case.get("read", []):
        out["scene"] = told_scene(scene)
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
