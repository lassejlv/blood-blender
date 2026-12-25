# SPDX-License-Identifier: GPL-3.0-or-later
"""Drivers for checks of the clip editor.

`masks`: an operator that changes a mask. "mask" and "clip" are as `made_mask` and `tracked_clip` of
pkg/compositor/oracle.py read them. Beside that a layer has "active", its active spline and point, a point has
"feather", its feather points as u, weight and whether each is selected, and a shape key says in a fourth number
whether it is selected. "layer" is the active layer, "frame" the current frame, "auto_key" whether keys are inserted
by themselves, "view" the part of the picture that the editor shows (left, right, bottom, top), and "steps" are
operators that run before.
"""
import contextlib
import copy
import ctypes
import importlib.util
import os
import shutil
import tempfile
import time

import bpy

import items


def beside(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(os.path.dirname(os.path.abspath(__file__)), *path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


shared = beside("compositor_oracle", "..", "compositor", "oracle.py")
own = beside("tracking_own", "./own.py")

HANDLES = ("FREE", "AUTO", "VECTOR", "ALIGNED", "ALIGNED_DOUBLESIDE")
LATER = ("select_left_handle", "select_control_point", "select_right_handle")


def editor(clip, mask, view=None):
    """The clip editor, on a mask."""
    window = bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    area.type = "CLIP_EDITOR"
    space = area.spaces.active
    space.clip = clip
    space.mode = "MASK" if mask is not None else "TRACKING"
    if mask:
        space.mask = mask
    region = next(r for r in area.regions if r.type == "WINDOW")
    if view:
        # Blender works the view out when it draws. DNA_view2d_types.h: View2D starts with the boxes
        # tot, cur, vert, hor and mask, 16 bytes each: xmin, xmax, ymin, ymax.
        at = region.view2d.as_pointer()
        (ctypes.c_float * 4).from_address(at + 16)[:] = view
        (ctypes.c_int * 4).from_address(at + 64)[:] = (0, region.width - 1, 0, region.height - 1)
    return bpy.context.temp_override(window=window, area=area, region=region, space_data=space)


def shapes(layer):
    """The shape keys of a layer, which Python does not show. DNA_mask_types.h: `splines_shapes` of MaskLayer is 96
    bytes in; a MaskLayerShape has next, prev, data, tot_vert, frame and flag."""
    at = (ctypes.c_uint64 * 1).from_address(layer.as_pointer() + 96)[0]
    while at:
        data = (ctypes.c_uint64 * 3).from_address(at)[2]
        count, frame = (ctypes.c_int * 2).from_address(at + 24)
        yield frame, (ctypes.c_uint8 * 1).from_address(at + 32), (ctypes.c_float * (8 * count)).from_address(data)
        at = (ctypes.c_uint64 * 1).from_address(at)[0]


def make_mask(spec, clip):
    plain = copy.deepcopy(spec)
    if "keys" in plain:
        plain["keys"] = [k[:3] for k in plain["keys"]]
    for layer in plain["layers"]:
        for k in ("active", "hide", "hide_select"):
            layer.pop(k, None)
        for spline in layer["splines"]:
            for p in spline["points"]:
                for k in (*LATER, "feather"):
                    p.pop(k, None)
    mask = shared.made_mask(plain, clip)
    add_feathers(mask, clip, spec)
    for layer, x in zip(mask.layers, spec["layers"]):
        for spline, y in zip(layer.splines, x["splines"]):
            for p, z in zip(spline.points, y["points"]):
                p.select = False
                for f, g in zip(p.feather_points, z.get("feather", ())):
                    f.select = g[2]
                for k in LATER:
                    setattr(p, k, z.get(k, False))
            # A spline on show is selected when something of it is.
            spline_flag(spline, not x.get("hide") and (any(z.get(k) for z in y["points"] for k in LATER) or any(g[2] for z in y["points"] for g in z.get("feather", ()))))
        for (_, flag, _), key in zip(shapes(layer), spec.get("keys", ())):
            flag[0] = len(key) > 3 and key[3]
        a, b = x.get("active", (-1, -1))
        layer.splines.active = layer.splines[a] if a >= 0 else None
        layer.splines.active_point = layer.splines[a].points[b] if a >= 0 and b >= 0 else None
        layer.hide, layer.hide_select = x.get("hide", False), x.get("hide_select", False)
    return mask


def spline_flag(spline, on):
    # DNA_mask_types.h: `flag` of MaskSpline follows two pointers, and its first bit says that it is selected.
    flag = (ctypes.c_uint8 * 1).from_address(spline.as_pointer() + 16)
    flag[0] = flag[0] & ~1 | on


def add_feathers(mask, clip, spec):
    """Feather points, which only an operator adds: at the places wanted on a feather of no width, and then they get
    their numbers."""
    todo = [(p, spline, i, z["feather"]) for layer, x in zip(mask.layers, spec["layers"]) for spline, y in zip(layer.splines, x["splines"])
            for i, (p, z) in enumerate(zip(spline.points, y["points"])) if "feather" in z]
    if not todo:
        return
    points = [p for layer in mask.layers for s in layer.splines for p in s.points]
    weights = [p.weight for p in points]
    for p in points:
        p.weight = 0
    bpy.context.view_layer.update()
    with editor(clip, mask, (0, 0.1, 0, 0.1)):
        for p, spline, i, wanted in todo:
            q = spline.points[(i + 1) % len(spline.points)]
            for u, _, _ in wanted:
                v = 1 - u
                at = v ** 3 * p.co + 3 * v * v * u * p.handle_right + 3 * v * u * u * q.handle_left + u ** 3 * q.co
                assert bpy.ops.mask.add_feather_vertex(location=at) == {"FINISHED"}, "nothing at %s" % at
            assert len(p.feather_points) == len(wanted), (len(p.feather_points), wanted)
            for f, (u, w, on) in zip(p.feather_points, wanted):
                f.u, f.weight, f.select = u, w, on
    for p, w in zip(points, weights):
        p.weight = w


def dump(mask, w):
    """Everything operators change in a mask."""
    out = {"active layer": items.values([mask.active_layer_index], w)}
    out["layers"] = items.text(["%s hide=%d hide_select=%d" % (l.name, l.hide, l.hide_select) for l in mask.layers])
    for i, l in enumerate(mask.layers):
        splines = list(l.splines)
        active, point = l.splines.active, l.splines.active_point
        # A spline that moved to another layer stays the active one of its old layer: that counts as none.
        a = splines.index(active) if active in splines else -1
        b = next((k for k, p in enumerate(active.points) if point and p.as_pointer() == point.as_pointer()), -1) if a >= 0 else -1
        name = "layer %d " % i
        out[name + "active"] = items.values([a, b], w)
        out[name + "splines"] = items.values([x for s in splines for x in (len(s.points), s.use_cyclic, s.use_fill, s.use_self_intersection_check, spline_selected(s), ("EVEN", "SMOOTH").index(s.offset_mode), ("LINEAR", "EASE").index(s.weight_interpolation))], w, 7)
        points = [p for s in splines for p in s.points]
        out[name + "places"] = items.values([x for p in points for v in (p.handle_left, p.co, p.handle_right) for x in v], w, 6)
        out[name + "weights"] = items.values([p.weight for p in points], w)
        out[name + "flags"] = items.values([x for p in points for x in (HANDLES.index(p.handle_left_type), HANDLES.index(p.handle_right_type), p.select_left_handle, p.select_control_point, p.select_right_handle)], w, 5)
        out[name + "feather"] = items.values([x for k, p in enumerate(points) for f in p.feather_points for x in (k, f.u, f.weight, f.select)], w, 4)
        out[name + "parents"] = items.text(["%s %s %s" % (p.parent.type, p.parent.parent, p.parent.sub_parent) if p.parent.id else "" for p in points])
        held = [p.parent for p in points if p.parent.id]
        out[name + "held"] = items.values([x for q in held for x in held_at(q)], w)
        keys = list(shapes(l))
        out[name + "keys"] = items.values([x for f, flag, data in keys for x in (f, flag[0] & 1, len(data) // 8)], w, 3)
        out[name + "key places"] = items.values([x for _, _, data in keys for k in range(0, len(data), 8) for x in data[k:k + 7]], w, 7)
    return out


def spline_selected(spline):
    return (ctypes.c_uint8 * 1).from_address(spline.as_pointer() + 16)[0] & 1


def held_at(parent):
    """Where the parent was: DNA_mask_types.h, `parent_orig` and `parent_corners_orig` of MaskParent."""
    at = parent.as_pointer()
    if parent.type == "PLANE_TRACK":
        return tuple((ctypes.c_float * 8).from_address(at + 152))
    return tuple((ctypes.c_float * 2).from_address(at + 144))


def masks(case, w):
    scene = bpy.context.scene
    clip = shared.tracked_clip(case["clip"])
    scene.frame_set(1)
    mask = make_mask(case["mask"], clip) if "mask" in case else None
    if mask:
        mask.active_layer_index = case.get("layer", 0)
    scene.tool_settings.use_keyframe_insert_auto = case.get("auto_key", False)
    scene.frame_set(case.get("frame", 1))
    bpy.context.view_layer.update()
    before = dump(mask, w) if mask else None
    props = dict(case.get("props", {}))
    if "path" in props:
        props["path"] = [{"name": "", "loc": p, "time": 0} for p in props["path"]]
    with editor(clip, mask, case.get("view")) as _:
        space = bpy.context.space_data
        if mask is None:
            space.mode = "MASK"
        for name, more in case.get("steps", ()):
            if name == "track":
                tracks = clip.tracking.objects[0]
                if more in tracks.tracks:
                    tracks.tracks.active = tracks.tracks[more]
                else:
                    clip.tracking.plane_tracks.active = tracks.plane_tracks[more]
                continue
            assert "FINISHED" in run(name, more)
        result = run(case["feature"].split(".", 1)[1], props)
        mask = space.mask
    bpy.context.view_layer.update()
    out = dump(mask, w)
    # A click that hits nothing passes on, though it may have deselected.
    if case["feature"] not in ("op.mask.select", "op.mask.select_circle"):
        out["finished"] = items.values(["FINISHED" in result], w)
    return {"out": out, "changed": out != before}


def run(name, props):
    module, name = name.split(".")
    if name == "select_circle":  # of masks or of tracks
        # Without a gesture it crashes. Invoked, it runs once where the mouse is, and does not say how it ended.
        put_mouse(props.pop("x"), props.pop("y"))
        assert getattr(bpy.ops, module).select_circle("INVOKE_DEFAULT", **props) == {"RUNNING_MODAL"}
        return ()
    return getattr(getattr(bpy.ops, module), name)("EXEC_DEFAULT", **props)


EVENT = (ctypes.c_uint64 * 64)()


def put_mouse(x, y):
    """Gives the window the mouse event it does not have in the background, at a pixel of the region."""
    region = bpy.context.region
    # DNA_windowmanager_types.h: `runtime` is the 31st word of wmWindow. BKE_wm_runtime.hh: the text
    # `recents_storage_key` is 32 bytes in, and `eventstate` 120 bytes after it.
    runtime = (ctypes.c_uint64 * 31).from_address(bpy.context.window.as_pointer())[30]
    words = (ctypes.c_uint64 * 20).from_address(runtime)
    assert words[4] == runtime + 48 and words[19] in (0, ctypes.addressof(EVENT))
    # WM_types.hh: wmEvent starts with next and prev, type, val, and then xy.
    (ctypes.c_int * 2).from_buffer(EVENT, 20)[:] = (region.x + x, region.y + y)
    words[19] = ctypes.addressof(EVENT)


# The clip editor's tracks

TRACK = ("name", "hide", "lock", "select_anchor", "select_pattern", "select_search", "use_custom_color", "pattern_match", "motion_model", "frames_limit", "margin",
         "use_brute", "use_normalization", "use_mask", "use_red_channel", "use_green_channel", "use_blue_channel")


def make_clip(spec):
    """The clip of `tracked_clip` in pkg/compositor/oracle.py. A marker may say in a fifth value whether it is
    keyframed, and "props" of a track are properties of it."""
    plain = copy.deepcopy(spec)
    for x in plain.get("tracks", {}).values():
        x["markers"] = [m[:4] for m in x["markers"]]
        x.pop("props", None)
    clip = shared.tracked_clip(plain)
    ob = clip.tracking.objects[0]
    for name, x in spec.get("tracks", {}).items():
        t = ob.tracks[name]
        t.select = False
        for m, row in zip(t.markers, x["markers"]):
            m.is_keyed = row[4] if len(row) > 4 else True
        for k, v in x.get("props", {}).items():
            setattr(t, k, v)
    for k, v in spec.get("object", {}).items():
        setattr(ob, k, v)
    if "annotation" in spec:
        clip.annotation = drawing(spec["annotation"])
    for k, v in spec.get("dopesheet", {}).items():
        setattr(clip.tracking.dopesheet, k, v)
    for k, v in spec.get("settings", {}).items():
        setattr(clip.tracking.settings, k, v)
    return clip


def drawing(spec):
    """An annotation: "layers" of frames of strokes of points, and which is "active"."""
    made = bpy.data.annotations.new("Drawing")
    for frames in spec["layers"]:
        layer = made.layers.new("Layer", set_active=False)
        for i, strokes in enumerate(frames):
            frame = layer.frames.new(i + 1)
            for points in strokes:
                stroke = frame.strokes.new()
                stroke.points.add(len(points))
                for p, at in zip(stroke.points, points):
                    p.co = (*at, 0)
    if spec["active"] >= 0:
        made.layers.active_index = spec["active"]
    return made


def plane_words(plane):
    """What Python does not show of a plane. DNA_tracking_types.h: `point_tracks` of MovieTrackingPlaneTrack is 80
    bytes in, then come their number, the markers, their number and `flag`. A marker has 8 corners, a frame and a
    flag, whose second bit says that it was tracked. A name is 16 bytes into MovieTrackingTrack."""
    at = plane.as_pointer()
    count, flag = ctypes.c_int.from_address(at + 88).value, ctypes.c_int.from_address(at + 108).value
    tracks = (ctypes.c_uint64 * count).from_address(ctypes.c_uint64.from_address(at + 80).value) if count else ()
    names = [ctypes.string_at(p + 16).decode() for p in tracks]
    markers = ctypes.c_uint64.from_address(at + 96).value
    return names, flag, [ctypes.c_int.from_address(markers + 40 * i + 36).value >> 1 & 1 for i in range(len(plane.markers))]


def dump_clip(clip, w):
    out = {"active object": items.values([clip.tracking.active_object_index], w)}
    out["objects"] = items.text(["%s camera=%d" % (o.name, o.is_camera) for o in clip.tracking.objects])
    s = clip.tracking.stabilization
    out["stabilization"] = items.text(["%s | %s" % (" ".join(t.name for t in s.tracks), " ".join(t.name for t in s.rotation_tracks)), "%d %d" % (s.active_track_index, s.active_rotation_track_index)])
    for i, o in enumerate(clip.tracking.objects):
        tracks, planes = list(o.tracks), list(o.plane_tracks)
        find = lambda all, x: next((k for k, y in enumerate(all) if x and y.as_pointer() == x.as_pointer()), -1)
        # Python gives what is active in the active object, whichever object is asked.
        plane = clip.tracking.plane_tracks.active if i == clip.tracking.active_object_index else None
        name = "object %d " % i
        out[name + "active"] = items.values([find(tracks, o.tracks.active), find(planes, plane), o.keyframe_a, o.keyframe_b], w)
        out[name + "tracks"] = items.text([" ".join(str(int(v) if isinstance(v, bool) else v) for v in (getattr(t, k) for k in TRACK)) for t in tracks])
        out[name + "numbers"] = items.values([x for t in tracks for x in (*t.offset, t.weight, t.weight_stab, t.correlation_min, *t.color, len(t.markers))], w, 9)
        marks = [m for t in tracks for m in t.markers]
        out[name + "markers"] = items.values([x for m in marks for x in (m.frame, m.mute, m.is_keyed, *m.co)], w, 5)
        out[name + "areas"] = items.values([x for m in marks for x in (*(v for q in m.pattern_corners for v in q), *m.search_min, *m.search_max)], w, 12)
        words = [plane_words(p) for p in planes]
        out[name + "planes"] = items.text(["%s select=%d hide=%d auto=%d: %s" % (p.name, p.select, f >> 1 & 1, p.use_auto_keying, " ".join(names)) for p, (names, f, _) in zip(planes, words)])
        out[name + "plane markers"] = items.values([x for p, (_, _, tracked) in zip(planes, words) for m, t in zip(p.markers, tracked) for x in (m.frame, m.mute, t, *(v for q in m.corners for v in q))], w, 11)
        r = o.reconstruction
        out[name + "scale"] = items.values([struct_float(o, 84)], w)
        out[name + "solution"] = items.values([r.is_valid, r.average_error if r.is_valid else 0, len(r.cameras)], w)
        out[name + "cameras"] = items.values([x for c in r.cameras for x in (c.frame, *(v for col in c.matrix.col for v in col))], w, 17)
        out[name + "camera errors"] = items.values([c.average_error for c in r.cameras], w)
        out[name + "bundles"] = items.values([x for t in tracks for x in (t.has_bundle, *(t.bundle if t.has_bundle else (0, 0, 0)))], w, 4)
        out[name + "track errors"] = items.values([t.average_error if t.has_bundle else 0 for t in tracks], w)
    s = clip.tracking.settings
    out["settings"] = items.text(["%s" % getattr(s, "default_" + k) for k in ("pattern_size", "search_size", "frames_limit", "pattern_match", "margin", "motion_model")] + ["%d" % getattr(s, "use_default_" + k) for k in USES])
    out["setting numbers"] = items.values([s.default_correlation_min, s.default_weight], w)
    c = clip.tracking.camera
    out["lens"] = items.values([c.focal_length_pixels, *c.principal_point, c.k1, c.k2, c.k3, c.division_k1, c.division_k2, c.nuke_k1, c.nuke_k2, c.nuke_p1, c.nuke_p2, c.brown_k1, c.brown_k2, c.brown_k3, c.brown_k4, c.brown_p1, c.brown_p2], w)
    return out


USES = ("brute", "normalization", "mask", "red_channel", "green_channel", "blue_channel")


def struct_float(x, at):
    return ctypes.c_float.from_address(x.as_pointer() + at).value


def make_world(spec, clip):
    """Objects around a clip: "objects" with a "name", a "kind", "props", a "parent" and "constraints"."""
    scene, made = bpy.context.scene, {}
    for x in spec["objects"]:
        data = {"CAMERA": bpy.data.cameras, "MESH": bpy.data.meshes, "LIGHT": bpy.data.lights}.get(x.get("kind"))
        ob = made[x["name"]] = bpy.data.objects.new(x["name"], data.new(x["name"], **({"type": "POINT"} if x["kind"] == "LIGHT" else {})) if data is not None else None)
        if "collection" not in x:
            scene.collection.objects.link(ob)
        else:
            if x["collection"] not in bpy.data.collections:
                scene.collection.children.link(bpy.data.collections.new(x["collection"]))
            bpy.data.collections[x["collection"]].objects.link(ob)
        for k, v in x.get("props", {}).items():
            setattr(ob, k, v)
        ob.select_set(x.get("select", False))
        for k, v in x.get("custom", {}).items():
            ob[k] = v
        if "parent" in x:
            ob.parent = made[x["parent"]]
    for x in spec["objects"]:
        for y in x.get("constraints", ()):
            con = made[x["name"]].constraints.new(y["type"])
            for k, v in y.items():
                if k == "inverse":
                    # DNA_constraint_types.h: `data` is 16 bytes into bConstraint, and `invmat` 80 bytes into bObjectSolverConstraint.
                    con.set_inverse_pending = False
                    (ctypes.c_float * 16).from_address(ctypes.c_uint64.from_address(con.as_pointer() + 16).value + 80)[:] = v
                elif k != "type":
                    setattr(con, k, clip if k == "clip" else made[v] if k in ("camera", "depth_object") else v)
    scene.camera = made.get(spec.get("camera"))
    for name in spec.get("layers", ()):
        scene.view_layers.new(name)
    if "tree" in spec:
        scene.compositing_node_group = bpy.data.node_groups.new(spec["tree"], "CompositorNodeTree")
    if "sky" in spec:
        scene.world = bpy.data.worlds.new(spec["sky"])
    bpy.context.view_layer.objects.active = made.get(spec.get("active"))
    scene.active_clip = clip if spec.get("clip") else None
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    bpy.context.view_layer.update()


# How the editor looks before a case, which would otherwise find it as the one before left it.
LOOKS = {"show_marker_pattern": True, "show_marker_search": False, "show_disabled": True, "zoom_percentage": 100, "view": "CLIP", "lock_selection": False, "pivot_point": "MEDIAN_POINT",
         "cursor_location": (0, 0), "show_graph_tracks_motion": True, "show_graph_tracks_error": False, "show_graph_only_selected": False, "show_graph_hidden": False}


def zoom_to_mouse(on):
    bpy.context.preferences.inputs.use_zoom_to_mouse = on


def offsets(space):
    """DNA_space_types.h: `xof`, `yof`, `xlockof` and `ylockof` of SpaceClip are 44 bytes in, before its zoom."""
    assert ctypes.c_float.from_address(space.as_pointer() + 60).value == space.zoom_percentage / 100 or space.zoom_percentage != 100
    return (ctypes.c_float * 4).from_address(space.as_pointer() + 44)


def knots(track):
    """DNA_tracking_types.h: `flag` of MovieTrackingMarker is 60 bytes in, and its third and fourth bits say whether
    the marker is selected in the graph."""
    return [(ctypes.c_int * 1).from_address(m.as_pointer() + 60) for m in track.markers]


def dump_space(w, clip):
    space, scene = bpy.context.space_data, bpy.context.scene
    out = {"mode": items.text([space.mode, space.view, "lock=%d" % space.lock_selection])}
    out["view"] = items.values([space.zoom_percentage / 100, *offsets(space), *space.cursor_location], w)
    out["frames"] = items.values([scene.frame_start, scene.frame_end, scene.frame_current], w)
    out["knots"] = items.values([f[0] >> 2 & 3 for o in clip.tracking.objects for t in o.tracks for f in knots(t)], w)
    out["listed"] = items.values([ctypes.c_int.from_address(t.as_pointer() + 152).value >> 10 & 1 for o in clip.tracking.objects for t in o.tracks], w)
    if space.view != "CLIP":
        out["chart"] = items.values(list((ctypes.c_float * 4).from_address(bpy.context.region.view2d.as_pointer() + 16)), w)
    return {"space " + k: v for k, v in out.items()}


def put_solution(clip, spec):
    """What a solver finds, which Python does not let change. DNA_tracking_types.h: `bundle_pos` of a track is 136
    bytes in and `flag` 152, whose second bit says that there is a bundle. `cameras` of an object is 152 bytes in,
    after their number, and each is a frame, an error and a matrix."""
    ob = clip.tracking.objects[clip.tracking.active_object_index]
    for i, t in enumerate(ob.tracks):
        at = spec["bundles"][i] if i < len(spec["bundles"]) else None
        flag = ctypes.c_int.from_address(t.as_pointer() + 152)
        flag.value = flag.value & ~2 | (2 if at else 0)
        if at:
            (ctypes.c_float * 3).from_address(t.as_pointer() + 136)[:] = at
            assert max(abs(a - b) for a, b in zip(t.bundle, at)) < 1e-6
    if "cameras" in spec:
        count = ctypes.c_int.from_address(ob.as_pointer() + 148)
        assert count.value >= len(spec["cameras"])
        count.value = len(spec["cameras"])
        start = ctypes.c_uint64.from_address(ob.as_pointer() + 152).value
        for i, (frame, m) in enumerate(spec["cameras"]):
            ctypes.c_int.from_address(start + 72 * i).value = frame
            ctypes.c_float.from_address(start + 72 * i + 4).value = 0
            (ctypes.c_float * 16).from_address(start + 72 * i + 8)[:] = m
        assert [c.frame for c in ob.reconstruction.cameras] == [c[0] for c in spec["cameras"]]


def dump_world(w, clip):
    """The objects of the scene, by name."""
    scene, out = bpy.context.scene, {}
    all = sorted(scene.objects, key=lambda o: o.name)
    out["objects"] = items.text(["%s %s %s select=%d active=%d: %s" % (o.name, o.type, o.parent.name if o.parent else "-", o.select_get(), o == bpy.context.view_layer.objects.active, " ".join(c.type for c in o.constraints)) for o in all])
    out["object places"] = items.values([x for o in all for v in (o.location, o.rotation_euler, o.scale) for x in v], w, 9)
    follow = [c for o in all for c in o.constraints if c.type == "FOLLOW_TRACK"]
    out["follow"] = items.text(["%s %s %s %s active=%d 3d=%d %d" % (c.name, c.object, c.track, c.camera.name if c.camera else "-", c.use_active_clip, c.use_3d_position, c.clip == clip) for c in follow])
    out["points"] = items.values([x for o in all if o.type == "MESH" for v in o.data.vertices for x in v.co], w, 3)
    names, keys = [], []
    for o in all:
        action = o.animation_data.action if o.animation_data else None
        for f in action.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves if action else ():
            names.append("%s %s %d %s" % (o.name, f.data_path, f.array_index, f.group.name if f.group else "-"))
            keys += [x for k in f.keyframe_points for v in (k.handle_left, k.co, k.handle_right) for x in v]
    out["curves"] = items.text(names)
    out["keys"] = items.values(keys, w, 6)
    r = scene.render
    out["scene"] = items.values([r.resolution_x, r.resolution_y, scene.active_clip == clip], w)
    c = scene.camera.data if scene.camera and scene.camera.type == "CAMERA" else None
    out["background"] = items.text(["%s %d %d %s %d" % (b.source, b.clip == clip, b.use_camera_clip, b.clip_user.proxy_render_size, b.clip_user.use_render_undistorted) for b in c.background_images] + ["shown=%d" % c.show_background_images] if c else [])
    return {"world " + k: v for k, v in out.items()}


def dump_setup(w):
    """What clip.setup_tracking_scene makes, but for the objects."""
    scene, out = bpy.context.scene, {}
    world, r = scene.world, scene.render
    out["layers"] = items.text(["%s sky=%d %s" % (l.name, l.use_sky, " ".join("%s:%d%d" % (c.name, c.holdout, c.indirect_only) for c in sorted(l.layer_collection.children, key=lambda c: c.name))) for l in scene.view_layers] + [bpy.context.view_layer.name, "blur=%d" % r.use_motion_blur])
    out["collections"] = items.text(["%s: %s" % (c.name, " ".join(sorted(o.name for o in c.objects))) for c in sorted(scene.collection.children, key=lambda c: c.name)] + [" ".join(sorted(o.name for o in scene.collection.objects))])
    out["world"] = items.values([world.light_settings.distance, world.light_settings.ao_factor], w) if world else items.text([])
    trees = [world.node_tree if world else None, scene.compositing_node_group]
    for name, tree in zip(("world nodes", "nodes"), trees):
        def said(n):
            words = [n.bl_idname, n.name, "%g %g" % tuple(n.location)]
            for key in ("scene", "clip"):
                if getattr(n, key, None):
                    words.append(key)
            if n.bl_idname == "CompositorNodeRLayers":
                words.append(n.layer)
            if n.bl_idname in ("CompositorNodeMovieDistortion", "CompositorNodeScale"):
                words.append(n.inputs["Type"].default_value)
            return " ".join(words)
        out[name] = items.text([tree.name if name == "nodes" else "", *(said(n) for n in tree.nodes)] if tree else [])
        out[name + " links"] = items.text(sorted("%s.%s > %s.%s" % (l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name) for l in tree.links) if tree else [])
    out["trees"] = items.text(sorted("%s fake=%d" % (t.name, t.use_fake_user) for t in bpy.data.node_groups))
    out["effects"] = items.text(["%s %s" % (e.name, e.is_active) for e in scene.compositor_effects])
    out["catchers"] = items.text(sorted("%s %d %s" % (o.name, o.is_shadow_catcher, o.get("is_ground")) for o in scene.objects))
    meshes = [o.data for o in sorted(scene.objects, key=lambda o: o.name) if o.type == "MESH"]
    out["faces"] = items.values([i for m in meshes for p in m.polygons for i in p.vertices], w, 4)
    out["edges"] = items.text(sorted("%d %d" % tuple(sorted(e.vertices)) for m in meshes for e in m.edges))
    c = scene.camera.data if scene.camera else None
    out["lens"] = items.values([c.sensor_width, c.lens, c.shift_x, c.shift_y, c.sensor_fit == "HORIZONTAL"], w) if c else items.text([])
    return {"setup " + k: v for k, v in out.items()}


def scale_interface():
    """Picking measures distances in units of the interface, whose size is zero until there is a window.
    DNA_userdef_types.h: `ui_scale`, `ui_line_width`, `dpi` and then `scale_factor`."""
    system = bpy.context.preferences.system
    if system.ui_scale:
        return
    words = (ctypes.c_int * 4096).from_address(system.as_pointer())
    one = ctypes.c_int.from_buffer(ctypes.c_float(1)).value
    at = [i for i in range(4090) if words[i] == one and words[i + 2] == system.dpi and words[i + 3] == words[i + 4] == 0]
    assert len(at) == 1, at
    words[at[0] + 3] = one
    assert system.ui_scale == 1


def opened(w):
    """The clip of the editor and all clips."""
    clip = bpy.context.space_data.clip
    return {"opened": items.text(["%s %s %s" % (clip.name, os.path.basename(clip.filepath), clip.source)]),
            "opened sizes": items.values([*clip.size, clip.frame_duration, clip.frame_start, clip.tracking.camera.focal_length_pixels, len(bpy.data.movieclips)], w)}


def plane_image(w, clip):
    """The image of the active plane."""
    plane = clip.tracking.plane_tracks.active
    im = plane.image if plane else None
    if not im:
        return {"image": items.text([])}
    return {"image": items.text([im.name, im.source, im.colorspace_settings.name, "%d %d float=%d" % (*im.size, im.is_float), "%d %d float=%d" % (im.generated_width, im.generated_height, im.use_generated_float)]),
            "image pixels": items.values([x if im.is_float else round(x * 255) for x in im.pixels], w, 4)}


def files_below(top):
    return sorted(os.path.relpath(os.path.join(d, x), top) + ("/" if x in ds else "") for d, ds, fs in os.walk(top) for x in ds + fs)


def settle(top, clip):
    """Proxies are built by a thread, and nothing tells without a window when it is done: when all files are there
    and grow no more."""
    scene, sizes = bpy.context.scene, sum(getattr(clip.proxy, k) for k in dir(clip.proxy) if k.startswith("build_"))
    frames = 0
    while scene.frame_start + frames <= scene.frame_end and scene.frame_start + frames - clip.frame_start < clip.frame_duration:
        frames += 1
    before, still, end = None, 0, time.time() + 20
    while still < 8 or len(before) < (sizes * frames if clip.use_proxy else 0):
        time.sleep(0.05)
        assert time.time() < end, ("proxies are missing", before)
        now = [(f, os.path.getsize(os.path.join(top, f))) for f in files_below(top) if f.endswith(".jpg")]
        still = still + 1 if now == before else 0
        before = now


def dump_files(top, w):
    files = [f for f in files_below(top) if not (f.startswith("floor_") and f.endswith(".png"))]
    out = {"files": items.text(files)}
    for f in files:
        if f.endswith(".jpg"):
            im = bpy.data.images.load(os.path.join(top, f))
            out["file " + f] = items.values([round(x * 255) for x in im.pixels], w, 4)
            bpy.data.images.remove(im)
    return out


def tracks(case, w):
    drawn = case.get("space", {}).get("view") == "DOPESHEET"
    if "disk" in case or drawn:
        # The job that builds proxies never ends without a window, and keeps later ones from starting. The dopesheet
        # is only made when it is drawn.
        return own.run(case, w, drawn)
    return tracks_on(case, w)


def tracks_here(case, w):
    if "disk" not in case:
        return tracks_on(case, w)
    # With files of its own, and "disk" are some more of them.
    with tempfile.TemporaryDirectory() as top:
        file = case["clip"]["file"]
        for f in os.listdir(os.path.dirname(file)):
            shutil.copy(os.path.join(os.path.dirname(file), f), top)
        for f in case["disk"]:
            os.makedirs(os.path.dirname(os.path.join(top, f)), exist_ok=True)
            open(os.path.join(top, f), "w").close()
        case = {**case, "clip": {**case["clip"], "file": os.path.join(top, os.path.basename(file))}}
        before = files_below(top)
        out = tracks_on(case, w, top)
        out["out"].update(dump_files(top, w))
        out["changed"] = out["changed"] or files_below(top) != before
        return out


def list_tracks(case):
    """Draws the editor when it shows the dopesheet, which makes its list. Gives the region that operators need."""
    if bpy.context.space_data.view != "DOPESHEET":
        return bpy.context.region
    assert bpy.context.preferences.system.ui_scale == 1
    bpy.ops.wm.redraw_timer(type="DRAW_WIN", iterations=1)
    region = next(r for r in bpy.context.area.regions if r.type == "PREVIEW")
    (ctypes.c_float * 4).from_address(region.view2d.as_pointer() + 16)[:] = case["view"]
    return region


def tracks_on(case, w, top=None):
    """An operator on tracks. "space" are properties of the clip editor, and "steps" as in `masks`; the step "plane"
    sets properties of the last plane."""
    scale_interface()
    scene = bpy.context.scene
    if case["feature"] == "op.clip.solve_camera":
        scene.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        scene.collection.objects.link(scene.camera)
    clip = make_clip(case["clip"])
    scene.frame_start, scene.frame_end = case.get("range", (1, 250))
    scene.frame_set(case.get("frame", 1))
    ob = clip.tracking.objects[0]
    if case.get("active"):
        ob.tracks.active = ob.tracks[case["active"]]
    for name in case.get("stabilize", ()):
        with editor(clip, None):
            keep = [(t, t.select_anchor, t.select_pattern, t.select_search) for t in ob.tracks]
            for t in ob.tracks:
                t.select = t.name == name[0]
            getattr(bpy.ops.clip, "stabilize_2d_rotation_add" if name[1] else "stabilize_2d_add")()
            for t, a, b, c in keep:
                t.select_anchor, t.select_pattern, t.select_search = a, b, c
    for k, v in case.get("stabilization", {}).items():
        setattr(clip.tracking.stabilization, k, v)
    for k, v in case.get("proxy", {}).items():
        setattr(clip if k.startswith("use_") else clip.proxy, k, os.path.join(top, v) if k == "directory" else v)
    if "world" in case:
        make_world(case["world"], clip)
    mask = make_mask(case["mask"], clip) if "mask" in case else None
    if mask:
        scene.frame_set(case.get("frame", 1))
    props = dict(case.get("props", {}))
    if "path" in props:
        props["path"] = [{"name": "", "loc": p, "time": 0} for p in props["path"]]
    if "open" in case:
        props["directory"], name = os.path.split(case["open"])
        props["directory"] += "/"
        props["files"] = [{"name": name}]
    with editor(clip, mask, case.get("view")):
        space = bpy.context.space_data
        # Drawing keeps the frame of the editor the same as that of the scene.
        space.clip_user.frame_current = scene.frame_current
        # The editor stays as the case before left it.
        looks = {**LOOKS, **case.get("space", {})}
        moved = looks.pop("offset", (0, 0)), looks.pop("lock_offset", (0, 0))
        zoom_to_mouse(looks.pop("use_zoom_to_mouse", False))
        for k, v in looks.items():
            setattr(space, k, v)
        offsets(space)[:] = (*moved[0], *moved[1])
        list_tracks(case)
        for name, more in case.get("steps", ()):
            if name == "plane":
                for k, v in more.items():
                    setattr(ob.plane_tracks[-1], k, v)
            elif name == "select":
                for t in ob.tracks:
                    t.select = t.name in more
            elif name == "frame":
                scene.frame_set(more)
                space.clip_user.frame_current = more
            elif name == "knots":
                for f, bits in zip(knots(ob.tracks[more[0]]), more[1]):
                    f[0] = f[0] & ~12 | bits << 2
            elif name == "select active":
                for t in clip.tracking.objects[clip.tracking.active_object_index].tracks:
                    t.select = t.name in more
            elif name == "area":
                t, frame, corners, low, high = more
                m = ob.tracks[t].markers.find_frame(frame)
                m.search_min, m.search_max, m.pattern_corners = low, high, corners
            elif name == "solution":
                put_solution(clip, more)
                # The scene is evaluated from a copy of the clip.
                clip.update_tag()
                for o in scene.objects:
                    o.update_tag()
                bpy.context.view_layer.update()
            elif name == "move":
                t, frame, at = more
                ob.tracks[t].markers.find_frame(frame).co = at
            else:
                assert "FINISHED" in run(name, more), name
                if name == "clip.rebuild_proxy":
                    settle(top, clip)
        region = list_tracks(case)
        look = lambda: {**dump_clip(clip, w), **dump_space(w, clip), **(opened(w) if case["feature"] in ("op.clip.open", "op.clip.reload") else {}), **(plane_image(w, clip) if case["feature"].endswith("_plane_marker") else {}), **(dump_world(w, clip) if "world" in case else {}), **(dump_setup(w) if case["feature"].endswith("setup_tracking_scene") else {})}
        with bpy.context.temp_override(region=region):
            before = look(), scene.frame_current
        try:
            with bpy.context.temp_override(region=region):
                result = run(case["feature"].split(".", 1)[1], props)
        except RuntimeError as e:
            # Python raises what an operator reports as an error.
            if not str(e).startswith("Error: "):
                raise
            result = {"CANCELLED"}
        if case["feature"] == "op.clip.rebuild_proxy":
            settle(top, clip)
        with bpy.context.temp_override(region=region):
            out = look()
    changed = (out, scene.frame_current) != before
    out["frame"] = items.values([scene.frame_current], w)
    camera, r = scene.camera, scene.render
    if case["feature"] == "op.clip.solve_camera":
        c = camera.data
        out["camera"] = items.values([c.lens, c.sensor_width, c.shift_x, c.shift_y, r.resolution_x, r.resolution_y, r.pixel_aspect_x, r.pixel_aspect_y, scene.active_clip == clip], w)
    # A box around nothing passes on too, though it may have deselected.
    if case["feature"] not in ("op.clip.select", "op.clip.select_circle", "op.clip.graph_select_box"):
        out["finished"] = items.values(["FINISHED" in result], w)
    return {"out": out, "changed": changed}
