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

import bpy

import items

spec = importlib.util.spec_from_file_location("compositor_oracle", os.path.join(os.path.dirname(__file__), "..", "compositor", "oracle.py"))
shared = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shared)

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
    if name == "select_circle":
        # Without a gesture it crashes. Invoked, it runs once where the mouse is, and does not say how it ended.
        put_mouse(props.pop("x"), props.pop("y"))
        assert bpy.ops.mask.select_circle("INVOKE_DEFAULT", **props) == {"RUNNING_MODAL"}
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
