# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender's editors hold after an operator, for the checks in parity.json."""
import json
import os
import shutil
import tempfile
import bpy
import drivers
import items


def number(x):
    return "%.6g" % x


def shown(value):
    if isinstance(value, bool) or isinstance(value, str):
        return str(value)
    if isinstance(value, (int, float)):
        return number(value)
    return " ".join(number(x) for x in value)


FILTER = ("enabled", "show_expanded", "column_name", "operation", "value_float", "value_float2", "value_float3",
          "value_color", "value_string", "threshold", "value_int", "value_boolean")


def sheet_state(space):
    lines = ["%s %s" % (k, shown(getattr(space, k))) for k in (
        "is_pinned", "show_internal_attributes", "use_filter", "show_only_selected", "geometry_component_type",
        "attribute_domain", "object_eval_state")]
    for f in space.row_filters:
        lines += ["%s %s" % (k, shown(getattr(f, k))) for k in FILTER]
    return lines


def spreadsheet(case, w):
    with drivers.window_override("SPREADSHEET"):
        space = bpy.context.space_data
        space.is_pinned = False
        while len(space.row_filters):
            bpy.ops.spreadsheet.remove_row_filter_rule(index=0)
        for f in case.get("filters", []):
            bpy.ops.spreadsheet.add_row_filter_rule()
            items.set_props(space.row_filters[-1], f)
        items.set_props(space, case.get("space"))
        before = sheet_state(space)
        name = case["feature"].split(".")[-1]
        status = [sorted(getattr(bpy.ops.spreadsheet, name)(**case.get("props", {})))[0] for _ in range(case.get("times", 1))]
        after = sheet_state(space)
    return {"out": {"space": items.text(after), "status": items.text(status)}, "changed": before != after}


TEXT_SPACE = ("top", "use_overwrite", "use_find_all", "use_find_wrap", "use_match_case", "find_text", "replace_text",
              "show_line_numbers", "show_word_wrap", "show_syntax_highlight", "tab_width")


def text_lines(text):
    return ["%s|%s" % (text.name, "%s %s %s %s" % (
        text.current_line_index, text.current_character, text.select_end_line_index, text.select_end_character)),
        "path %s memory %s dirty %s %s" % (os.path.basename(text.filepath), text.is_in_memory, text.is_dirty, text.indentation)] + [
        "%s" % line.body for line in text.lines]


def texts_state(space):
    out = {"active": items.text([space.text.name if space.text else "", *[
        "%s %s" % (k, shown(getattr(space, k))) for k in TEXT_SPACE]])}
    for text in bpy.data.texts:
        out["text " + text.name] = items.text(text_lines(text))
    return out


def text(case, w):
    folder = tempfile.mkdtemp()
    for name, body in case.get("files", {}).items():
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as f:
            f.write(body)
    for t in list(bpy.data.texts):
        bpy.data.texts.remove(t)
    texts = []
    for spec in case.get("texts", []):
        if "load" in spec:
            t = bpy.data.texts.load(os.path.join(folder, spec["load"]))
            if "body" in spec:
                t.write(spec["body"])
        else:
            t = bpy.data.texts.new(spec.get("name", "Text"))
            t.from_string(spec.get("body", ""))
        t.indentation = spec.get("indentation", "SPACES")
        if "path" in spec:
            t.filepath = os.path.join(folder, spec["path"])
        t.select_set(*spec.get("select", (0, 0, 0, 0)))
        texts.append(t)
    objects = set(bpy.data.objects)
    with drivers.window_override("TEXT_EDITOR"):
        space = bpy.context.space_data
        space.text = texts[case.get("active", 0)] if texts else None
        items.set_props(space, dict(use_find_all=False, use_find_wrap=False, use_match_case=False, find_text="",
                                    replace_text="", use_overwrite=False, top=0, tab_width=4))
        items.set_props(space, case.get("space"))
        if "clipboard" in case:
            bpy.context.window_manager.clipboard = case["clipboard"]
        before = texts_state(space)
        name = case["feature"].split(".")[-1]
        props = {k: v.replace("//", folder + "/") if isinstance(v, str) else v for k, v in case.get("props", {}).items()}
        status = []
        for _ in range(case.get("times", 1)):
            try:
                status.append(sorted(getattr(bpy.ops.text, name)(**props))[0])
            except RuntimeError as error:
                status.append("ERROR")
        out = texts_state(space)
        changed = before != out
        if case.get("read_clipboard"):
            out["clipboard"] = items.text(bpy.context.window_manager.clipboard.split("\n"))
            changed = changed or bpy.context.window_manager.clipboard != case.get("clipboard")
    for name in case.get("read_files", []):
        with open(os.path.join(folder, name), encoding="utf-8", newline="") as f:
            body = f.read()
        out["file " + name] = items.text(body.split("\n"))
        changed = changed or body != case.get("files", {}).get(name)
    made = sorted((o for o in bpy.data.objects if o not in objects), key=lambda o: o.name)
    if made:
        changed = True
        out["objects"] = items.text(["%s %s|%s" % (o.name, " ".join(number(round(x, 5) + 0.0) for x in o.location), o.data.body.replace("\n", "/")) for o in made])
    out["status"] = items.text(status)
    shutil.rmtree(folder)
    return {"out": out, "changed": changed}


def console_state(space):
    return {
        "space": items.text(["prompt " + space.prompt, "language " + space.language, "select %d %d" % (space.select_start, space.select_end)]),
        "history": items.text(["%d|%s" % (line.current_character, line.body) for line in space.history]),
        "scrollback": items.text(["%s|%s" % (line.type, line.body) for line in space.scrollback])}


def console(case, w):
    with drivers.window_override("CONSOLE"):
        space = bpy.context.space_data
        run = bpy.ops.console
        run.clear(scrollback=True, history=True)
        items.set_props(space, {"prompt": ">>> ", "language": "python", **case.get("space", {})})
        space.select_start = space.select_end = 0
        for name, props in case.get("steps", []):
            getattr(run, name)(**props)
        if "select" in case:
            space.select_start, space.select_end = case["select"]
        if "clipboard" in case:
            bpy.context.window_manager.clipboard = case["clipboard"]
        before = console_state(space)
        status = []
        for _ in range(case.get("times", 1)):
            try:
                status.append(sorted(getattr(run, case["feature"].split(".")[-1])(**case.get("props", {})))[0])
            except RuntimeError:
                status.append("ERROR")
        out = console_state(space)
        changed = before != out
        if case.get("read_clipboard"):
            out["clipboard"] = items.text(bpy.context.window_manager.clipboard.split("\n"))
            changed = changed or bpy.context.window_manager.clipboard != case.get("clipboard")
    out["status"] = items.text(status)
    return {"out": out, "changed": changed}


def key_of(case):
    return json.dumps({k: case[k] for k in sorted(case) if k in ("feature", "texts", "clipboard", "props", "space", "times", "steps", "select", "tree", "start", "click", "type", "file")}, sort_keys=True, ensure_ascii=False)


def recorded(case, w):
    """The answer of a Blender with a window, from fixtures/clip.py or fixtures/files.py."""
    name = {"op.file": "files.json", "op.asset": "catalogs.json"}.get(case["feature"].rsplit(".", 1)[0], "clip.json")
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", name), encoding="utf-8") as f:
        return json.load(f)[key_of(case)]


def asset_blocks():
    return [bpy.data.objects["Cube"], bpy.data.objects["Light"], bpy.data.materials["Material"], bpy.data.worlds["World"],
            bpy.data.collections["Collection"], bpy.data.scenes["Scene"], bpy.data.actions["Hold"], bpy.data.actions["Walk"],
            bpy.data.node_groups["Group"], bpy.data.meshes["Cube"]]


def asset_state():
    lines = []
    for x in asset_blocks():
        a = x.asset_data
        line = "%s %s fake %s asset %s" % (x.id_type.lower(), x.name, x.use_fake_user, a is not None)
        if a:
            line += " tags %s active %d author %s description %s" % (",".join(t.name for t in a.tags), a.active_tag, a.author, a.description)
            for k in ("dimensions", "is_single_frame"):
                if k in a:
                    line += " %s %s" % (k, shown(list(a[k]) if k == "dimensions" else a[k]))
        lines.append(line)
    lines.append("group description " + bpy.data.node_groups["Group"].description)
    return lines


def assets(case, w):
    """Marks and clears data-blocks. The operators for tags are Python and only need the asset, so they get just that."""
    from types import SimpleNamespace
    bpy.ops.wm.read_homefile(use_factory_startup=True)
    for name, keys in (("Hold", [(3, 1.0)]), ("Walk", [(1, 0.0), (9, 2.0)])):
        action = bpy.data.actions.new(name)
        ob = bpy.data.objects["Light"]
        ob.animation_data_create().action = action
        for frame, value in keys:
            ob.location.x = value
            ob.keyframe_insert("location", index=0, frame=frame)
    bpy.data.objects["Light"].animation_data_clear()
    group = bpy.data.node_groups.new("Group", "GeometryNodeTree")
    group.description = "Makes a thing"
    for name, values in case.get("set", {}).items():
        items.set_props(bpy.data.objects[name], values)
    bpy.context.view_layer.update()
    lists = {"objects": bpy.data.objects, "materials": bpy.data.materials, "worlds": bpy.data.worlds, "collections": bpy.data.collections,
             "scenes": bpy.data.scenes, "actions": bpy.data.actions, "node_groups": bpy.data.node_groups, "meshes": bpy.data.meshes}
    status = []

    def run(name, ids, props):
        ids = [lists[k][n] for k, n in ids]
        if name.startswith("tag_"):
            a = ids[0].asset_data
            fake = SimpleNamespace(asset=SimpleNamespace(metadata=a))
            op = getattr(bpy.types, "ASSET_OT_" + name)
            if name == "tag_remove" and a.active_tag not in range(len(a.tags)):
                return "ERROR"
            return sorted(op.execute(None, fake))[0]
        over = {"id": ids[0]} if name.endswith("_single") else {"selected_ids": ids}
        try:
            with bpy.context.temp_override(**over):
                return sorted(getattr(bpy.ops.asset, name)(**props))[0]
        except RuntimeError:
            return "ERROR"

    for name, ids, props in case.get("steps", []):
        if name == "set":
            items.set_props(lists[ids[0][0]][ids[0][1]].asset_data, props)
        else:
            run(name, ids, props)
    before = asset_state()
    for _ in range(case.get("times", 1)):
        status.append(run(case["feature"].split(".")[-1], case["ids"], case.get("props", {})))
    after = asset_state()
    return {"out": {"assets": items.text(after), "status": items.text(status)}, "changed": before != after}
