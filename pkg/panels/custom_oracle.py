# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender's WM_OT_properties_* operators in scripts/startup/bl_operators/wm.py."""
import bpy
import items


def properties(case, writer):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    props = case["props"]
    block = bpy.context.path_resolve(props["data_path"])
    for name, value in case.get("initial", {}).items():
        block[name] = value
    before = dict(block.items())
    result = getattr(bpy.ops.wm, case["feature"].split(".")[-1])(**props)
    if result != {"FINISHED"}:
        raise RuntimeError(result)
    labels = [block.name]
    numbers = []
    for name, value in sorted(block.items()):
        labels.extend([name, type(value).__name__])
        if isinstance(value, str):
            labels.append(value)
        else:
            numbers.append(float(value))
    return {"out": {"properties": items.text(labels), "values": items.values(numbers, writer)},
            "changed": before != dict(block.items())}
