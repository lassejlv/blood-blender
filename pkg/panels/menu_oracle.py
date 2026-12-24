# SPDX-License-Identifier: GPL-3.0-or-later
"""Drive real menus with window events. The WM search operators' EXEC path is a no-op."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def menu(case, writer):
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
    return {"changed": answer["changed"], "out": {
        "objects": items.text(answer["names"]), "mesh": items.values(answer["mesh"], writer)}}


def run(case, output):
    ctx = bpy.context
    ctx.preferences.view.show_splash = False
    step = 0
    before = set(bpy.data.objects)

    def send(key, char=""):
        ctx.window.event_simulate(type=key, value="PRESS", unicode=char, x=500, y=510)
        ctx.window.event_simulate(type=key, value="RELEASE", x=500, y=510)

    def tick():
        nonlocal step
        try:
            area = next(a for a in ctx.screen.areas if a.type == "VIEW_3D")
            region = next(r for r in area.regions if r.type == "WINDOW")
            with ctx.temp_override(area=area, region=region):
                if step == 0:
                    ctx.window.cursor_warp(500, 510)
                elif step == 1:
                    op = getattr(bpy.ops.wm, case["feature"].split(".")[-1])
                    status = op("INVOKE_DEFAULT", **case.get("props", {}))
                    if status != {"INTERFACE"}:
                        raise RuntimeError(status)
                elif step == 2:
                    if "digit" in case:
                        send(["ONE", "TWO", "THREE"][case["digit"] - 1], str(case["digit"]))
                    for ch in case.get("typed", ""):
                        send("SPACE" if ch == " " else ch.upper(), ch)
                elif step == 3:
                    if "digit" not in case:
                        send("RET")
                else:
                    active = ctx.object
                    mesh = active.data
                    output.write_text(json.dumps({
                        "names": [active.name, mesh.name, *sorted(bpy.data.objects.keys())],
                        "mesh": [len(mesh.vertices), len(mesh.edges), len(mesh.polygons), len(mesh.loops)],
                        "changed": set(bpy.data.objects) != before,
                    }))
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
