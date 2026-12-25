# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender's editors hold after an operator, for the checks in parity.json."""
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
