# SPDX-License-Identifier: GPL-3.0-or-later
"""The driver entries in the menu of a real button, and dropping a material on a slot."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def driver(case, writer):
    import items
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "answer.json"
        command = [bpy.app.binary_path, "--factory-startup", "-t", "2", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(out)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24 -dpi 96", *command]
        result = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": tmp, "TMPDIR": tmp},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=75)
        if result.returncode or not out.exists():
            raise RuntimeError(result.stdout.decode(errors="replace")[-800:])
        lines = json.loads(out.read_text())
    return {"changed": True, "out": {"drivers": items.text(lines)}}


def material(case, writer):
    import items
    bpy.ops.wm.read_factory_settings(use_empty=False)
    cube = bpy.data.objects["Cube"]
    cube.data.materials.append(None)
    cube.material_slots[1].link = case.get("link", "DATA")
    paint = bpy.data.materials.new("Paint")
    slot = case["slot"]
    with bpy.context.temp_override(object=cube, material_slot=cube.material_slots[slot]):
        result = bpy.ops.ui.drop_material(session_uid=paint.session_uid)
    if result != {"FINISHED"}:
        raise RuntimeError(result)
    name = lambda m: m.name if m else "-"
    return {"changed": True, "out": {"drivers": items.text(
        [*(name(s.material) for s in cube.material_slots), "data", *(name(m) for m in cube.data.materials)])}}


def describe():
    out = []
    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        anim = ob.animation_data
        for f in sorted(anim.drivers if anim else [], key=lambda f: (f.data_path, f.array_index)):
            words = [ob.name, f"{f.data_path}[{f.array_index}]", f.driver.type, f.driver.expression]
            for v in f.driver.variables:
                target = v.targets[0]
                words.extend([v.name, v.type, target.id.name if target.id else "-", target.data_path])
            out.append(" ".join(words))
    return out


def run(case, output):
    ctx = bpy.context
    ctx.preferences.view.show_splash = False
    offset = 90
    ready = False

    def tick():
        nonlocal ready, offset
        try:
            area = next(a for a in ctx.screen.areas if a.type == "PROPERTIES")
            region = next(r for r in area.regions if r.type == "WINDOW")
            with ctx.temp_override(area=area, region=region):
                if not ready:
                    area.spaces.active.context = "OBJECT"
                    for name, path, index, text in case.get("drivers", []):
                        bpy.data.objects[name].driver_add(path, index).driver.expression = text
                    for name, path in case.get("keyed", []):
                        bpy.data.objects[name].keyframe_insert(path)
                    for name in case.get("selected", []):
                        bpy.data.objects[name].select_set(True)
                    ready = True
                elif bpy.ops.ui.copy_data_path_button.poll():
                    bpy.ops.ui.copy_data_path_button()
                    if ctx.window_manager.clipboard == case["path"]:
                        op = case["feature"].split(".")[-1]
                        status = getattr(bpy.ops.ui, op)(**case.get("props", {}))
                        if status != {"FINISHED"}:
                            raise RuntimeError(status)
                        if op == "copy_as_driver_button":
                            bpy.ops.anim.paste_driver_button()
                        output.write_text(json.dumps(describe()))
                        bpy.ops.wm.quit_blender()
                        return None
                if offset >= region.height:
                    raise RuntimeError(f"No button at {case['path']}")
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
