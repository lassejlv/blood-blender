# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the filter and pin operators in their real editor regions."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def editor(case, writer):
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
    return {"changed": answer["changed"], "out": {"editor": items.text(answer["state"])}}


def run(case, output):
    ctx = bpy.context
    ctx.preferences.view.show_splash = False
    _, editor, operator = case["feature"].split(".")
    kind = {"buttons": "PROPERTIES", "outliner": "OUTLINER", "wm": "PROPERTIES", "preferences": "PREFERENCES"}[editor]
    field = "filter_text" if editor == "outliner" else "search_filter"
    step = 0
    before = None
    status = None

    def state(space):
        if operator == "properties_context_change":
            return [space.context]
        if operator == "toggle_pin":
            pinned = space.pin_id
            return [str(space.use_pin_id), pinned.bl_rna.identifier if pinned else "", pinned.name if pinned else ""]
        return [getattr(space, field)]

    def tick():
        nonlocal step, before, status
        try:
            if kind == "PREFERENCES" and step == 0:
                next(a for a in ctx.screen.areas if a.type == "VIEW_3D").type = kind
            area = next(a for a in ctx.screen.areas if a.type == kind)
            region = next(r for r in area.regions if r.type == "WINDOW")
            space = area.spaces.active
            x, y = region.x + region.width // 2, region.y + region.height // 2
            with ctx.temp_override(area=area, region=region):
                if step == 0:
                    ctx.window.cursor_warp(x, y)
                    if "tab" in case:
                        space.context = case["tab"]
                    if "initial" in case:
                        setattr(space, field, case["initial"])
                elif step == 1:
                    if case.get("pinned"):
                        bpy.ops.buttons.toggle_pin()
                elif step == 2:
                    before = state(space)
                    status = getattr(getattr(bpy.ops, editor), operator)(**case.get("props", {}))
                elif step == 3:
                    for ch in case.get("typed", ""):
                        ctx.window.event_simulate(type=ch.upper(), value="PRESS", unicode=ch, x=x, y=y)
                        ctx.window.event_simulate(type=ch.upper(), value="RELEASE", x=x, y=y)
                elif step == 4 and "typed" in case:
                    for value in ("PRESS", "RELEASE"):
                        ctx.window.event_simulate(type="RET", value=value, x=x, y=y)
                else:
                    after = state(space)
                    output.write_text(json.dumps({"state": [*sorted(status), *after], "changed": before != after}))
                    bpy.ops.wm.quit_blender()
                    return None
            step += 1
            return 0.3
        except Exception:
            traceback.print_exc()
            sys.stderr.flush()
            os._exit(1)

    bpy.app.timers.register(tick, first_interval=0.6)


if __name__ == "__main__":
    run(json.loads(sys.argv[-2]), Path(sys.argv[-1]))
