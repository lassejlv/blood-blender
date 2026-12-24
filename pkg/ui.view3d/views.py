# SPDX-License-Identifier: GPL-3.0-or-later
"""Actual 5.3.1 camera, view lock and local-view operations in the startup file."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy


def measure(case):
    a = next(x for x in bpy.context.screen.areas if x.type == "VIEW_3D")
    r = next(x for x in a.regions if x.type == "WINDOW")
    space = a.spaces.active
    rv = space.region_3d
    cube, light, camera = (bpy.data.objects[x] for x in ("Cube", "Light", "Camera"))
    bpy.context.preferences.view.smooth_view = 0
    name = case["feature"].split(".")[-1]

    def snapshot():
        state = [int(space.lock_object == cube), int(space.local_view is not None),
                 int(bpy.context.view_layer.objects.active == cube), int(rv.view_perspective == "CAMERA")]
        for obj in (cube, light, camera):
            state.extend([int(obj.select_get()), int(obj.visible_get(viewport=space))])
        if name == "dolly":
            state.extend([*rv.view_location, rv.view_distance, *rv.view_rotation])
        if name == "drop_world":
            state.append(int(bpy.context.scene.world.name == "Studio"))
        if name in ("render_border", "clear_render_border"):
            state.extend([int(space.use_render_border), space.render_border_min_x, space.render_border_min_y,
                          space.render_border_max_x, space.render_border_max_y])
        if name == "camera_to_view":
            state.extend(f for row in camera.matrix_world for f in row)
            state.extend([*camera.location, *camera.rotation_euler, *camera.scale])
        return state

    with bpy.context.temp_override(area=a, region=r):
        if name == "drop_world":
            bpy.data.worlds.new("Studio")
        if name in ("render_border", "clear_render_border"):
            if (r.width, r.height) != (1048, 787):
                raise RuntimeError(f"unexpected region size {r.width}x{r.height}")
            if name == "clear_render_border":
                bpy.ops.view3d.render_border(xmin=125, ymin=75, xmax=775, ymax=610)
        if case.get("lock"):
            space.lock_object = cube
        if case.get("local"):
            light.select_set(True)
            bpy.ops.view3d.localview(frame_selected=False)
            light.select_set(False)
        if case.get("protect"):
            camera.lock_location[1] = True
        if case.get("axis"):
            bpy.ops.view3d.view_axis(type=case["axis"])
        rv.update()
        before = snapshot()
        status = getattr(bpy.ops.view3d, name)(**case.get("props", {}))
        bpy.context.view_layer.update()
        after = snapshot()
    return {"changed": before != after, "status": sorted(status), "data": after}


def view(case, writer):
    import items
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder, "result.json")
        command = [bpy.app.binary_path, "-t", "2", "--factory-startup", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(output)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1280x900x24 -dpi 96", *command]
        child = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder},
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=75)
        if child.returncode or not output.exists():
            raise RuntimeError(child.stdout.decode(errors="replace")[-550:])
        data = json.loads(output.read_text())
    return {"changed": data["changed"], "out": {"state": items.values(data["data"], writer, 1),
                                                 "status": items.text(data["status"])}}


if __name__ == "__main__":
    Path(sys.argv[-1]).write_text(json.dumps(measure(json.loads(sys.argv[-2]))))
    bpy.ops.wm.quit_blender()
