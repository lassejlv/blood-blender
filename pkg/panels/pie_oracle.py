# SPDX-License-Identifier: GPL-3.0-or-later
"""Open the real pie menus and take an entry with a number key."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def pie(case, writer):
    import items
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "answer.json"
        command = [bpy.app.binary_path, "--factory-startup", "--enable-event-simulate", "-t", "2",
                   "--python-exit-code", "1", "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(output)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24 -dpi 96", *command]
        result = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": tmp},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=75)
        if result.returncode or not output.exists():
            raise RuntimeError(result.stdout.decode(errors="replace")[-800:])
        answer = json.loads(output.read_text())
    return {"changed": answer["before"] != answer["after"], "out": {"scene": items.text(answer["after"])}}


def describe(ctx, space):
    tools = ctx.scene.tool_settings
    place = lambda v: " ".join(f"{x + 0.0:.3f}" for x in v)
    quat = space.region_3d.view_rotation
    return [f"cursor {place(ctx.scene.cursor.location)}", *(f"{o.name} {place(o.location)}" for o in sorted(ctx.scene.objects, key=lambda o: o.name)),
            f"pivot {tools.transform_pivot_point} {tools.use_transform_pivot_point_align}", f"falloff {tools.proportional_edit_falloff}",
            f"orientation {ctx.scene.transform_orientation_slots[0].type}", f"shading {space.shading.type}", f"camera {space.region_3d.view_perspective == 'CAMERA'}",
            *([] if space.region_3d.view_perspective == "CAMERA" else [f"view {place(quat if quat.w > 0 or (quat.w == 0 and quat.x > 0) else -quat)}"])]


def run(case, output):
    ctx = bpy.context
    ctx.preferences.view.show_splash = False
    step = 0
    before = None

    def send(key, char=""):
        ctx.window.event_simulate(type=key, value="PRESS", unicode=char, x=500, y=510)
        ctx.window.event_simulate(type=key, value="RELEASE", x=500, y=510)

    def tick():
        nonlocal step, before
        try:
            area = next(a for a in ctx.screen.areas if a.type == "VIEW_3D")
            region = next(r for r in area.regions if r.type == "WINDOW")
            with ctx.temp_override(area=area, region=region):
                if step == 0:
                    ctx.window.cursor_warp(500, 510)
                    ctx.preferences.view.smooth_view = 0
                    ctx.scene.cursor.location = (0.3, 1.2, -2.6)
                    bpy.data.objects["Cube"].location = (1.25, 2, 3)
                    bpy.data.objects["Light"].select_set(True)
                elif step == 1:
                    before = describe(ctx, area.spaces.active)
                    status = bpy.ops.wm.call_menu_pie("INVOKE_DEFAULT", name=case["props"]["name"])
                    if status != {"INTERFACE"}:
                        raise RuntimeError(status)
                elif step == 2:
                    send(["ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE", "ZERO"][case["digit"] - 1], str(case["digit"] % 10))
                elif step == 4:
                    output.write_text(json.dumps({"before": before, "after": describe(ctx, area.spaces.active)}))
                    bpy.ops.wm.quit_blender()
                    return None
            step += 1
            return 0.35
        except Exception:
            traceback.print_exc()
            sys.stderr.flush()
            os._exit(1)

    bpy.app.timers.register(tick, first_interval=0.6)


if __name__ == "__main__":
    run(json.loads(sys.argv[-2]), Path(sys.argv[-1]))
