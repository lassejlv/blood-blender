# SPDX-License-Identifier: GPL-3.0-or-later
"""Sends mouse and keyboard events to a real Blender window on a screen that exists in memory.

The `live` driver. A case holds, for both sides:
    before   operators that get the scene ready: [["object.mode_set", {"mode": "EDIT"}], ...]
    area     IMAGE_EDITOR for the image editor in paint mode, on the first image, with 4 pixels to one of the image. Places are [u, v] then
    axis     where the 3D view looks from, FRONT unless set. It is orthographic, with 100 pixels to a unit
    tool     the tool of the toolbar to use
    events   what a person does:
             ["move", [x, y, z], right, up]   the mouse goes to a place in the world, and some pixels beside it
             ["down"], ["up"]                 a mouse button: LEFT unless named, with any of SHIFT, CTRL and ALT after it
             ["key", "G"]                     a key, with modifiers after it. Digits and signs are named as Blender names them
             ["wheel", 1]                     one step away from the user, or -1 towards them
             ["tool", "builtin.bevel"]        another tool from here on
             ["run", "mesh.split", {}]        an operator, as a menu starts it. Without arguments of its own it gets `props`
             ["select", "Circle"]             an object that is selected too, whatever the mode
             ["stencil"]                      an image for the Mask brush
             ["drag", "DEFAULT"]              the Drag setting: the tool itself, or FALLBACK for the selection
    view     also compare where the view looks from
    props    {"VIEW_3D": "EDIT_MESH"} says which mode of a tool the case is for, and it has to be in that mode
The scene is the one Blender starts with: a cube, a light and a camera.
"""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import bpy

PIXELS = 100
WIDTH, HEIGHT = 1116, 688
AXES = {"FRONT": (.7071067811865476, .7071067811865476, 0, 0), "TOP": (1, 0, 0, 0), "RIGHT": (.5, .5, .5, .5)}
SCREEN = "-screen 0 1360x840x24 -dpi 96"


def live(case, w):
    """In the Blender that parity started, which has no window."""
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "answer.json"
        command = [bpy.app.binary_path, "--factory-startup", "--enable-event-simulate", "-t", "2", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(out)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", SCREEN, *command]
        ran = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        if not out.exists():
            raise RuntimeError(ran.stdout.decode(errors="replace")[-900:])
        answer = json.loads(out.read_text())
    for item in answer["out"].values():
        for key, kind in (("values", "f32"), ("matrices", "f32"), ("positions", "f32"), ("edges", "i32"), ("face_offsets", "i32"),
                          ("corner_verts", "i32"), ("corner_edges", "i32"), ("pixels", "f32")):
            if key in item:
                item[key] = w.array(item[key], kind)
        for attribute in item.get("attributes", {}).values():
            attribute["data"] = w.array(attribute["data"], "u8")
    return answer


def scene(c):
    """Everything an event can change, as plain lists."""
    out = {}
    names, flags, matrices = [], [], []
    for ob in sorted(c.view_layer.objects, key=lambda o: o.name):
        names.append("%s %s" % (ob.name, ob.mode))
        flags += [int(ob.select_get()), int(ob == c.view_layer.objects.active)]
        matrices += [x for row in ob.matrix_world for x in row]
        if ob.type != "MESH":
            continue
        if ob.mode == "EDIT":
            ob.update_from_editmode()
        me = ob.data
        out["mesh " + ob.name] = {
            "kind": "mesh", "positions": [x for v in me.vertices for x in v.co], "edges": [i for e in me.edges for i in e.vertices],
            "face_offsets": [p.loop_start for p in me.polygons] + [len(me.loops)], "corner_verts": [x.vertex_index for x in me.loops],
            "corner_edges": [x.edge_index for x in me.loops], "attributes": {}}
        if ob.mode == "EDIT":
            for name, domain, many in ((".select_vert", "point", me.vertices), (".select_edge", "edge", me.edges), (".select_poly", "face", me.polygons)):
                out["mesh " + ob.name]["attributes"][name] = {"domain": domain, "size": 1, "data": [int(x.select) for x in many]}
    out["names"] = {"kind": "text", "text": names}
    out["flags"] = {"kind": "values", "size": 1, "values": flags}
    out["matrices"] = {"kind": "transforms", "matrices": matrices}
    if c.mode == "SCULPT":
        me = c.object.data
        for a in me.color_attributes:
            out["colors " + a.name] = {"kind": "values", "size": 4, "values": [x for v in a.data for x in v.color]}
        if ".sculpt_mask" in me.attributes:
            out["mask"] = {"kind": "values", "size": 1, "values": [v.value for v in me.attributes[".sculpt_mask"].data]}
        paint = c.tool_settings.sculpt
        brush, all_brushes = paint.brush, paint.unified_paint_settings
        out["brush"] = {"kind": "values", "size": 2, "values": [all_brushes.size if brush.use_unified_size else brush.size,
                                                             all_brushes.strength if brush.use_unified_strength else brush.strength]}
    if c.mode.startswith("PAINT_"):
        out.update(painted(c))
    out["cursor"] = {"kind": "values", "size": 3, "values": list(c.scene.cursor.location)}
    return out


def flatten(area, region):
    """Shows the image with 4 pixels to one and its corner on a whole pixel, and answers where that corner is.
    DNA_space_types.h: xof, yof and zoom of SpaceImage."""
    flat = area.spaces.active
    low = [(n - 4 * size) / 2 - 2 for n, size in zip((region.width, region.height), flat.image.size)]
    (ctypes.c_float * 3).from_address(flat.as_pointer() + 10536)[:] = [*((x - round(x)) / 4 for x in low), 4]
    area.tag_redraw()
    return low


def painted(c):
    """The brush of a paint mode, and what it leaves behind: pixels, colors and weights."""
    ts, me, ob = c.tool_settings, c.object.data, c.object
    paint = {"PAINT_TEXTURE": ts.image_paint, "PAINT_VERTEX": ts.vertex_paint, "PAINT_WEIGHT": ts.weight_paint}[c.mode]
    brush, shared = paint.brush, paint.unified_paint_settings
    owner = shared if brush.use_unified_color else brush
    values = [shared.size if brush.use_unified_size else brush.size, shared.strength if brush.use_unified_strength else brush.strength]
    values += [brush.weight] if c.mode == "PAINT_WEIGHT" else [*owner.color, *owner.secondary_color]
    out = {"brush": {"kind": "values", "size": 1, "values": values}, "brush name": {"kind": "text", "text": [brush.name]}}
    for a in me.color_attributes:
        out["colors " + a.name] = {"kind": "values", "size": 4, "values": [x for v in a.data for x in v.color]}
    for g in ob.vertex_groups:
        out["weights " + g.name] = {"kind": "values", "size": 1, "values": [next((x.weight for x in v.groups if x.group == g.index), 0) for v in me.vertices]}
    for im in bpy.data.images:
        if im.type not in ("RENDER_RESULT", "COMPOSITING"):
            out["image " + im.name] = {"kind": "image", "width": im.size[0], "height": im.size[1], "channels": 4, "pixels": list(im.pixels)}
    return out


def steps(case):
    """What happens in the window. Each yield lets Blender handle its events."""
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    from mathutils import Quaternion, Vector
    c = bpy.context
    window = c.window
    area = next(a for a in c.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    space = area.spaces.active
    r3d = space.region_3d
    space.show_gizmo_navigate = False
    here = {"window": window, "area": area, "region": region}
    # As large as our view, because some tools turn a part of its size into a number.
    with c.temp_override(window=window):
        bpy.ops.screen.area_move(x=area.x + area.width, y=area.y + area.height // 2, delta=WIDTH - region.width)
    yield
    with c.temp_override(window=window):
        bpy.ops.screen.area_move(x=area.x + area.width // 2, y=area.y, delta=region.height - HEIGHT)
    yield
    with c.temp_override(**here):
        for op, props in case.get("before", ()):
            module, name = op.split(".")
            getattr(getattr(bpy.ops, module), name)(**props)
        if case.get("tool"):
            bpy.ops.wm.tool_set_by_id(name=case["tool"], space_type="VIEW_3D")
        r3d.view_perspective = "ORTHO"
        r3d.view_rotation = Quaternion(AXES[case.get("axis", "FRONT")])
        r3d.view_location = (0, 0, 0)
    yield
    yield
    images = case.get("area") == "IMAGE_EDITOR"
    if images:
        area.type = "IMAGE_EDITOR"
        yield
        yield
        flat = area.spaces.active
        flat.image = next(im for im in bpy.data.images if im.type not in ("RENDER_RESULT", "COMPOSITING"))
        flat.ui_mode = "PAINT"
        region = next(r for r in area.regions if r.type == "WINDOW")
        here["region"] = region
        low = flatten(area, region)
        yield
        yield

    def place(co):
        if images:
            return Vector(round(x) + 4 * size * u for x, size, u in zip(low, flat.image.size, co))
        r3d.update()
        return location_3d_to_region_2d(region, r3d, Vector(co))

    if not images:
        # As many pixels to a unit as the other side has, with the middle of the world on a whole pixel.
        right = r3d.view_rotation @ Vector((1, 0, 0))
        up = r3d.view_rotation @ Vector((0, 1, 0))
        r3d.view_distance *= (place(right) - place((0, 0, 0))).length / PIXELS
        middle = place((0, 0, 0))
        r3d.view_location += right * ((middle.x - round(middle.x)) / PIXELS) + up * ((middle.y - round(middle.y)) / PIXELS)
    start = r3d.view_distance
    yield
    watch = r3d if case.get("view") else None

    def look():
        out = scene(c)
        if watch:
            turn = r3d.view_rotation.to_matrix()
            out["view"] = {"kind": "values", "size": 3,
                           "values": [x for row in turn for x in row] + list(r3d.view_location) + [r3d.view_distance / start, 0, 0]}
        return out

    mode = (case.get("props") or {}).get("VIEW_3D")
    if images and flat.ui_mode != case["props"]["IMAGE_EDITOR"]:
        raise RuntimeError("the image editor is in %s" % flat.ui_mode)
    if mode and c.mode != mode:
        raise RuntimeError("the case says %s and the view is in %s" % (mode, c.mode))
    before = look()
    x = y = 0
    down = []
    for event in [*case["events"], ["rest"]]:
        what, rest = event[0], event[1:]
        # A modifier stays down for as long as the events that follow each other name it.
        for name in ("SHIFT", "CTRL", "ALT"):
            if (name in rest) != (name in down):
                down = [d for d in down if d != name] + ([name] if name in rest else [])
                window.event_simulate(type="LEFT_" + name, value="PRESS" if name in rest else "RELEASE", x=x, y=y, **{d.lower(): True for d in down})
                yield
        held = {m.lower(): m in rest for m in ("SHIFT", "CTRL", "ALT")}
        if what == "move":
            p = place(rest[0])
            x, y = region.x + round(p.x) + rest[1], region.y + round(p.y) + rest[2]
            window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y, **held)
        elif what in ("down", "up"):
            button = next((b for b in rest if b in ("LEFT", "MIDDLE", "RIGHT")), "LEFT")
            window.event_simulate(type=button + "MOUSE", value="PRESS" if what == "down" else "RELEASE", x=x, y=y, **held)
        elif what == "tool":
            with c.temp_override(**here):
                bpy.ops.wm.tool_set_by_id(name=rest[0], space_type="IMAGE_EDITOR" if images else "VIEW_3D")
        elif what == "select":
            c.view_layer.objects[rest[0]].select_set(True)
        elif what == "run":
            module, name = rest[0].split(".")
            with c.temp_override(**here):
                getattr(getattr(bpy.ops, module), name)("INVOKE_DEFAULT", **(rest[1] if len(rest) > 1 else case.get("props") or {}))
        elif what == "stencil":
            c.tool_settings.image_paint.stencil_image = bpy.data.images.new("Mask", 64, 64)
            yield
            if images:
                low = flatten(area, region)
        elif what == "drag":
            c.tool_settings.workspace_tool_type = rest[0]
        elif what == "wheel":
            window.event_simulate(type="WHEELUPMOUSE" if rest[0] > 0 else "WHEELDOWNMOUSE", value="PRESS", x=x, y=y)
        elif what == "key":
            text = {"PERIOD": ".", "MINUS": "-"}.get(rest[0], str(WORDS.index(rest[0])) if rest[0] in WORDS else rest[0].lower() if len(rest[0]) == 1 else "")
            for value in ("PRESS", "RELEASE"):
                more = {"unicode": text} if text and value == "PRESS" and not held["ctrl"] and not held["alt"] else {}
                window.event_simulate(type=rest[0], value=value, x=x, y=y, **held, **more)
                yield
        yield
        yield
    after = look()
    return {"out": after, "changed": after != before}


WORDS = ("ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE")


def main():
    case, answer = json.loads(sys.argv[-2]), Path(sys.argv[-1])
    bpy.context.preferences.view.show_splash = False
    bpy.context.preferences.view.smooth_view = 0
    doing = steps(case)

    def tick():
        try:
            next(doing)
            return 0.04
        except StopIteration as end:
            answer.write_text(json.dumps(end.value))
        except Exception:
            traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)

    bpy.app.timers.register(tick, first_interval=0.6)


if __name__ == "__main__":
    main()
