# SPDX-License-Identifier: GPL-3.0-or-later
"""The keymap editor of Blender 5.3.1. Background mode has no keymaps until they are asked for."""
import contextlib
import io
import os
import tempfile

import bpy
import items
from bl_keymap_utils.io import _kmi_properties_to_lines_recursive, kmi_args_as_data


def configs():
    return bpy.context.window_manager.keyconfigs


def start():
    if len(configs().default.keymaps["Object Mode"].keymap_items) == 0:
        bpy.utils.keyconfig_init()
    k = configs()
    k.active = k.default
    for x in [x for x in k if x.is_user_defined]:
        k.remove(x)
    k.update()
    for m in k.user.keymaps:
        m.restore_to_default()
    k.update()


def fill(p, values):
    for name, value in values.items():
        if isinstance(value, dict):
            fill(getattr(p, name), value)
        else:
            setattr(p, name, value)


def change(item, modal, values):
    for name, value in values.items():
        if name == "op":
            setattr(item, "propvalue" if modal else "idname", value)
        elif name == "props":
            fill(item.properties, value)
        elif name == "type":
            for kind in ("KEYBOARD", "MOUSE", "NDOF", "TEXTINPUT", "TIMER"):
                try:
                    item.type = value
                    break
                except TypeError:
                    item.map_type = kind
            item.type = value
        else:
            setattr(item, name, value)


def run(op, props, keymap):
    if op == "keyconfig_activate":
        props = {"filepath": bpy.utils.preset_find(props["filepath"], "keyconfig") or props["filepath"]}
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0], area=bpy.context.window_manager.windows[0].screen.areas[0]):
        with bpy.context.temp_override(**({"keymap": configs().user.keymaps[keymap]} if keymap else {})):
            status = getattr(bpy.ops.preferences, op)(**props)
    if status != {"FINISHED"}:
        raise RuntimeError(status)
    configs().update()


def step(what):
    """[operator, keymap, properties], or ["set", keymap, item, values]"""
    if what[0] == "set":
        m = configs().user.keymaps[what[1]]
        change(m.keymap_items.from_id(what[2]), m.is_modal, what[3])
        configs().update()
    else:
        run(what[0], what[2], what[1])


def listing(names):
    k = configs()
    out = [f"active {k.active.name}", *(f"config {x}" for x in sorted(x.name for x in k if x.is_user_defined))]
    for name in names:
        m = k.user.keymaps[name]
        out.append(f"{name} {m.space_type} {m.region_type} modal={m.is_modal} modified={m.is_user_modified}")
        for i in m.keymap_items:
            lines = []
            if i.properties:
                _kmi_properties_to_lines_recursive(0, i.properties, lines)
            out.append(f"{i.id} {i.propvalue if m.is_modal else i.idname} {kmi_args_as_data(i)} active={i.active} modified={i.is_user_modified} {i.to_string()} {''.join(lines)!r}")
    return out


def keymap(case, writer):
    start()
    area = bpy.context.window_manager.windows[0].screen.areas[0]
    area.type = "PREFERENCES"
    for what in case.get("before", []):
        step(what)
    names = case.get("read", [])
    names = [m.name for m in configs().user.keymaps] if names == "all" else names
    before = listing(names)
    op = case["feature"].split(".")[-1]
    props = dict(case.get("props", {}))
    if "file" in case:
        props["filepath"] = case["file"]
    out = {}
    printed = io.StringIO()
    path = os.path.join(tempfile.mkdtemp(), "out.py")
    if op == "keyconfig_export":
        props["filepath"] = path
    with contextlib.redirect_stdout(printed):
        run(op, props, case.get("keymap"))
    after = listing(names)
    changed = before != after
    if op == "keyconfig_export":
        with open(path, encoding="utf-8") as f:
            out["file"] = items.text(f.read().split("\n"))
        changed = True
    if op == "keyconfig_test":
        out["printed"] = items.text(printed.getvalue().split("\n"))
        changed = "CONFLICT" in printed.getvalue()
    out["keymaps"] = items.text(after)
    return {"changed": changed, "out": out}
