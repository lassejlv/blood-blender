# SPDX-License-Identifier: GPL-3.0-or-later
"""blender --background --factory-startup -P pkg/panels/constraint_layout.py, from the top of the repository.

Runs the draw functions of Blender's own constraint panels on a layout that only writes down which
properties are asked for, in which order and under which label."""
from pathlib import Path
import json
import re

import bpy
from bl_ui import properties_constraint as ui


class Recorder:
    def __init__(self, rows, heading="", owner=None):
        object.__setattr__(self, "rows", rows)
        object.__setattr__(self, "heading", heading)

    def __setattr__(self, name, value):
        pass

    def __getattr__(self, name):
        def child(*args, **kwargs):
            return Recorder(self.rows, kwargs.get("heading", "") or self.heading)
        return child

    def prop(self, data, key, text=None, **_):
        self.rows.append((data, key, text, self.heading))

    def prop_search(self, data, key, *_args, text=None, **_):
        self.rows.append((data, key, text, self.heading))


class Panel(ui.ConstraintButtonsPanel):
    def __init__(self, rows, con):
        self.layout, self.con = Recorder(rows), con

    def get_constraint(self, _context):
        return self.con


def draw(cls, con):
    rows = []
    name = next(n for n in cls.draw.__code__.co_names if n.startswith("draw_"))
    owner = ui.ConstraintButtonsPanel if hasattr(ui.ConstraintButtonsPanel, name) else ui.ConstraintButtonsSubPanel
    try:
        getattr(owner, name)(Panel(rows, con), bpy.context)
    except AttributeError:
        return []  # A target that the picker would not offer.
    return [r[1:] for r in rows if r[0] == con and r[1] != "influence"]


def variants(con):
    """The constraint as it is added, and once with every switch and choice at another value."""
    yield
    for p in con.bl_rna.properties:
        if p.is_readonly or p.identifier in {"type", "name", "enabled", "mute", "active", "show_expanded"}:
            continue
        if p.type == "BOOLEAN" and not p.is_array:
            old = getattr(con, p.identifier)
            setattr(con, p.identifier, not old)
            yield
            setattr(con, p.identifier, old)
        elif p.type == "ENUM" and not p.is_enum_flag:
            old = getattr(con, p.identifier)
            for item in p.enum_items:
                try:
                    setattr(con, p.identifier, item.identifier)
                except TypeError:
                    continue
                yield
            setattr(con, p.identifier, old)
        elif p.type == "POINTER" and p.fixed_type.identifier == "Object":
            for ob in bpy.data.objects:
                if ob != con.id_data:
                    setattr(con, p.identifier, ob)
                    if getattr(con, p.identifier) == ob:
                        yield
            setattr(con, p.identifier, None)


def rows_of(cls, con):
    out = []
    for _ in variants(con):
        last = -1
        for row in draw(cls, con):
            keys = [r[0] for r in out]
            if row[0] in keys:
                last = keys.index(row[0])
            else:
                last += 1
                out.insert(last, row)
    return out


def line(con, key, text, heading):
    p = con.bl_rna.properties[key]
    if p.type == "COLLECTION" or p.type == "POINTER" and p.fixed_type.identifier not in {"Object", "Action"}:
        return None
    if getattr(p, "is_array", False) or getattr(p, "is_enum_flag", False):
        return None
    label = p.name if text is None else text.strip()
    if key in {"target_space", "owner_space"}:
        label = p.name  # The panel says Target and Owner under a heading of their own.
    if heading and label != heading and (len(label) < 2 or label in {"Min", "Max", "Invert"}):
        label = f"{heading} {label}".strip()
    kind, low, high, items, default = p.type, "", "", "", ""
    if p.type in {"FLOAT", "INT"}:
        low = "" if abs(p.hard_min) > 1e30 else repr(p.hard_min)
        high = "" if abs(p.hard_max) > 1e30 else repr(p.hard_max)
        default = repr(p.default)
    elif p.type == "BOOLEAN":
        default = str(int(p.default))
    elif p.type == "ENUM":
        items = ",".join(f"{i.identifier}={i.name}" for i in p.enum_items)
        default = p.default
    elif p.type == "POINTER":
        items = p.fixed_type.identifier
    unit = "" if p.subtype == "NONE" else p.subtype.lower()
    return "|".join([key, label or p.name, kind, default, low, high, unit, items])


STRUCTS = dict(re.findall(r'\("(\w+)", \d+, "(\w+)"\)', Path("pkg/blend_ops/constraint_fields.blood").read_text()))
assert bpy.app.version == (5, 3, 1)
for kind in ("CURVE", "ARMATURE"):
    data = bpy.data.curves.new("P", "CURVE") if kind == "CURVE" else bpy.data.armatures.new("A")
    bpy.context.collection.objects.link(bpy.data.objects.new(kind.title(), data))
ob = bpy.data.objects["Cube"]
classes = [c for c in ui.classes if c.__name__.startswith("OBJECT_PT_b")]
lines = [
    "// SPDX-License-Identifier: GPL-3.0-or-later",
    "// Generated by constraint_layout.py from the panels of Blender 5.3.1.",
    "namespace panels",
    "",
    "/// The groups, names and types of `object.constraint_add`. A group has no type.",
    "priv const CONSTRAINT_MENU: str = " + json.dumps("\n".join(
        f"{i.identifier}|{i.name}" for i in bpy.types.Constraint.bl_rna.properties["type"].enum_items_static_ui if i.identifier not in {"IK", "SPLINE_IK"})),
    "",
    "/// One line for each row of a panel, and `#` before the title of a sub-panel.",
    "priv fn constraint_rows(type: str) -> str {",
    "    match type {",
]
count = 0
for item in bpy.types.Constraint.bl_rna.properties["type"].enum_items:
    try:
        con = ob.constraints.new(item.identifier)
    except (TypeError, RuntimeError) as error:
        print("skipped", item.identifier, error)
        continue
    name = con.bl_rna.identifier
    rows = []
    for cls in classes:
        if cls.__name__.split("_")[2] != STRUCTS.get(item.identifier):
            continue
        sub = getattr(cls, "bl_parent_id", "")
        if sub:
            rows.append("#" + cls.bl_label)
        rows += [x for x in (line(con, *r) for r in rows_of(cls, con)) if x]
    ob.constraints.remove(con)
    if not rows:
        print("no rows", item.identifier)
        continue
    count += 1
    lines.append(f"        {json.dumps(item.identifier)} => {json.dumps(chr(10).join(rows), ensure_ascii=False)},")
lines += ['        _ => "",', "    }", "}"]
Path(__file__).with_suffix(".blood").write_text("\n".join(lines) + "\n")
print("constraints", count)
