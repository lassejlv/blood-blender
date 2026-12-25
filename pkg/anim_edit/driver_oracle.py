# SPDX-License-Identifier: GPL-3.0-or-later
import bpy
import drivers
import items


def snapshot(o):
    names, data = [], []
    for f in o.animation_data.drivers:
        names.extend([f.data_path, f.driver.type, f.driver.expression])
        data.extend([f.array_index, len(f.driver.variables)])
        for v in f.driver.variables:
            names.extend([v.name, v.type])
            for target in v.targets:
                names.extend([target.id.name, target.data_path])
    return names, data


def edit(case, w):
    o = drivers.add_object("Subject", None)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    delete = case["feature"].endswith("delete_invalid")
    for i, name in enumerate(("A", "B")):
        target = drivers.add_object(name, None)
        target.location.x = 3.5 - 5 * i
        f = o.driver_add("location", i)
        if delete:
            f.driver.expression = "1/0" if i else "frame / 2"
        else:
            f.driver.type = "SUM"
            f.driver.expression = "0.0"
            v = f.driver.variables.new()
            v.name = f"var{i}"
            v.type = "SINGLE_PROP"
            v.targets[0].id = target
            v.targets[0].data_path = "location[0]"
    bpy.context.scene.frame_set(8)
    before = snapshot(o)
    with drivers.window_override("DRIVERS"):
        if delete:
            assert "FINISHED" in bpy.ops.graph.driver_delete_invalid()
        else:
            with bpy.context.temp_override(active_editable_fcurve=o.animation_data.drivers[0]):
                assert "FINISHED" in bpy.ops.graph.driver_variables_copy()
            with bpy.context.temp_override(active_editable_fcurve=o.animation_data.drivers[1]):
                assert "FINISHED" in bpy.ops.graph.driver_variables_paste(**case.get("props", {}))
    after = snapshot(o)
    o.update_tag(refresh={"OBJECT"})
    bpy.context.scene.frame_set(10)
    names, data = after
    return {"changed": before != after,
            "out": {"drivers": items.text(names), "variables": items.values(data, w),
                    "evaluated": items.values([drivers.evaluated(o).location[f.array_index] for f in o.animation_data.drivers], w)}}
