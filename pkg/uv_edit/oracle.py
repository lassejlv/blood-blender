# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator of the UV editor in the real Blender.

A case has a mesh with a UV map and the props of the operator, and also:

    rules    sync, sticky, uv_mode, island: the tool settings of the UV editor
    mode     which of verts, edges and faces edit mode selects
    select   verts, edges, faces; hide the same
    uv       verts, edges (corners) and faces selected in the UV editor
    valid    whether those count while the two selections are in sync
    pins (corners), seams, sharp (edges), active_face, history ([[kind, index], ..]), materials, matrix
    others   more objects in edit mode, each with all of the above but rules and mode
    space    cursor, pivot, tiles, grid, image ([width, height]), udims
            (the tiles after 1001 of an image with tiles) and the place of the active one, view (left, right, bottom, top)
    copy     what the UV editor has selected when uv.copy runs, before uv.paste runs on the rest
    region   the custom region: left, bottom, right, top
    images   material name: [width, height] of the image its texture node shows
    may_fail an error counts as cancelled
    view3d   run in the 3D view: view and perspective (matrices, row by row), through_camera
    camera   matrix, type, lens, ortho_scale, shift: the camera of the scene
    pivot3d, cursor3d   the pivot and the cursor of the 3D view
"""
import ctypes

import bmesh
import bpy
import numpy

import drivers
import items

KINDS = ("verts", "edges", "faces")
DOMAINS = ("point", "edge", "face")
# What the largest area of the start-up screen measures without a window.
PIXELS = (1578, 956)


def add(name, spec):
    me = items.make_mesh(spec["mesh"], name)
    ob = drivers.add_object(name, me)
    if "matrix" in spec:
        ob.matrix_world = drivers.matrix(spec["matrix"])
    for key, elems in zip(KINDS, (me.vertices, me.edges, me.polygons)):
        elems.foreach_set("select", [False] * len(elems))
        for i in spec.get("select", {}).get(key, ()):
            elems[i].select = True
        for i in spec.get("hide", {}).get(key, ()):
            elems[i].hide = True
    for i in spec.get("seams", ()):
        me.edges[i].use_seam = True
    for i in spec.get("sharp", ()):
        me.edges[i].use_edge_sharp = True
    for m in spec.get("materials", ()):
        me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m) if m else None)
    ob.select_set(True)
    return ob


def set_rules(rules, mode):
    t = bpy.context.scene.tool_settings
    t.use_uv_select_sync = rules.get("sync", True)
    t.uv_sticky_select_mode = rules.get("sticky", "SHARED_LOCATION")
    t.uv_select_mode = rules.get("uv_mode", "VERTEX")
    t.use_uv_select_island = rules.get("island", False)
    t.use_uv_custom_region = False
    # DNA_scene_types.h: `unwrapper` and `uvcalc_flag`, at bytes 99 and 100 of ToolSettings, are the
    # method and options of the last unwrap, which live unwrap takes. Those of the start-up file are
    # Angle Based and Fill Holes.
    (ctypes.c_uint8 * 2).from_address(t.as_pointer() + 99)[:] = (0, 5)
    t.mesh_select_mode = [k in mode for k in KINDS]


def loops_of(bm):
    return [l for f in bm.faces for l in f.loops]


def set_uv_state(bm, spec):
    """What lives only in edit mode."""
    for s in (bm.verts, bm.edges, bm.faces):
        s.ensure_lookup_table()
    loops = loops_of(bm)
    uv = spec.get("uv", {})
    for l in loops:
        l.uv_select_vert = l.uv_select_edge = False
    for f in bm.faces:
        f.uv_select = False
    for i in uv.get("verts", ()):
        loops[i].uv_select_vert = True
    for i in uv.get("edges", ()):
        loops[i].uv_select_edge = True
    for i in uv.get("faces", ()):
        bm.faces[i].uv_select = True
    bm.uv_select_sync_valid = spec.get("valid", False)
    layer = bm.loops.layers.uv.active
    for i in spec.get("pins", ()):
        loops[i][layer].pin_uv = True
    bm.select_history.clear()
    for key, i in spec.get("history", ()):
        bm.select_history.add(getattr(bm, key)[i])
    bm.faces.active = bm.faces[spec["active_face"]] if spec.get("active_face", -1) >= 0 else None


def state(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    seqs = [bm.verts, bm.edges, bm.faces]
    for s in seqs:
        s.index_update()
    kind = {bmesh.types.BMVert: 0, bmesh.types.BMEdge: 1, bmesh.types.BMFace: 2}
    layer = bm.loops.layers.uv.active
    loops = loops_of(bm)
    return {
        "uv": [x for l in loops for x in l[layer].uv], "pin": [l[layer].pin_uv for l in loops],
        "select": [[e.select for e in s] for s in seqs], "hide": [[e.hide for e in s] for s in seqs],
        "own": [[l.uv_select_vert for l in loops], [l.uv_select_edge for l in loops], [f.uv_select for f in bm.faces]],
        "valid": bm.uv_select_sync_valid,
        "seam": [e.seam for e in bm.edges], "sharp": [not e.smooth for e in bm.edges],
        "history": [x for e in bm.select_history for x in (kind[type(e)], e.index)],
        "active": [bm.faces.active.index if bm.faces.active else -1],
    }


def make_image(size):
    return bpy.data.images.new("shown", size[0], size[1])


def set_images(case):
    for name, size in case.get("images", {}).items():
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        node = m.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = make_image(size)
        m.node_tree.nodes.active = node


def set_camera(case):
    spec = case["camera"]
    data = bpy.data.cameras.new("camera")
    data.type, data.lens, data.ortho_scale = spec["type"], spec["lens"], spec["ortho_scale"]
    data.shift_x, data.shift_y = spec["shift"]
    ob = drivers.add_object("camera", data)
    ob.matrix_world = drivers.matrix(spec["matrix"])
    bpy.context.scene.camera = ob
    return ob


def set_view3d(case, camera):
    spec = case["view3d"]
    s, r = bpy.context.space_data, bpy.context.region_data
    assert (bpy.context.region.width, bpy.context.region.height) == PIXELS
    s.camera = camera
    r.view_perspective = "CAMERA" if spec["through_camera"] else "PERSP"
    # Blender works these out when it draws. DNA_view3d_types.h: RegionView3D starts with winmat,
    # viewmat, viewinv and persmat, 16 numbers each, column by column.
    numbers = (ctypes.c_float * 64).from_address(r.as_pointer())
    columns = lambda m: [m[row * 4 + column] for column in range(4) for row in range(4)]
    numbers[16:32] = columns(spec["view"])
    numbers[48:64] = columns(spec["perspective"])


def set_space(case):
    """The UV editor of the context, set up as the case says."""
    s, region = bpy.context.space_data, bpy.context.region
    spec = case.get("space", {})
    s.image = make_image(spec["image"]) if "image" in spec else None
    if "udims" in spec:
        s.image = bpy.data.images.new("shown", 64, 64, tiled=True)
        for number in spec["udims"]:
            s.image.tiles.new(number)
        s.image.tiles.active_index = spec["active"]
    s.cursor_location = spec.get("cursor", (0, 0))
    s.pivot_point = spec.get("pivot", "BOUNDING_BOX_CENTER")
    s.uv_editor.tile_grid_shape = spec.get("tiles", (1, 1))
    s.uv_editor.custom_grid_subdivisions = spec.get("grid", (10, 10))
    s.uv_editor.use_live_unwrap = spec.get("live", False)
    assert (region.width, region.height) == PIXELS
    if "view" in spec:
        # Blender works the view out when it draws. DNA_view2d_types.h: View2D starts with the boxes
        # tot, cur, vert, hor and mask, 16 bytes each: xmin, xmax, ymin, ymax.
        at = region.view2d.as_pointer()
        (ctypes.c_float * 4).from_address(at + 16)[:] = spec["view"]
        (ctypes.c_int * 4).from_address(at + 64)[:] = (0, PIXELS[0] - 1, 0, PIXELS[1] - 1)
    return s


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


EVENT = (ctypes.c_uint64 * 64)()


def outside(case):
    """What an operator can change beside the meshes."""
    t = bpy.context.scene.tool_settings
    # DNA_scene_types.h: ToolSettings has uv_custom_region at byte 104: xmin, xmax, ymin, ymax.
    region = list((ctypes.c_float * 4).from_address(t.as_pointer() + 104)) if t.use_uv_custom_region else [0, 0, 0, 0]
    return {"uv mode": [("VERTEX", "EDGE", "FACE").index(t.uv_select_mode)], "mode": list(t.mesh_select_mode), "region": region}


def changed(specs, before, after):
    """Whether more happened than working out the UV editor's own selection from that of the mesh."""
    skip = lambda s, spec: {k: v for k, v in s.items() if k not in ("own", "valid") or "uv" in spec}
    return any(skip(a, spec) != skip(b, spec) for spec, a, b in zip(specs, before, after))


def tidy(text):
    """The lines of a file without the one that says who wrote it, colours numbered as they come up."""
    lines = [l for l in text.split("\n") if not l.startswith(("<desc>", "%%Creator"))]
    used = list(dict.fromkeys(l for l in lines if l.startswith("COLOR_")))
    if not used:
        return lines
    starts = [i for i, l in enumerate(lines) if l.startswith("/COLOR_")]
    first, size = starts[0], 6
    blocks = {lines[i][1:].split(" ")[0]: lines[i:i + size] for i in starts}
    middle = [l.replace(name, "COLOR_%d" % k) for k, name in enumerate(used) for l in blocks[name]]
    rest = [("COLOR_%d" % used.index(l)) if l in used else l for l in lines[first + size * len(starts):]]
    return lines[:first] + middle + rest


def export(case, w):
    """uv.export_layout, and what is in the files."""
    import gpu
    import os
    import tempfile
    ob = add("subject", case)
    bpy.context.view_layer.objects.active = ob
    for name, color in case.get("colors", {}).items():
        bpy.data.materials[name].diffuse_color = color
    bpy.context.view_layer.update()
    if case["props"]["mode"] == "PNG":
        gpu.init()
    out = {}
    with tempfile.TemporaryDirectory() as folder:
        props = {**case["props"], "filepath": os.path.join(folder, case["props"]["filepath"])}
        assert bpy.ops.uv.export_layout("EXEC_DEFAULT", **props) == {"FINISHED"}
        names = sorted(os.listdir(folder))
        out["files"] = items.text(names)
        for name in names:
            path = os.path.join(folder, name)
            if name.lower().endswith(".png"):
                # Colours times their alpha, as they were drawn: without it, one step of the 256 is many
                # where little is covered.
                im = bpy.data.images.load(path)
                im.colorspace_settings.name = "Non-Color"
                im.alpha_mode = "CHANNEL_PACKED"
                p = numpy.empty(im.size[0] * im.size[1] * 4, numpy.float32)
                im.pixels.foreach_get(p)
                p = p.reshape(-1, 4)
                p[:, :3] *= p[:, 3:]
                out["picture " + name] = items.image(p, im.size[0], im.size[1], 4, w)
            else:
                with open(path, encoding="utf-8") as f:
                    out["file " + name] = items.text(tidy(f.read()))
    return {"out": out, "changed": bool(names)}


def run(case, w):
    specs = [case, *case.get("others", ())]
    obs = [add("subject" if i == 0 else "other %d" % i, s) for i, s in enumerate(specs)]
    bpy.context.view_layer.objects.active = obs[0]
    set_rules(case.get("rules", {}), case.get("mode", ("verts",)))
    set_images(case)
    camera = set_camera(case) if "camera" in case else None
    settings = bpy.context.scene.tool_settings
    settings.transform_pivot_point = case.get("pivot3d", "MEDIAN_POINT")
    bpy.context.scene.cursor.location = case.get("cursor3d", (0, 0, 0))
    bpy.context.view_layer.update()
    module, name = case["feature"].split(".")[1:]
    props = {k: set(v) if isinstance(v, list) and (not v or isinstance(v[0], str)) else v for k, v in case.get("props", {}).items()}
    if "path" in props:
        props["path"] = [{"name": "", **p} for p in props["path"]]
    if module == "transform" and isinstance(props["value"], list):
        props["value"] = [*props["value"], 1 if name == "resize" else 0]
    # The areas come out the same size when the editor was changed once.
    drivers.window_override("UV")
    with drivers.window_override("UV" if "space" in case else "VIEW_3D"):
        bpy.ops.object.mode_set(mode="EDIT")
        for ob, spec in zip(obs, specs):
            set_uv_state(bmesh.from_edit_mesh(ob.data), spec)
        space = set_space(case) if "space" in case else None
        if "copy" in case:
            set_uv_state(bmesh.from_edit_mesh(obs[0].data), {**case, "uv": case["copy"]})
            assert bpy.ops.uv.copy() == {"FINISHED"}
            set_uv_state(bmesh.from_edit_mesh(obs[0].data), case)
            name = "paste"
        before = [state(ob) for ob in obs], outside(case), tuple(space.cursor_location) if space else None
    call = getattr(getattr(bpy.ops, module), name)
    if "view3d" in case:
        with drivers.window_override("VIEW_3D"):
            set_view3d(case, camera)
            result = call("EXEC_DEFAULT", **props)
        cursor = None
    elif space:
        with drivers.window_override("UV"):
            if name == "select_circle":
                # Without a gesture it crashes. Invoked, it runs once where the mouse is.
                put_mouse(props.pop("x"), props.pop("y"))
                assert call("INVOKE_DEFAULT", **props) == {"RUNNING_MODAL"}
                result = {"FINISHED"} if props["mode"] == "SET" or changed(specs, before[0], [state(ob) for ob in obs]) else {"CANCELLED"}
            else:
                result = call("EXEC_DEFAULT", **props)
            cursor = tuple(space.cursor_location)
    else:
        # Without a region the operators that take a place look everywhere for what is nearest.
        try:
            result = call("EXEC_DEFAULT", **props)
        except RuntimeError:
            if not case.get("may_fail"):
                raise
            result = {"CANCELLED"}
        cursor = None
    if "FINISHED" not in result and not case.get("may_cancel"):
        raise RuntimeError("the operator answered %s" % sorted(result))
    after = [state(ob) for ob in obs], outside(case), cursor
    out = {"uv mode": items.values(after[1]["uv mode"], w), "region": items.values(after[1]["region"], w)}
    if name != "select_circle":
        out["finished"] = items.values(["FINISHED" in result], w)
    if space:
        out["cursor"] = items.values(cursor, w, 2)
    sync = case.get("rules", {}).get("sync", True)
    for ob, spec, s in zip(obs, specs, after[0]):
        for i, k in enumerate(KINDS):
            for flag in ("select", "hide"):
                out["%s %s %s" % (ob.name, flag, k)] = items.values(s[flag][i], w)
        # In sync the UV editor's own flags are only kept while they count. An operator that is
        # cancelled may have worked them out from the 3D view on the way: that says nothing new.
        own = not sync or (s["valid"] and ("FINISHED" in result or spec.get("valid", False)))
        for i, k in enumerate(("corners", "corner edges", "uv faces")):
            out["%s %s" % (ob.name, k)] = items.values(s["own"][i] if own else [0] * len(s["own"][i]), w)
        out[ob.name + " uv"] = items.values(s["uv"], w, 2)
        for key in ("pin", "seam", "sharp"):
            out["%s %s" % (ob.name, key)] = items.values(s[key], w)
        out[ob.name + " history"] = items.values(s["history"], w, 2)
        out[ob.name + " active face"] = items.values(s["active"], w)
    bpy.ops.object.mode_set(mode="OBJECT")
    return {"out": out, "changed": before != after}
