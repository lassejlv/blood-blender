# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 sculpt.brush_stroke needs an initialized region and GPU context."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def measure(case):
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    from mathutils import Vector

    c = bpy.context
    area = next(a for a in c.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    with c.temp_override(window=c.window, area=area, region=region):
        grid = case.get("grid_level", 0)
        segments = 2 if grid else 16
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=segments, y_subdivisions=segments)
        mesh = c.object.data
        mesh.use_mirror_x = False
        if grid:
            md = c.object.modifiers.new("Multires", "MULTIRES")
            for _ in range(grid):
                bpy.ops.object.multires_subdivide(modifier=md.name)
            md.levels = md.sculpt_levels = grid
        else:
            mesh.vertices[144].co.z = case.get("peak", 0.0)
        mesh.update()
        color_tool = case["tool"] in ("PAINT", "BLUR", "SMEAR")
        if color_tool:
            layer = mesh.color_attributes.new(name="Paint", type="FLOAT_COLOR", domain="POINT")
            for i, v in enumerate(layer.data):
                v.color = (i % 5 / 4, (i // 5) % 5 / 4, i % 3 / 2, 1.0)
            mesh.color_attributes.active_color = layer
            original = [x for v in layer.data for x in v.color]
        positions = lambda: [x for v in mesh.vertices for x in v.co]
        before = positions()
        bpy.ops.sculpt.sculptmode_toggle()
        b = c.tool_settings.sculpt.brush
        b.sculpt_brush_type = case["tool"]
        b.use_unified_size = False
        b.use_unified_strength = False
        b.use_locked_size = "SCENE"
        b.unprojected_size = 2 * case.get("radius", 0.5)
        unified = c.tool_settings.sculpt.unified_paint_settings
        unified.use_locked_size = "SCENE"
        unified.unprojected_size = b.unprojected_size
        b.strength = case.get("strength", 0.5)
        b.use_pressure_strength = True
        b.use_pressure_size = False
        b.use_accumulate = True
        b.use_frontface = False
        b.normal_radius_factor = 0.5
        b.area_radius_factor = 0.5
        b.hardness = case.get("hardness", 0.0)
        b.crease_pinch_factor = 0.5
        b.height = case.get("height", 0.5)
        b.curve_distance_falloff_preset = case.get("falloff", "SMOOTH")
        b.plane_offset = case.get("offset", 0.0)
        b.plane_height = 1.0
        b.plane_depth = 1.0
        b.tip_scale_x = 1.0
        b.tip_roundness = 1.0
        if color_tool:
            b.use_unified_color = False
            b.color = (0.625, 0.125, 0.25)
            b.flow = b.density = 1.0
            b.wet_mix = 0.0
        if case["tool"] == "MULTIPLANE_SCRAPE":
            b.use_multiplane_scrape_dynamic = False
            b.multiplane_scrape_angle = case.get("angle", 0.0)
        if "elastic" in case:
            b.elastic_deform_type = case["elastic"]
        if case["tool"] == "CLOTH":
            b.cloth_mass = 1.0
            b.cloth_deform_type = case["cloth"]
            b.cloth_simulation_area_type = "GLOBAL"
        if case["tool"] == "BOUNDARY":
            b.boundary_deform_type = case["boundary"]
        if case["tool"] == "POSE":
            b.pose_smooth_iterations = case.get("iterations", 4)
        rv = c.region_data
        rv.view_rotation = (1, 0, 0, 0)
        rv.view_location = (0, 0, 0)
        rv.view_distance = 3
        rv.view_perspective = "ORTHO"
        rv.update()
        samples = []
        for i, (x, y, z, pressure) in enumerate(case["samples"]):
            mouse = location_3d_to_region_2d(region, rv, Vector((x, y, z)))
            samples.append(dict(name="", mouse=mouse, mouse_event=mouse, location=(x, y, z),
                                pressure=pressure, time=i / 60, is_start=i == 0, size=70,
                                x_tilt=0, y_tilt=0))
        props = case.get("props", {"mode": case.get("mode", "NORMAL")})
        if grid:
            b.sculpt_brush_type = "DRAW"
            bpy.ops.sculpt.brush_stroke(stroke=samples[:1], override_location=False)
            b.sculpt_brush_type = case["tool"]
            if "smear" in case:
                b.smear_deform_type = case["smear"]
            def evaluated():
                c.view_layer.update()
                obj = c.object.evaluated_get(c.evaluated_depsgraph_get())
                return [x for v in obj.data.vertices for x in v.co]
            bpy.ops.sculpt.sculptmode_toggle()
            before = evaluated()
            bpy.ops.sculpt.sculptmode_toggle()
        if case["feature"] == "op.sculpt.mesh_filter":
            status = bpy.ops.sculpt.mesh_filter(**props)
        else:
            status = bpy.ops.sculpt.brush_stroke(stroke=samples, override_location=False, **props)
        if status != {"FINISHED"}:
            raise RuntimeError(str(status))
        if grid:
            bpy.ops.sculpt.sculptmode_toggle()
            after = evaluated()
            return {"positions": after, "base": positions(), "changed": before != after}
        after = positions()
        data = {"positions": after, "changed": before != after}
        if color_tool:
            data["rgba"] = [x for v in mesh.color_attributes["Paint"].data for x in v.color]
            data["changed"] |= data["rgba"] != original
        if ".sculpt_face_set" in mesh.attributes:
            data["sets"] = [v.value for v in mesh.attributes[".sculpt_face_set"].data]
            data["changed"] |= any(value != 1 for value in data["sets"])
        if ".sculpt_mask" in mesh.attributes:
            data["mask"] = [x.value for x in mesh.attributes[".sculpt_mask"].data]
            data["changed"] |= any(data["mask"])
        return data


def run(case, writer):
    import items
    with tempfile.TemporaryDirectory() as tmp:
        result = Path(tmp, "result.json")
        command = [bpy.app.binary_path, "-t", "2", "--factory-startup", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(result)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", *command]
        proc = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              env={**os.environ, "XDG_RUNTIME_DIR": tmp}, timeout=70)
        if proc.returncode or not result.exists():
            raise RuntimeError(proc.stdout.decode(errors="replace")[-800:])
        data = json.loads(result.read_text())
    output = {"positions": items.values(data["positions"], writer, 3)}
    if "mask" in data:
        output["mask"] = items.values(data["mask"], writer)
    if "sets" in data:
        output["sets"] = items.values(data["sets"], writer)
    if "rgba" in data:
        output["rgba"] = items.values(data["rgba"], writer, 4)
    if "base" in data:
        output["base"] = items.values(data["base"], writer, 3)
    return {"out": output, "changed": data["changed"]}


if __name__ == "__main__":
    def tick():
        try:
            Path(sys.argv[-1]).write_text(json.dumps(measure(json.loads(sys.argv[-2]))))
        except Exception:
            traceback.print_exc()
            os._exit(1)
        os._exit(0)

    bpy.app.timers.register(tick, first_interval=0.4)
