# SPDX-License-Identifier: GPL-3.0-or-later
"""xvfb-run -a blender --factory-startup --python-exit-code 1 -P pkg/anim_edit/region_window.py -- /tmp/anim-checks"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy


def compare(module, name, props, expected):
    region = bpy.context.region
    v = region.view2d
    x1, y1 = v.region_to_view(0, 0)
    x2, y2 = v.region_to_view(region.width - 1, region.height - 1)
    case = dict(id=name, operation="region", feature=f"op.{module}.{name}", props=props,
                window=[x1, x2, y1, y2, region.width - 1, region.height, bpy.context.preferences.system.ui_scale])
    with tempfile.TemporaryDirectory() as folder:
        src = Path(folder) / "cases.jsonl"
        src.write_text(json.dumps(case) + "\n")
        subprocess.run([sys.argv[-1], src, folder], check=True)
        out = json.loads((Path(folder) / "results.jsonl").read_text())
        assert any(expected), (case, "missed the native selection")
        assert out["out"]["selection"]["values"] == expected, (case, expected, out)
        print(f"{module}.{name}: nonempty selection matches exactly", flush=True)


obj = bpy.context.object
for t in (1, 4, 10, 15, 22):
    obj.location = t * .5, -t, 0
    for i in (0, 1):
        obj.keyframe_insert("location", index=i, frame=t)
ad = obj.animation_data
action = ad.action
curves = action.layers[0].strips[0].channelbags[0].fcurves
window = bpy.context.window_manager.windows[0]
area = max(window.screen.areas, key=lambda a: a.width * a.height)
area.ui_type = "DOPESHEET"
area.spaces.active.mode = "ACTION"
with bpy.context.temp_override(window=window, area=area, region=next(r for r in area.regions if r.type == "WINDOW")):
    for f in curves:
        if f.group:
            f.group.show_expanded = True
    bpy.ops.action.view_all()
    reg = bpy.context.region
    x, y = reg.view2d.view_to_region(10, -40, clip=False)
    for name, props in [
        ("clickselect", dict(mouse_x=x, mouse_y=y)),
        ("select_circle", dict(x=x, y=y, radius=35)),
        ("select_lasso", dict(path=[dict(name="", loc=p, time=0) for p in
                                    ((x-35, y-65), (x+40, y-60), (x+40, y+60), (x-35, y+65))])),
    ]:
        for f in curves:
            f.select = False
            for k in f.keyframe_points:
                k.select_control_point = k.select_left_handle = k.select_right_handle = False
        assert "FINISHED" in getattr(bpy.ops.action, name)(**props)
        selection = []
        for f in curves:
            selection.append(int(f.select))
            for k in f.keyframe_points:
                selection.extend(map(int, (k.select_left_handle, k.select_control_point, k.select_right_handle)))
        compare("action", name, props, selection)
ad.action = None
track = ad.nla_tracks.new()
for t in (8, 35):
    strip = track.strips.new(action.name, t, action)
    strip.action_slot = action.slots[0]
    strip.select = False
area.ui_type = "NLA_EDITOR"
with bpy.context.temp_override(window=window, area=area, region=next(r for r in area.regions if r.type == "WINDOW")):
    bpy.ops.nla.view_all()
    x, y = bpy.context.region.view2d.view_to_region(10, -90, clip=False)
    props = dict(mouse_x=x, mouse_y=y)
    assert "FINISHED" in bpy.ops.nla.click_select(**props)
    compare("nla", "click_select", props, [int(v) for s in track.strips for v in (s.select, s.active)])
bpy.ops.wm.quit_blender()
