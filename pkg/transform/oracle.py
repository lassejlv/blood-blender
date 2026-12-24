# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 transform fixtures. Run with blender -b -P pkg/transform/oracle.py to refresh the viewport input."""

import sys
from pathlib import Path

import bpy

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / "tools/parity/oracle"))
import drivers
import items


def view_axes():
    with drivers.window_override():
        inverse = bpy.context.region_data.view_matrix.inverted()
        return [list(axis.normalized()) for axis in inverse.to_3x3().col]


def channels(objects):
    return [x for ob in objects for prop in (
        ob.location, ob.rotation_euler, ob.rotation_quaternion, ob.rotation_axis_angle, ob.scale
    ) for x in prop]


def objects(case, w):
    scene = bpy.context.scene
    scene.transform_orientation_slots[0].type = "GLOBAL"
    props = case["props"].copy()
    name = case["feature"].split(".")[-1]
    if name == "pivot":
        name = "resize"
    if name == "orientation":
        name = "translate"
        props["orient_type"] = props.pop("type")
    scene.tool_settings.transform_pivot_point = props.pop("pivot", "MEDIAN_POINT")
    scene.cursor.location = case.get("cursor", [0, 0, 0])
    scene.cursor.rotation_euler = case.get("cursor_rotation", [0, 0, 0])
    obs = []
    for spec in case["subjects"]:
        ob = drivers.add_object("Item", None)
        items.set_props(ob, spec)
        ob.select_set(True)
        obs.append(ob)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.context.view_layer.update()
    before = channels(obs)
    with drivers.window_override():
        status = getattr(bpy.ops.transform, name)("EXEC_DEFAULT", **props)
        if "FINISHED" not in status:
            raise RuntimeError(status)
    bpy.context.view_layer.update()
    after = channels(obs)
    return {"changed": before != after, "out": {
        "world": items.transforms([ob.matrix_world for ob in obs], w),
        "channels": items.values(after, w),
    }}


if __name__ == "__main__":
    drivers.start()
    axes = ",\n".join("    math.Vec3.new(%s, %s, %s)" % tuple(axis) for axis in view_axes())
    (here / "view.blood").write_text(
        "// SPDX-License-Identifier: GPL-3.0-or-later\n"
        "// Blender factory viewport input from oracle.py.\n\nnamespace transform.checks\n\n"
        f"priv fn viewport() -> math.Mat3 {{ math.Mat3.from_cols(\n{axes},\n) }}\n"
    )
