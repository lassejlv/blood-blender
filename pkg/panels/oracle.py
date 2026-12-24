# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the real Properties buttons. Background Blender has no hovered button."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def button(case, writer):
    import items
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "answer.json"
        command = [bpy.app.binary_path, "--factory-startup", "-t", "2", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(out)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24 -dpi 96", *command]
        result = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": tmp},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=75)
        if result.returncode or not out.exists():
            raise RuntimeError(result.stdout.decode(errors="replace")[-800:])
        answer = json.loads(out.read_text())
    return {"changed": answer["changed"], "out": {
        "button": items.text(answer["button"]), "transform": items.values(answer["transform"], writer)}}


def run(case, output):
    ctx = bpy.context
    ctx.preferences.view.show_splash = False
    ready = False
    tab = case.get("tab", "OBJECT")
    offset = 250 if tab == "MATERIAL" else 90

    def shader():
        if tab == "WORLD":
            return ctx.scene.world.node_tree.nodes["Background"]
        return ctx.object.active_material.node_tree.nodes["Principled BSDF"]

    def transform():
        if tab != "OBJECT":
            node = shader()
            return [*node.inputs[0].default_value, node.inputs[1].default_value,
                    *([node.inputs[2].default_value] if tab == "MATERIAL" else [])]
        objects = [ctx.object] + [bpy.data.objects[name] for name in case.get("others", {})]
        return [x for ob in objects for vector in (ob.location, ob.rotation_euler, ob.scale) for x in vector]

    def tick():
        nonlocal ready, offset
        try:
            area = next(a for a in ctx.screen.areas if a.type == "PROPERTIES")
            region = next(r for r in area.regions if r.type == "WINDOW")
            with ctx.temp_override(area=area, region=region):
                if not ready:
                    area.spaces.active.context = tab
                    if tab != "OBJECT":
                        shader().inputs[1].default_value = case["start"]
                    for k, v in case.get("initial", {}).items():
                        setattr(ctx.object, k, v)
                    for name, props in case.get("others", {}).items():
                        ob = bpy.data.objects[name]
                        for k, v in props.items():
                            setattr(ob, k, v)
                        ob.select_set(name in case["selected"])
                    ready = True
                elif bpy.ops.ui.copy_data_path_button.poll():
                    bpy.ops.ui.copy_data_path_button()
                    if ctx.window_manager.clipboard == case["path"]:
                        before = transform()
                        op = case["feature"].split(".")[-1]
                        ctx.window_manager.clipboard = "before"
                        status = getattr(bpy.ops.ui, op)(**case["props"])
                        copied = ctx.window_manager.clipboard
                        output.write_text(json.dumps({
                            "button": [*sorted(status), copied],
                            "transform": transform(),
                            "changed": before != transform() or copied != "before",
                        }))
                        bpy.ops.wm.quit_blender()
                        return None
                if offset >= region.height:
                    raise RuntimeError(f"No {tab} button at {case['path']}")
                ctx.window.cursor_warp(region.x + int(region.width * 0.62), region.y + region.height - offset)
                offset += 10
            return 0.10
        except Exception:
            traceback.print_exc()
            sys.stderr.flush()
            os._exit(1)

    bpy.app.timers.register(tick, first_interval=0.5)


if __name__ == "__main__":
    run(json.loads(sys.argv[-2]), Path(sys.argv[-1]))
