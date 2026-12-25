# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs the operators of the node editor in a real Blender with a window, on a screen that only exists in memory.

Where nodes are, and with that what a box or a cut touches, is only known once a window has drawn them. So one
Blender with a window is started, and it answers one case after the other. A case holds:

    tree       geometry (as it is without), shader, world or compositor
    nodes      {"t": type, "n": name, "at": [x, y], "s": selected, "p": frame, "set": {property: value}, "in": {socket: value},
                "group": a name in groups, "hide", "mute", "w", "label", "color", "closed", "hidden": [sockets]}
    links      [from, socket, to, socket, muted]
    items      in a node, {list: [[type, name, structure type]]} instead of the items it starts with
    pairs      the two ends of a zone
    active     a node
    interface  ["INPUT" or "OUTPUT", name, socket type, panel, {property: value}] or ["PANEL", name, panel, closed]
    item       the active item of the interface
    groups     {name: a tree with nodes, links and interface}
    enter      group nodes that are entered, from the outside in
    before     [operator, properties] that run first; "at" in the properties is a place among the nodes
    props      the properties of the operator. "at", "box", "circle" and "path" instead of them are places among the nodes.
    offset     nodes slide to the left when one goes into a link
    strips     what the video sequence editor holds: a colour strip, one with a MODIFIER, an effect with that many inputs, or NONE active
    assets     the groups that are marked as assets
    invoke     where the mouse is for an operator that does not care, but only runs from the window
    confirm    a click after the operator ran
    size       of a picture that is rendered first, for what looks at the image of a viewer
    calls      what this program's operator takes instead of the way of the mouse
    mods       keys that are held while the mouse is dragged
    type       what is typed into the menu that an operator opens, before the return key
    menu       whether the end of a drag opens a menu, which is closed again
    events     what is done with mouse and keyboard: ["move", place], ["click", place, [keys that are held]],
               ["drag", [places], "LEFT" or "RIGHT", [keys that are held]], ["key", name, [keys that are held]]
    drag       places for an operator that follows the mouse: the button goes down at the first and up at the last
    mouse      a place for an operator that only looks at where the mouse is
    make       {"objects" or another list of bpy.data: [names]} that are there as well. "PKG/" in a directory is the folder of the packages.
    none       the object has no modifier or material
"""
import atexit
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

import bpy

RUNNING = {}
SIZE = (1600, 900)


def run(case, writer):
    try:
        return ask(case, writer)
    except RuntimeError as e:
        if "no answer" not in str(e):
            raise
        # Blender itself crashes now and then when it draws a tree that was just thrown away. A new one gets the same question.
        return ask(case, writer)


def ask(case, writer):
    import items
    if not RUNNING:
        folder = tempfile.mkdtemp()
        command = [bpy.app.binary_path, "--factory-startup", "--enable-event-simulate", "-t", "2", "-P", str(Path(__file__).resolve()), "--", folder, str(os.getpid())]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24 -dpi 96", *command]
        RUNNING["folder"] = Path(folder)
        RUNNING["log"] = open(Path(folder) / "log", "wb")
        RUNNING["child"] = subprocess.Popen(command, env={**os.environ, "XDG_RUNTIME_DIR": folder, "TMPDIR": folder}, stdout=RUNNING["log"], stderr=subprocess.STDOUT)
        atexit.register(lambda: (RUNNING["folder"] / "stop").write_text(""))
        RUNNING["n"] = 0
    RUNNING["n"] += 1
    name = "%d" % RUNNING["n"]
    question, answer = RUNNING["folder"] / (name + ".q"), RUNNING["folder"] / (name + ".a")
    question.with_suffix(".tmp").write_text(json.dumps(case))
    question.with_suffix(".tmp").rename(question)
    until = time.time() + 60
    while not answer.exists():
        if time.time() > until or RUNNING["child"].poll() is not None:
            log = (RUNNING["folder"] / "log").read_text(errors="replace")[-700:]
            RUNNING["child"].kill()
            RUNNING.clear()
            raise RuntimeError("no answer: " + log)
        time.sleep(0.02)
    got = json.loads(answer.read_text())
    if "error" in got:
        raise RuntimeError(got["error"])
    out = {}
    for key, v in got["out"].items():
        out[key] = items.text(v) if isinstance(v[0], str) else items.values(v, writer)
    return {"out": out, "changed": got["changed"]}


# What runs in the Blender with the window.

TREES = {"geometry": "GeometryNodeTree", "shader": "ShaderNodeTree", "world": "ShaderNodeTree", "compositor": "CompositorNodeTree", "texture": "TextureNodeTree"}
GROUPS = {"GeometryNodeTree": "GeometryNodeGroup", "ShaderNodeTree": "ShaderNodeGroup", "CompositorNodeTree": "CompositorNodeGroup", "TextureNodeTree": "TextureNodeGroup"}


def socket(side, name):
    found = [s for s in side if s.identifier == name] or [s for s in side if s.name == name and s.enabled]
    if not found:
        raise KeyError("no socket " + name)
    return found[0]


def build(tree, spec):
    panels = {}
    for i in spec.get("interface", ()):
        if i[0] == "PANEL":
            panels[i[1]] = tree.interface.new_panel(i[1], default_closed=bool(i[3]) if len(i) > 3 else False)
            if len(i) > 2 and i[2]:
                tree.interface.move_to_parent(panels[i[1]], panels[i[2]], 99)
        else:
            s = tree.interface.new_socket(i[1], in_out=i[0], socket_type=i[2], parent=panels.get(i[3]) if len(i) > 3 else None)
            for k, v in (i[4] if len(i) > 4 else {}).items():
                setattr(s, k, v)
    if "item" in spec:
        tree.interface.active = next(i for i in tree.interface.items_tree if i.name == spec["item"])
    for n in spec.get("nodes", ()):
        node = tree.nodes.new(GROUPS[tree.bl_idname] if "group" in n else n["t"])
        if "group" in n:
            node.node_tree = bpy.data.node_groups[n["group"]]
        node.name = n.get("n", node.name)
        for key, items in n.get("items", {}).items():
            getattr(node, key).clear()
            for i in items:
                made = getattr(node, key).new(*i[:2])
                if len(i) > 2:
                    made.structure_type = i[2]
        for k, v in n.get("set", {}).items():
            setattr(node, k, v)
        node.location = n.get("at", (0, 0))
        node.select = bool(n.get("s"))
        for key, k in (("hide", "hide"), ("mute", "mute"), ("w", "width"), ("h", "height"), ("label", "label"), ("options", "show_options"), ("preview", "show_preview")):
            if key in n:
                setattr(node, k, n[key])
        if "color" in n:
            node.use_custom_color, node.color = True, n["color"]
        for k, v in n.get("in", {}).items():
            socket(node.inputs, k).default_value = v
        for k in n.get("hidden", ()):
            s = [s for s in [*node.inputs, *node.outputs] if s.identifier == k]
            s[0].hide = True
    for a, b in spec.get("pairs", ()):
        tree.nodes[a].pair_with_output(tree.nodes[b])
    for n in spec.get("nodes", ()):
        if "p" in n:
            at = tree.nodes[n["n"]].location_absolute[:]
            tree.nodes[n["n"]].parent = tree.nodes[n["p"]]
            tree.nodes[n["n"]].location_absolute = at
    for l in spec.get("links", ()):
        a, b = tree.nodes[l[0]], tree.nodes[l[2]]
        link = tree.links.new(socket(a.outputs, l[1]), socket(b.inputs, l[3]), verify_limits=True)
        link.is_muted = len(l) > 4 and bool(l[4])
    if "active" in spec:
        tree.nodes.active = tree.nodes[spec["active"]]
    else:
        tree.nodes.active = None


def number(v):
    return [float(x) for x in v] if hasattr(v, "__len__") else [float(v)]


def look(tree, feature):
    """A tree in words and numbers."""
    if feature.endswith("add_reroute"):
        # Blender takes the sockets in the order of a map of pointers, so which reroute gets which name is chance.
        for i, n in enumerate(sorted((n for n in tree.nodes if n.name.startswith("Reroute")), key=lambda n: (round(n.location_absolute.y), round(n.location_absolute.x)))):
            n.name = "Cut %d" % i
    # The same goes for the place of a new link among those of one input.
    ranked = not feature.endswith(("group_insert", "group_make"))
    names, places, values, links = [], [], [], []
    for n in sorted(tree.nodes, key=lambda n: n.name):
        flags = "".join(c for c, on in zip("SAMHOPC", (n.select, tree.nodes.active == n, n.mute, n.hide, n.show_options, n.show_preview, n.use_custom_color)) if on)
        names.append("%s | %s | %s | %s | %s" % (n.name, n.bl_idname, n.label, n.parent.name if n.parent else "", flags))
        for key in ("node_tree", "image", "material"):
            if getattr(n, key, None):
                names.append("  %s = %s" % (key, getattr(n, key).name))
        if getattr(n, "ui_shortcut", 0):
            names.append("  shortcut %d" % n.ui_shortcut)
        if hasattr(n, "bake_items"):
            names.append("  item %d of %d" % (n.active_index, len(n.bake_items)))
        if feature.endswith("sockets_sync"):
            names += ["  %s: %s %s %s" % (key, i.name, i.socket_type, i.structure_type) for key in ("bundle_items", "input_items", "output_items", "list_items") for i in getattr(n, key, ())]
        if getattr(n, "paired_output", None):
            names.append("  paired with " + n.paired_output.name)
        if n.bl_idname in ("ShaderNodeRGB", "CompositorNodeRGB"):
            values += number(n.outputs[0].default_value)
        if n.bl_idname == "FunctionNodeInputColor":
            values += number(n.value)
        # A frame that fits its nodes has the size the window gave it.
        x, y = n.location_absolute
        if feature.endswith(("add_image", "add_import_node")) and n.select and tree.nodes.active != n:
            # These slide below the first one, by heights that are only known once they are drawn. How far they get depends on how fast that is.
            y = 0
        places += [x, y, n.width]
        if n.use_custom_color:
            places += [*n.color]
        for side, ss in (("in", n.inputs), ("out", n.outputs)):
            for s in ss:
                if not s.enabled:
                    continue
                names.append("  %s %s %s%s%s" % (side, s.name, s.type, " hidden" if s.hide else "", " marked" if s.select else ""))
                if side == "in" and s.type in ("OBJECT", "COLLECTION", "IMAGE", "MATERIAL") and s.default_value:
                    names.append("    = " + s.default_value.name)
                if side == "in" and s.type == "STRING" and s.default_value:
                    names.append("    = " + s.default_value)
                if side == "in" and s.type in ("VALUE", "INT", "BOOLEAN", "VECTOR", "RGBA", "ROTATION") and not s.is_linked:
                    values += number(s.default_value)
    for l in tree.links:
        same = sorted(x.multi_input_sort_id for x in tree.links if x.to_socket == l.to_socket)
        links.append("%s.%s > %s.%s%s%s" % (l.from_node.name, l.from_socket.name + "#%d" % list(l.from_node.outputs).index(l.from_socket), l.to_node.name, l.to_socket.name + "#%d" % list(l.to_node.inputs).index(l.to_socket),
                                            " %d" % same.index(l.multi_input_sort_id) if len(same) > 1 and ranked else "", " muted" if l.is_muted else ""))
    face = []
    for i in tree.interface.items_tree:
        face.append("%s %s %s in %s%s" % (i.item_type if i.item_type == "PANEL" else i.in_out, i.name, "" if i.item_type == "PANEL" else i.socket_type, i.parent.name if i.parent and i.parent.index >= 0 else "",
                                          " active" if tree.interface.active == i else ""))
    return {"default width": [float(tree.default_group_node_width)], "nodes": names, "places": places, "values": values, "links": sorted(links), "interface": face}


def has_viewer(case):
    return "viewer" in case["feature"] or any(n.get("t") == "GeometryNodeViewer" for n in case.get("nodes", ()))


def everything(space, region, case):
    out = {}
    trees = [("", space.node_tree)] if space.node_tree else []
    trees += [(g.name + " ", g) for g in sorted(bpy.data.node_groups, key=lambda g: g.name) if g != space.node_tree]
    if space.node_tree and space.node_tree in list(bpy.data.node_groups):
        trees[0] = (space.node_tree.name + " ", space.node_tree)
    for prefix, t in trees:
        if t.name == "scratch":
            continue
        for k, v in look(t, case["feature"]).items():
            if v:
                out[prefix + k] = v
    out["path"] = [p.node_tree.name for p in space.path] if case["tree"] not in ("shader", "world") else ["%d" % len(space.path)]
    if case["feature"].endswith(("view_all", "view_selected", "same_type_step")):
        (x0, y0), (x1, y1) = region.view2d.region_to_view(0, 0), region.view2d.region_to_view(region.width, region.height)
        out["view"] = [(x0 + x1) / 2, (y0 + y1) / 2, region.width / (x1 - x0)]
    if "strips" in case:
        out["strips"] = []
        for x in bpy.context.scene.sequence_editor.strips_all:
            out["strips"].append(getattr(getattr(x, "node_group", None), "name", ""))
            for m in x.modifiers:
                out["strips"].append("  %s %s%s" % (m.name, getattr(getattr(m, "node_group", None), "name", ""), " active" if m.is_active else ""))
    if "backimage" in case["feature"]:
        out["backdrop"] = [space.backdrop_zoom, *space.backdrop_offset]
    if "viewer_border" in case["feature"]:
        out["viewer region"] = ["on" if space.node_tree.use_viewer_border else "off"]
    if has_viewer(case) and case["tree"] == "geometry":
        # It takes the path over the next time it is drawn.
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
        sheet = next(a for a in bpy.context.window_manager.windows[0].screen.areas if a.type == "SPREADSHEET")
        path = [p.ui_name for p in sheet.spaces.active.viewer_path.path if p.type in ("GROUP_NODE", "VIEWER_NODE")]
        if path:
            out["viewer"] = path
    if case.get("objects"):
        out["modifiers"] = ["%s %s %s" % (m.name, m.type, m.node_group.name if m.type == "NODES" and m.node_group else "") for m in bpy.context.object.modifiers] or ["none"]
    return out


def steps(case):
    context = bpy.context
    window = context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    case.setdefault("tree", "geometry")
    kind = TREES[case["tree"]]
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for g in list(bpy.data.node_groups):
        bpy.data.node_groups.remove(g)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for m in [*bpy.data.images, *bpy.data.collections, *bpy.data.masks]:
        bpy.data.batch_remove([m])
    for key, names in case.get("make", {}).items():
        for name in names:
            {"objects": lambda: bpy.data.objects.new(name, None), "images": lambda: bpy.data.images.new(name, 4, 4)}.get(key, lambda: getattr(bpy.data, key).new(name))()
    ob = bpy.data.objects.new("Cube", bpy.data.meshes.new("Cube"))
    context.scene.collection.objects.link(ob)
    window.view_layer.objects.active = ob
    ob.select_set(True)
    area.type = "NODE_EDITOR"
    area.ui_type = kind
    space = area.spaces.active
    space.pin = False
    space.node_tree = None if kind == "CompositorNodeTree" else space.node_tree
    if has_viewer(case):
        # Which viewer is shown can only be asked of a spreadsheet.
        sheet = min((a for a in window.screen.areas if a.type in ("SPREADSHEET", "DOPESHEET_EDITOR", "TIMELINE")), key=lambda a: a.type != "SPREADSHEET")
        sheet.type = "SPREADSHEET"
        sheet.spaces.active.object_eval_state = "EVALUATED"
    region = next(r for r in area.regions if r.type == "WINDOW")
    space.show_region_ui = space.show_region_toolbar = False
    here = {"window": window, "area": area, "region": region}
    for name, spec in case.get("groups", {}).items():
        build(bpy.data.node_groups.new(name, kind), spec)
    for name in case.get("assets", ()):
        bpy.data.node_groups[name].asset_mark()
    tree = None
    if case["tree"] == "geometry":
        space.node_tree_sub_type = case.get("sub", "MODIFIER")
        if not case.get("none"):
            tree = bpy.data.node_groups.new("Tree", kind)
            ob.modifiers.new("GeometryNodes", "NODES").node_group = tree
    elif case["tree"] == "shader":
        space.shader_type = "OBJECT"
        if not case.get("none"):
            ob.data.materials.append(bpy.data.materials.new("Material"))
            tree = ob.data.materials[0].node_tree
    elif case["tree"] == "world":
        space.shader_type = "WORLD"
        tree = context.scene.world.node_tree
    elif case["tree"] == "texture":
        # The textures of brushes lead to a tree too, but nothing of the scene does.
        tree = bpy.data.node_groups.new("Tree", kind)
        space.pin, space.node_tree = True, tree
    elif not case.get("none"):
        tree = bpy.data.node_groups.new("Tree", kind)
        context.scene.compositing_node_group = tree
    if tree:
        tree.nodes.clear()
        build(tree, case)
    yield
    if tree and case["tree"] == "compositor":
        space.node_tree = tree
    space.insert_offset_direction = "LEFT" if "offset" in case else "RIGHT"
    if "gltf" in case["feature"]:
        context.preferences.addons["io_scene_gltf2"].preferences.settings_node_ui = True
    if "strips" in case:
        scene, what = context.scene, case["strips"]
        window.workspace.sequencer_scene = scene
        scene.sequence_editor_clear()
        ed = scene.sequence_editor_create()
        on = ed.strips.new_effect("Color", "COLOR", 1, 1, length=20)
        if what.startswith("EFFECT"):
            inputs = [on, ed.strips.new_effect("Color", "COLOR", 2, 1, length=20)] if what == "EFFECT2" else [on]
            on = ed.strips.new_effect("Compositor", "COMPOSITOR", 3, 1, length=20, **dict(zip(("input1", "input2"), inputs if what != "EFFECT0" else [])))
        if what == "MODIFIER":
            on.modifiers.new("Compositor", "COMPOSITOR").node_group = tree
        ed.active_strip = None if what == "NONE" else on
    if "size" in case:
        # Viewers have something to show once a render went through them.
        eye = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
        context.scene.collection.objects.link(eye)
        context.scene.camera = eye
        r = context.scene.render
        r.engine, r.resolution_x, r.resolution_y = "BLENDER_WORKBENCH", *case["size"]
        space.show_backdrop = True
        space.backdrop_zoom, space.backdrop_offset = 1.0, (0, 0)
        bpy.ops.render.render()
        for _ in range(10):
            yield
    with context.temp_override(**here):
        for name in case.get("enter", ()):
            t = space.edit_tree
            space.path.append(t.nodes[name].node_tree, node=t.nodes[name])
        bpy.ops.view2d.reset()
        space.cursor_location = case.get("cursor", (0, 0))
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
    for name, props in case.get("before", ()):
        module, func = name.split(".")
        if "at" in props:
            props["location"] = region.view2d.view_to_region(*props.pop("at"), clip=False)
        with context.temp_override(**here):
            getattr(getattr(bpy.ops, module), func)(**props)
            # The editor notes what it shows of a tree when it is drawn.
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
    with context.temp_override(**here):
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        before = everything(space, region, case)
    to = lambda x, y: region.view2d.view_to_region(x, y, clip=False)
    props = dict(case.get("props", {}))
    if "at" in case:
        props["location"] = to(*case["at"])
    if "box" in case:
        (props["xmin"], props["ymin"]), (props["xmax"], props["ymax"]) = to(*case["box"][:2]), to(*case["box"][2:])
    if "circle" in case:
        props["x"], props["y"] = to(*case["circle"][:2])
        props["radius"] = case["circle"][2]
    if props.get("directory", "").startswith("PKG/"):
        props["directory"] = str(Path(__file__).resolve().parents[1]) + props["directory"][3:]
    if "path" in case:
        props["path"] = [{"name": "", "loc": to(*p), "time": 0.0} for p in case["path"]]
    # Drawing sets the cursor to where the mouse is.
    space.cursor_location = case.get("cursor", (0, 0))
    if "events" not in case:
        module, name = case["feature"][3:].split(".")
        operator = getattr(getattr(bpy.ops, module), name)
    if "events" in case:
        answer = {"FINISHED"}
        with context.temp_override(**here):
            tool = case["feature"][5:] if case["feature"].startswith("tool.") else "builtin.select_box"
            bpy.ops.wm.tool_set_by_id(name=tool, space_type="NODE_EDITOR")
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        # The keys of a tool count from the next event after it was set.
        for _ in range(5):
            yield
        last = [region.x + 5, region.y + 5]

        def send(kind, value, mods=(), **more):
            window.event_simulate(type=kind, value=value, x=last[0], y=last[1], **{m: True for m in mods}, **more)

        def move(p, mods=()):
            x, y = to(*p)
            last[:] = [region.x + x, region.y + y]
            send("MOUSEMOVE", "NOTHING", mods)
        def play():
            for what, *e in case["events"]:
                if what == "move":
                    move(e[0])
                    yield
                elif what == "drag":
                    button, mods = (e[1] if len(e) > 1 else "LEFT") + "MOUSE", e[2] if len(e) > 2 else ()
                    move(e[0][0], mods)
                    yield
                    yield
                    send(button, "PRESS", mods)
                    yield
                    for a, b in zip(e[0], e[0][1:]):
                        for k in range(1, 7):
                            move([a[0] + (b[0] - a[0]) * k / 6, a[1] + (b[1] - a[1]) * k / 6], mods)
                            yield
                    yield
                    send(button, "RELEASE", mods)
                    yield
                elif what == "click":
                    mods = e[1] if len(e) > 1 else ()
                    move(e[0], mods)
                    yield
                    yield
                    send("LEFTMOUSE", "PRESS", mods)
                    yield
                    send("LEFTMOUSE", "RELEASE", mods)
                    yield
                    # Two clicks in a row are a double click.
                    until = time.time() + 0.5
                    while time.time() < until:
                        yield
                elif what == "wait":
                    until = time.time() + e[0]
                    while time.time() < until:
                        yield
                elif what == "key":
                    mods = e[1] if len(e) > 1 else ()
                    letter = {"unicode": e[0].lower()} if len(e[0]) == 1 and not mods else {}
                    send(e[0], "PRESS", mods, **letter)
                    yield
                    send(e[0], "RELEASE", mods)
                    yield
                    # A held key that is not let go would count for the next events, even for those of the next case.
                    for m in mods:
                        send("LEFT_" + m.upper(), "RELEASE")
                        yield
                yield
                yield

        yield from play()
        # A tool that was only just chosen can miss a drag. A drag that does nothing does nothing again.
        for _ in range(3 if case["feature"].startswith("tool.") else 0):
            with context.temp_override(**here):
                still = everything(space, region, case) == before
            if not still:
                break
            yield from play()
    elif "drag" in case:
        points = [(region.x + x, region.y + y) for x, y in (to(*p) for p in case["drag"])]
        mods = {k: True for k in case.get("mods", ())}
        event = lambda kind, value, p, **more: window.event_simulate(type=kind, value=value, x=p[0], y=p[1], **more)
        event("MOUSEMOVE", "NOTHING", points[0])
        yield
        yield
        with context.temp_override(**here):
            answer = operator("INVOKE_DEFAULT", **props)
        yield
        if "type" in case:
            for letter in case["type"]:
                event(letter.upper() if letter.isalpha() else "SPACE" if letter == " " else "PERIOD", "PRESS", points[0], unicode=letter)
                yield
                yield
            event("RET", "PRESS", points[0])
            event("RET", "RELEASE", points[0])
            yield
        if "alt" in mods:
            event("LEFT_ALT", "PRESS", points[0], alt=True)
            yield
        for p in points[1:]:
            event("MOUSEMOVE", "NOTHING", p, **mods)
            yield
            event("MOUSEMOVE", "NOTHING", (p[0] + 1, p[1]), **mods)
            yield
            event("MOUSEMOVE", "NOTHING", p, **mods)
            yield
        if case.get("release", True):
            event("LEFTMOUSE", "RELEASE", points[-1], **mods)
        if "alt" in mods:
            event("LEFT_ALT", "RELEASE", points[-1])
        for _ in range(4 + int(case.get("wait", 0))):
            yield
        if case.get("menu"):
            event("ESC", "PRESS", points[-1])
            event("ESC", "RELEASE", points[-1])
            yield
            yield
    elif "mouse" in case or "invoke" in case:
        x, y = to(*(case.get("mouse") or case["invoke"]))
        window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=region.x + x, y=region.y + y)
        yield
        yield
        with context.temp_override(**here):
            answer = operator("INVOKE_DEFAULT", **props)
        if case.get("confirm"):
            # The new node hangs at the mouse until a click.
            yield
            for value in ("PRESS", "RELEASE"):
                window.event_simulate(type="LEFTMOUSE", value=value, x=region.x + x, y=region.y + y)
                yield
    else:
        with context.temp_override(**here):
            try:
                answer = operator("EXEC_DEFAULT", **props)
            except RuntimeError as e:
                if "poll()" in str(e):
                    raise
                answer = {"CANCELLED"}
    yield
    with context.temp_override(**here):
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        out = everything(space, region, case)
    changed = out != before
    # Where the view starts is not the same on both sides.
    if "view" in out and out["view"] == before["view"]:
        del out["view"]
    if not case.get("drag") and "events" not in case:
        # Some operators change the selection and still say that they did nothing.
        out["status"] = ["FINISHED" if changed else next(iter(answer - {"PASS_THROUGH"}), "CANCELLED")]
    return {"out": out, "changed": changed}


def main():
    folder, parent = Path(sys.argv[-2]), int(sys.argv[-1])
    bpy.context.preferences.view.show_splash = False
    bpy.context.preferences.view.smooth_view = 0
    # Without this Blender does not look at the property "linked" of node.duplicate.
    bpy.context.preferences.edit.use_duplicate_node_tree = True
    state = {"n": 1, "doing": None}

    def tick():
        answer = folder / ("%d.a" % state["n"])
        try:
            if state["doing"] is None:
                question = folder / ("%d.q" % state["n"])
                if (folder / "stop").exists() or not os.path.exists("/proc/%d" % parent):
                    os._exit(0)
                if not question.exists():
                    return 0.03
                state["doing"] = steps(json.loads(question.read_text()))
            next(state["doing"])
            return 0.02
        except StopIteration as end:
            got = end.value
        except Exception as e:
            traceback.print_exc()
            got = {"error": "%s: %s" % (type(e).__name__, str(e).strip())}
        answer.with_suffix(".tmp").write_text(json.dumps(got))
        answer.with_suffix(".tmp").rename(answer)
        state["doing"], state["n"] = None, state["n"] + 1
        return 0.02

    bpy.app.timers.register(tick, first_interval=0.5)


if __name__ == "__main__":
    main()
