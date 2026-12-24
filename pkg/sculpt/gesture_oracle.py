# SPDX-License-Identifier: GPL-3.0-or-later
"""Sculpt gestures in a live 3D region, in pixels from the bottom left."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector


def measure(case):
    c = bpy.context
    area = next(a for a in c.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    with c.temp_override(window=c.window, area=area, region=region):
        color = case.get("feature") == "op.sculpt.mask_by_color"
        if color:
            bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4)
        elif case.get("trim"):
            bpy.ops.mesh.primitive_cube_add(size=1.5, calc_uvs=False)
        else:
            bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8)
        mesh = c.object.data
        mesh.use_mirror_x = False
        if color:
            mesh.vertices[12].co.z = 0.375
            for i, item in enumerate(mesh.attributes.new(".sculpt_mask", "FLOAT", "POINT").data):
                item.value = (i % 5) / 4
            for i, item in enumerate(mesh.attributes.new(".sculpt_face_set", "INT", "FACE").data):
                item.value = 3 + i % 4
            layer = mesh.color_attributes.new(name="Paint", type="FLOAT_COLOR", domain="POINT")
            for i, item in enumerate(layer.data):
                item.color = (i % 5 / 4, i // 5 / 4, 0.5, 1.0)
            mesh.color_attributes.active_color = layer
            mesh.update()
        elif case.get("trim"):
            for face in mesh.polygons:
                face.use_smooth = True
            for seq in (mesh.polygons, mesh.edges, mesh.vertices):
                for elem in seq:
                    elem.select = False
        else:
            for i, v in enumerate(mesh.attributes.new(".sculpt_mask", "FLOAT", "POINT").data):
                v.value = (i % 4) / 4
        bpy.ops.sculpt.sculptmode_toggle()
        rv = c.region_data
        rv.view_rotation = (1, 0, 0, 0)
        rv.view_perspective = "ORTHO"
        rv.view_location = (0, 0, 0)
        rv.view_distance = 4.0
        rv.update()
        origin = location_3d_to_region_2d(region, rv, Vector((0, 0, 0)))
        unit = location_3d_to_region_2d(region, rv, Vector((1, 0, 0)))
        rv.view_distance *= (unit.x - origin.x) / 200
        rv.view_location = ((origin.x - 200) / 200, (origin.y - 200) / 200, 0)
        rv.update()
        if case.get("record_projection"):
            return {"width": region.width, "height": region.height, "matrix": [list(row) for row in rv.perspective_matrix]}
        for co in ((0, 0, 0), (1, 1, 0)):
            p = location_3d_to_region_2d(region, rv, Vector(co))
            assert (p - Vector((200 + co[0] * 200, 200 + co[1] * 200))).length < 0.001
        props = case.get("props", {})
        if case.get("feature") == "op.sculpt.set_pivot_position":
            for i, v in enumerate(mesh.attributes[".sculpt_mask"].data):
                v.value = i % 9 / 8
            if bpy.ops.sculpt.set_pivot_position(**props) != {"FINISHED"}:
                raise RuntimeError("Cannot set pivot")
            # The pivot lives in SculptSession, not RNA. Vertex zero is unmasked.
            # Scaling by 1.25 gives Q = P + (P - pivot) / 4.
            point = mesh.vertices[0].co.copy()
            bpy.ops.transform.resize(value=(1.25, 1.25, 1.25))
            pivot = point + (point - mesh.vertices[0].co) * 4
            return {"out": {"pivot": list(pivot)}, "changed": pivot.length > 0}
        if case["feature"] == "op.paintcurve.draw":
            brush = c.tool_settings.sculpt.brush
            brush.stroke_method = "CURVE"
            brush.use_unified_strength = False
            brush.use_unified_size = False
            brush.strength = 0.5
            brush.size = 80
            brush.spacing = case["spacing"]
            brush.use_pressure_size = False
            brush.use_pressure_strength = False
            for point in case["points"]:
                bpy.ops.paintcurve.add_point(location=point)
        if props.get("action") == "SHOW":
            bpy.ops.paint.hide_show_all(action="HIDE")

        def snapshot():
            data = {a.name: [float(x.value) for x in a.data] for a in mesh.attributes
                    if a.name.startswith((".hide_", ".sculpt_"))}
            data["positions"] = [x for v in mesh.vertices for x in v.co]
            return data

        before = snapshot()
        _, group, op = case["feature"].split(".")
        if "path" in props:
            for v in props["path"]:
                v.update(name="", time=0.0)
        status = getattr(getattr(bpy.ops, group), op)(**props)
        if status != {"FINISHED"}:
            raise RuntimeError(str(status))
        if case.get("trim"):
            mesh = c.object.data
            attr = {a.name: {"domain": a.domain.lower(), "size": 1, "data": [float(v.value) for v in a.data]}
                    for a in mesh.attributes if a.name not in ("position", ".edge_verts", ".corner_vert", ".corner_edge")}
            geometry = {"kind": "mesh", "positions": [x for v in mesh.vertices for x in v.co],
                        "edges": [x for e in mesh.edges for x in e.vertices],
                        "face_offsets": [f.loop_start for f in mesh.polygons] + [len(mesh.loops)],
                        "corner_verts": [v.vertex_index for v in mesh.loops],
                        "corner_edges": [v.edge_index for v in mesh.loops], "attributes": attr}
            return {"out": {"mesh": geometry}, "changed": geometry["positions"] != before["positions"]}
        after = snapshot()
        return {"out": after, "changed": after != before}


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
    if case.get("trim"):
        return data
    return {"out": {k: items.values(v, writer, 3 if k in ("positions", "pivot") else 1)
                    for k, v in data["out"].items()}, "changed": data["changed"]}


if __name__ == "__main__":
    def tick():
        try:
            if sys.argv[-1] == "--record-projection":
                data = measure({"record_projection": True})
                columns = [", ".join(str(x) for x in col) for col in zip(*data["matrix"])]
                axes = ",\n".join(f"            {k}_axis: geom.v4({v})" for k, v in zip("xyzw", columns))
                Path(__file__).with_name("gesture_projection.blood").write_text(
                    "// SPDX-License-Identifier: GPL-3.0-or-later\n"
                    "// xvfb-run -a blender --factory-startup -P gesture_oracle.py -- --record-projection\n"
                    "namespace sculpt.checks\n\npriv fn gesture_projection() -> sculpt.Projection {\n"
                    f"    sculpt.Projection {{ width: {data['width']}.0, height: {data['height']}.0,\n"
                    f"        matrix: math.Mat4 {{\n{axes}\n        }} }}\n}}\n")
            else:
                Path(sys.argv[-1]).write_text(json.dumps(measure(json.loads(sys.argv[-2]))))
        except Exception:
            traceback.print_exc()
            os._exit(1)
        os._exit(0)

    bpy.app.timers.register(tick, first_interval=0.4)
