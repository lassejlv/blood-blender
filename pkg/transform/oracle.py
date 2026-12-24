# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 transform fixtures. Run with blender -b -P pkg/transform/oracle.py to refresh the viewport input."""

import sys
import ctypes
import json
import time
from pathlib import Path

import bpy

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / "tools/parity/oracle"))
import drivers
import items
from mathutils import Vector, geometry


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
    if name == "bend":
        # TRANSFORM_OT_bend is invoke-only. The generic operator runs the same TFM_BEND
        # mode with a final angle and spring ratio, at the headless mouse position (0, 0).
        name = "transform"
        props = {"mode": "BEND", "value": [props["value"][0], props["radius"], 0, 0]}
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


def channels_case(case, w):
    ctx = bpy.context
    name = case["feature"].split(".")[-1]
    with drivers.window_override("SEQUENCE_EDITOR" if name == "seq_slide" else "VIEW_3D"):
        ctx.scene.transform_orientation_slots[0].type = "GLOBAL"
        if name == "seq_slide":
            ctx.workspace.sequencer_scene = ctx.scene
            ctx.scene.sequence_editor_clear()
            seq = ctx.scene.sequence_editor_create()
            strips = [seq.strips.new_effect(name=f"Strip{i}", type="COLOR", channel=s["channel"],
                      frame_start=s["frame_start"], length=s["length"]) for i, s in enumerate(case["strips"])]
            for strip, spec in zip(strips, case["strips"]):
                strip.select = spec.get("select", True)

            def read():
                return [x for s in strips for x in (s.frame_start, s.frame_final_duration, s.channel)]
        elif name == "bbone_resize":
            bpy.ops.object.armature_add(enter_editmode=True)
            ctx.object.data.display_type = "BBONE"
            bone = ctx.object.data.edit_bones[0]
            items.set_props(bone, case["bone"])
            bone.select = bone.select_head = bone.select_tail = True

            def read():
                return [*bone.head, *bone.tail, bone.roll, bone.bbone_x, bone.bbone_z]
        else:
            curve = bpy.data.curves.new("Curve", "CURVE")
            curve.dimensions = "3D"
            spline = curve.splines.new("POLY")
            spline.points.add(len(case["points"]) - 1)
            for pt, spec in zip(spline.points, case["points"]):
                items.set_props(pt, spec)
            ob = drivers.add_object("Path", curve)
            ctx.view_layer.objects.active = ob
            ob.select_set(True)

            def read():
                return [v for pt in curve.splines[0].points for v in (*pt.co, pt.tilt, pt.radius)]

        before = read()
        if name == "tilt":
            bpy.ops.object.mode_set(mode="EDIT")
        result = getattr(bpy.ops.transform, name)("EXEC_DEFAULT", **case["props"])
        if name == "tilt":
            bpy.ops.object.mode_set(mode="OBJECT")
        if "FINISHED" not in result:
            raise RuntimeError(result)
        after = read()
        if name == "bbone_resize":
            bpy.ops.object.mode_set(mode="OBJECT")
        if name == "seq_slide":
            ctx.scene.sequence_editor_clear()
        return {"changed": before != after, "out": {"data": items.values(after, w)}}


def falloff_sample(case):
    ctx = bpy.context
    me = bpy.data.meshes.new("Line")
    me.from_pydata(case["points"], case.get("edges", []), [])
    ob = drivers.add_object("Line", me)
    ctx.view_layer.objects.active = ob
    ob.select_set(True)
    for v in me.vertices:
        v.select = v.index == 0
    for e in me.edges:
        e.select = False
    with drivers.window_override():
        ctx.scene.transform_orientation_slots[0].type = "GLOBAL"
        ctx.tool_settings.mesh_select_mode = (True, False, False)
        bpy.ops.object.mode_set(mode="EDIT")
        seed = int(time.monotonic())
        status = bpy.ops.transform.translate(value=case["delta"], use_proportional_edit=True,
                 proportional_size=case["radius"], proportional_edit_falloff=case["props"]["falloff"],
                 use_proportional_connected=case.get("connected", False))
        assert "FINISHED" in status
        if case["props"]["falloff"] == "RANDOM" and int(time.monotonic()) != seed:
            raise RuntimeError("Clock tick during random sample; rerun fixture capture")
        bpy.ops.object.mode_set(mode="OBJECT")
    return seed, [f for v in me.vertices for f in v.co]


def proportional(case, w):
    if case["props"]["falloff"] == "RANDOM":
        saved = json.loads((here / "random.json").read_text())
        assert saved["input"] == {key: case[key] for key in saved["input"]}
        values = saved["positions"]
    else:
        _, values = falloff_sample(case)
    return {"changed": values != sum(case["points"], []), "out": {"positions": items.values(values, w, 3)}}


def snapping(case, w):
    ctx = bpy.context
    mode = case["props"]["snap_elements"]
    ctx.tool_settings.snap_elements = {mode}
    me = bpy.data.meshes.new("Target")
    me.from_pydata(case["points"], [], case["faces"])
    ob = drivers.add_object("Target", me)
    ctx.view_layer.update()
    start, proposed, origin = map(Vector, (case["source"], case["proposed"], case["ray"]))
    direction = Vector((0, 0, -1))
    def distance(co):
        return (co - origin).xy.length_squared

    if mode in ("GRID", "INCREMENT"):
        base = Vector() if mode == "GRID" else start
        target = base + Vector([round(x / case["step"]) * case["step"] for x in proposed - base])
    elif mode == "ORIGIN":
        target = ob.matrix_world.translation
    elif mode == "VERTEX":
        target = min((v.co for v in me.vertices), key=distance)
    elif mode.startswith("EDGE"):
        candidates = []
        for edge in me.edges:
            a, b = [me.vertices[i].co for i in edge.vertices]
            if mode == "EDGE_MIDPOINT":
                candidates.append((a+b)/2)
            elif mode == "EDGE_PERPENDICULAR":
                pt, u = geometry.intersect_point_line(start, a, b)
                if 0 <= u <= 1:
                    candidates.append(pt)
            else:
                pair = geometry.intersect_line_line(a, b, origin, origin + direction)
                if pair:
                    _, u = geometry.intersect_point_line(pair[0], a, b)
                    candidates.append(a.lerp(b, max(0, min(1, u))))
        target = min(candidates, key=distance)
    elif mode == "FACE_MIDPOINT":
        target = min((p.center for p in me.polygons), key=distance)
    elif mode == "FACE_NEAREST":
        hit, target, _, _ = ob.closest_point_on_mesh(proposed)
        assert hit
    else:
        hit, target, _, _ = ob.ray_cast(origin, direction)
        assert hit
        if mode == "VOLUME":
            hit, back, _, _ = ob.ray_cast(origin + direction * 100, -direction)
            assert hit
            target = (target + back) / 2
    with drivers.window_override():
        moving = drivers.add_object("Source", None)
        ctx.view_layer.objects.active = moving
        moving.location = start
        moving.select_set(True)
        ctx.scene.transform_orientation_slots[0].type = "GLOBAL"
        ctx.view_layer.update()
        assert "FINISHED" in bpy.ops.transform.translate(value=target-start, snap=True, snap_elements={mode})
    return {"changed": moving.location != start, "out": {"target": items.values(moving.location[:], w, 3)}}


if __name__ == "__main__":
    drivers.start()
    with drivers.window_override():
        region = bpy.context.region_data
        # DNA_view3d_types.h: RegionView3D starts with winmat, viewmat, viewinv, persmat and persinv.
        # Inverting persmat again in Python loses the cached single-precision ray directions.
        matrices = (ctypes.c_float * 80).from_address(region.as_pointer())
        assert list(matrices[48:52]) == list(region.perspective_matrix.col[0])
        def matrix(name, i):
            columns = ",\n".join("    math.Vec4.new(%s, %s, %s, %s)" % tuple(matrices[j:j+4])
                                for j in range(i*16, i*16+16, 4))
            return f"\npriv fn {name}() -> math.Mat4 {{ math.Mat4.from_cols(\n{columns},\n) }}\n"
        projection = matrix("view_inverse", 2) + matrix("perspective", 3) + matrix("perspective_inverse", 4)
    (here / "view.blood").write_text(
        "// SPDX-License-Identifier: GPL-3.0-or-later\n"
        "// Blender factory viewport input from oracle.py.\n\nnamespace transform.checks\n\n"
        + projection
    )
    checks = json.loads((here / "parity.json").read_text())["checks"]
    check = next(x for x in checks if x["name"] == "proportional")
    inputs = {**check["case"], "props": {"falloff": "RANDOM"}}
    seed, positions = falloff_sample(inputs)
    (here / "random.json").write_text(json.dumps({"input": inputs, "positions": positions}) + "\n")
    (here / "seed.blood").write_text(
        "// SPDX-License-Identifier: GPL-3.0-or-later\n"
        "// BLI_time_now_seconds_i input captured by oracle.py for Blender's RANDOM falloff.\n\n"
        f"namespace transform.checks\n\npriv const SAMPLE_SEED: u32 = {seed}\n"
    )
