# SPDX-License-Identifier: GPL-3.0-or-later
"""Run view3d_select.cc on a real graphics context under Xvfb.

Compare operator completion, selected elements, active object/face, and ordered
history. PASS_THROUGH routes the mouse event onward; it is not a terminal status
in ops.Session, which has no event queue.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy
import bmesh


def run(case):
    area = next(a for a in bpy.context.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    if (region.width, region.height) != (1048, 787):
        raise RuntimeError(f"unexpected region: {region.width}x{region.height}")
    cube = bpy.data.objects["Cube"]
    bpy.data.objects["Camera"].hide_set(True)
    bpy.data.objects["Light"].hide_set(True)
    domain = case.get("domain", "OBJECT")
    op = getattr(bpy.ops.view3d, case["feature"].split(".")[-1])
    args = case.get("props", {})
    if "path" in args:
        args["path"] = [dict(name="", time=0., **p) for p in args["path"]]

    def snapshot():
        result = [int(cube.select_get()), int(bpy.context.active_object == cube)]
        if domain != "OBJECT":
            bm = bmesh.from_edit_mesh(cube.data)
            for elements in (bm.verts, bm.edges, bm.faces):
                result.extend(int(e.select) for e in elements)
            result.append(-1 if bm.faces.active is None else bm.faces.active.index)
            result.append(len(bm.select_history))
            for e in bm.select_history:
                result.extend([int(isinstance(e, bmesh.types.BMEdge)) + 2 * int(isinstance(e, bmesh.types.BMFace)), e.index])
        return result

    with bpy.context.temp_override(area=area, region=region):
        if domain == "OBJECT":
            cube.select_set(case.get("selected", False))
        else:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_mode(type=domain)
            bpy.ops.mesh.select_all(action="SELECT" if case.get("selected") else "DESELECT")
            bmesh.from_edit_mesh(cube.data).faces.active = None
        area.spaces.active.shading.show_xray = case.get("through", False)
        area.spaces.active.region_3d.update()
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
    with bpy.context.temp_override(area=area, region=region):
        before = snapshot()
        status = op(**args)
        after = snapshot()
        return {"changed": before != after, "status": sorted(status - {"PASS_THROUGH"}), "result": after}


def select(case, writer):
    import items
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory, "out.json")
        command = [bpy.app.binary_path, "-t", "2", "--factory-startup", "--gpu-backend", "opengl",
                   "--python-exit-code", "1", "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(path)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1280x900x24 -dpi 96", *command]
        p = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": directory},
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=85)
        if p.returncode or not path.exists():
            raise RuntimeError(p.stdout.decode(errors="replace")[-700:])
        data = json.loads(path.read_text())
    return {"changed": data["changed"], "out": {"selection": items.values(data["result"], writer, 1),
                                                 "status": items.text(data["status"])}}


if __name__ == "__main__":
    Path(sys.argv[-1]).write_text(json.dumps(run(json.loads(sys.argv[-2]))))
    bpy.ops.wm.quit_blender()
