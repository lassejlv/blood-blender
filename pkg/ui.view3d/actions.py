# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe real object and armature selection, view locks and Blender's internal clipboard."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy


def measure(case):
    ctx = bpy.context
    area = next(a for a in ctx.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    space = area.spaces.active
    op = case["feature"].split(".")[-1]
    props = case.get("props", {})
    pose = case.get("pose", False)

    def state():
        values = []
        names = []
        if op == "bone_select_menu":
            arm = ctx.object.data
            bones = arm.bones if pose else arm.edit_bones
            names.append(bones.active.name if bones.active else "-")
            for b in bones:
                names.append(b.name)
                if pose:
                    values.append(int(ctx.object.pose.bones[b.name].select))
                else:
                    values.extend([int(b.select), int(b.select_head), int(b.select_tail)])
        elif op == "view_center_lock":
            space.region_3d.update()
            values.extend(space.region_3d.view_matrix.translation)
        elif op == "object_mode_pie_or_toggle":
            names.append(ctx.active_object.mode)
        else:
            for obj in sorted(ctx.scene.objects, key=lambda o: o.name):
                if obj.type != "MESH" and not (case.get("multi") and obj.type == "LIGHT"):
                    continue
                names.extend([obj.name, obj.data.name])
                values.extend([int(obj == ctx.active_object), int(obj.select_get()), *obj.location])
                for vert in getattr(obj.data, "vertices", ()):
                    values.extend(vert.co)
        return names, values

    if case.get("multi"):
        light = bpy.data.objects["Light"]
        light.select_set(True)
        ctx.view_layer.objects.active = light
    if op == "bone_select_menu":
        bpy.ops.object.delete()
        bpy.ops.object.armature_add(enter_editmode=True)
        bones = ctx.object.data.edit_bones
        other = bones.new("Other")
        other.head, other.tail = (.02, 0, 0), (.02, 0, 1)
        bpy.ops.armature.select_all(action="DESELECT")
        bones.active = other
        other.select = other.select_head = other.select_tail = True
        if pose:
            bpy.ops.object.mode_set(mode="POSE")
        ctx.view_layer.update()
        with ctx.temp_override(area=area, region=region):
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
    if op == "select_menu":
        bpy.ops.object.duplicate()
        ctx.object.location.x = .12
        ctx.view_layer.update()
        with ctx.temp_override(area=area, region=region):
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
    if op == "object_mode_pie_or_toggle":
        bpy.ops.object.armature_add()
        if case.get("pose"):
            bpy.ops.object.mode_set(mode="POSE")
    with ctx.temp_override(area=area, region=region):
        if op == "bone_select_menu":
            from bpy_extras.view3d_utils import location_3d_to_region_2d
            from mathutils import Vector
            pos = location_3d_to_region_2d(region, space.region_3d, Vector((0, 0, .5)))
            bpy.ops.view3d.select(location=tuple(map(round, pos)), enumerate=True)
        if op == "select_menu":
            bpy.ops.view3d.select(location=(region.width//2, region.height//2), enumerate=True)
        if op == "view_center_lock":
            space.lock_object = ctx.object
            space.region_3d.update()
            bpy.ops.view3d.view_pan("INVOKE_DEFAULT", type="PANRIGHT")
        if op == "pastebuffer":
            bpy.ops.view3d.copybuffer()
            ctx.object.location.x = 3.25
            ctx.view_layer.update()
        before = state()
        getattr(bpy.ops.view3d, op)(**props)
        if op == "copybuffer":
            ctx.object.location.x = 3.25
            ctx.view_layer.update()
            bpy.ops.view3d.pastebuffer()
        after = state()
        return {"changed": before != after, "names": after[0], "values": after[1]}


def action(case, writer):
    import items
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "result.json")
        command = [bpy.app.binary_path, "-t", "2", "--factory-startup", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(path)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1280x900x24 -dpi 96", *command]
        p = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder, "TMPDIR": folder},
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=80)
        if p.returncode or not path.exists():
            raise RuntimeError(p.stdout.decode(errors="replace")[-550:])
        data = json.loads(path.read_text())
    out = {}
    if data["names"]:
        out["names"] = items.text(data["names"])
    if data["values"]:
        out["values"] = items.values(data["values"], writer, 1)
    return {"out": out, "changed": data["changed"]}


if __name__ == "__main__":
    Path(sys.argv[-1]).write_text(json.dumps(measure(json.loads(sys.argv[-2]))))
    os._exit(0)
