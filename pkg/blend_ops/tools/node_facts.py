# SPDX-License-Identifier: GPL-3.0-or-later
"""Every node tree of the open file as Blender sees it, as JSON: blender -b FILE -P node_facts.py -- OUT.json"""
import json
import os
import re
import sys

import bpy

TABLE = {}
for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "node_table.blood")):
    parts = line.rstrip("\n").split("\t")
    if len(parts) > 3:
        TABLE[parts[0]] = [p.split(";", 2) for p in parts[4:] if p]


def plain(v):
    if isinstance(v, bpy.types.ID):
        return v.name
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, bpy.types.Node):
        return v.name
    if isinstance(v, set):
        return sorted(v)
    if hasattr(v, "to_euler"):
        v = v.to_euler() if len(v) == 4 else v
    return [plain(x) for x in v]


def ramp(r):
    return {"elements": [{"position": e.position, "color": list(e.color)} for e in r.elements], "interpolation": r.interpolation, "hue_interpolation": r.hue_interpolation, "color_mode": r.color_mode}


def mapping(m):
    return {**{k: getattr(m, k) for k in ("tone", "use_clip", "clip_min_x", "clip_min_y", "clip_max_x", "clip_max_y", "extend")}, "black_level": list(m.black_level), "white_level": list(m.white_level),
            "curves": [{"points": [{"location": list(p.location), "handle_type": p.handle_type} for p in c.points]} for c in m.curves]}


def setting(owner, name, how):
    v = getattr(owner, name)
    if how == "ramp":
        return ramp(v)
    if how == "curve":
        return mapping(v)
    if how.startswith("items"):
        each = [l.split("@")[0] for l in how.split(" ")[3].split("~")]
        return [{k: plain(getattr(i, k)) for k in each if hasattr(i, k)} for i in v]
    return plain(v)


def value(s):
    if not hasattr(s, "default_value") or s.type in ("SHADER", "GEOMETRY", "CUSTOM", "MATRIX", "BUNDLE", "CLOSURE"):
        return None
    return plain(s.default_value)


def tree(t):
    nodes = {}
    for n in t.nodes:
        got = {}
        for name, _, how in TABLE.get(n.bl_idname, ()):
            if not how.startswith("menu ") and hasattr(n, name):
                got[name] = setting(n, name, how)
            elif name == "enum_items":
                got[name] = setting(n.enum_definition, name, how)
        side = lambda ss: [{"identifier": s.identifier, "name": s.name, "type": s.type, "hide": s.hide, "enabled": s.enabled, "value": value(s)} for s in ss]
        nodes[n.name] = {"bl_idname": n.bl_idname, "label": n.label, "location": list(n.location_absolute), "width": n.width, "parent": n.parent.name if n.parent else "", "select": n.select, "mute": n.mute, "hide": n.hide, "show_options": n.show_options,
                         "use_custom_color": n.use_custom_color, "color": list(n.color), "settings": got, "inputs": side(n.inputs), "outputs": side(n.outputs)}
    links = []
    for l in t.links:
        same = sorted(x.multi_input_sort_id for x in t.links if x.to_socket == l.to_socket)
        links.append("%s.%s > %s.%s %d%s" % (l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier, same.index(l.multi_input_sort_id), " muted" if l.is_muted else ""))
    face = [{"panel": i.name, "in": i.parent.name if i.parent and i.parent.index >= 0 else "", "closed": i.default_closed} if i.item_type == "PANEL" else
            {"socket": i.name, "in": i.parent.name if i.parent and i.parent.index >= 0 else "", "side": i.in_out, "type": re.sub("^NodeSocket", "", i.socket_type), "description": i.description, "hide_value": i.hide_value, "identifier": i.identifier, "value": value_of_item(i)} for i in t.interface.items_tree]
    return {"kind": t.type, "nodes": nodes, "links": sorted(links), "interface": face, "active": t.nodes.active.name if t.nodes.active else ""}


def value_of_item(i):
    v = getattr(i, "default_value", None)
    return plain(v) if v is not None else None


def modifier(m):
    out = {"node_group": m.node_group.name if m.node_group else None, "inputs": {}, "outputs": {}}
    if m.node_group:
        for i in m.node_group.interface.items_tree:
            if i.item_type == "PANEL":
                continue
            side = "inputs" if i.in_out == "INPUT" else "outputs"
            p = getattr(getattr(m.properties, side), i.identifier, None)
            if p is None or i.socket_type == "NodeSocketGeometry":
                continue
            out[side][i.identifier] = {"value": plain(getattr(p, "value", None)), "attribute": getattr(p, "attribute_name", ""), "type": getattr(p, "type", None)}
    return out


def everything():
    out = {t.name: tree(t) for t in bpy.data.node_groups if t.users}
    for word, store in (("Material", bpy.data.materials), ("World", bpy.data.worlds), ("Light", bpy.data.lights)):
        for x in store:
            if x.node_tree and x.users:
                out["%s %s" % (word, x.name)] = tree(x.node_tree)
    for o in bpy.data.objects:
        for m in o.modifiers:
            if m.type == "NODES":
                out["%s/%s" % (o.name, m.name)] = modifier(m)
    for s in bpy.data.scenes:
        out["effects " + s.name] = [{"name": e.name, "node_group": e.node_group.name if e.node_group else None, "enable_for_render": e.enable_for_render, "enable_for_preview": e.enable_for_preview, "is_active": e.is_active} for e in s.compositor_effects]
    return out


if __name__ == "__main__":
    json.dump(everything(), open(sys.argv[-1], "w"))
