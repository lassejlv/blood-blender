# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python-exit-code 1 -P pkg/blend_ops/tools/check_markers.py -- /tmp/anew"""
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy


def snapshot():
    def markers(xs):
        return [(x.name, x.frame, x.select, x.camera.name if x.camera else None) for x in xs]

    local = bpy.data.objects["Cube"].animation_data.action.pose_markers
    return (markers(bpy.context.scene.timeline_markers), markers(local), local.active.name,
            [(x.name, x.animation_data is not None) for x in sorted(bpy.data.objects, key=lambda x: x.name)])


cube = bpy.data.objects["Cube"]
cube.keyframe_insert("location")
bpy.data.objects["Light"].animation_data_create()
local = cube.animation_data.action.pose_markers
for frame in (3, 8):
    x = local.new(f"Local {frame}")
    x.frame, x.select = frame, frame == 8
shot = bpy.context.scene.timeline_markers.new("Shot", frame=15)
shot.select = True
shot.camera = bpy.data.objects["Camera"]
w = bpy.context.window_manager.windows[0]
area = max(w.screen.areas, key=lambda a: a.width * a.height)
area.ui_type = "DOPESHEET"
area.spaces.active.mode = "ACTION"
with bpy.context.temp_override(window=w, area=area, region=next(r for r in area.regions if r.type == "WINDOW")):
    assert "FINISHED" in bpy.ops.action.markers_make_local()
local.active = local[1]
bpy.context.scene.timeline_markers.new("Scene", frame=12)
with tempfile.TemporaryDirectory() as folder:
    src, dst = (str(Path(folder) / name) for name in ("in.blend", "out.blend"))
    bpy.ops.wm.save_as_mainfile(filepath=src, compress=True)
    before = snapshot()
    subprocess.run([sys.argv[-1], src, dst], check=True)
    bpy.ops.wm.open_mainfile(filepath=dst)
    after = snapshot()
    assert before == after, (before, after)
    print("Scene and action markers, active marker, camera links and empty animation data match exactly.")
