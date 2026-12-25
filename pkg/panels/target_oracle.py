# SPDX-License-Identifier: GPL-3.0-or-later
"""Buttons that name an object or a bone, and custom properties, under a real pointer."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback
import webbrowser

import bpy


def target(case, writer):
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
        before, after, links = json.loads(out.read_text())
    return {"changed": before != after or bool(links), "out": {"scene": items.text(after), "links": items.text(links)}}


def furnish(case):
    """The scene is the one that verify_target.blood sets up."""
    cube = bpy.context.object
    bpy.ops.object.armature_add(location=(3, 0, 0))
    rig = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT")
    for name in ("arm", "hand"):
        bone = rig.data.edit_bones.new(name)
        bone.head, bone.tail = (0, 0, 1), (0, 0, 2)
    bpy.ops.object.mode_set(mode="OBJECT")
    shelf = rig.data.collections.new("Hidden")
    for c in list(rig.data.collections):
        c.unassign(rig.data.bones["hand"])
    shelf.assign(rig.data.bones["hand"])
    shelf.is_visible = False
    rig.pose.bones["hand"].hide = True
    bpy.ops.object.select_all(action="DESELECT")
    cube.select_set(True)
    for name in case.get("selected", []):
        bpy.data.objects[name].select_set(True)
    bpy.context.view_layer.objects.active = cube
    con = cube.constraints.new("COPY_LOCATION")
    con.target = bpy.data.objects[case.get("target", "Armature")]
    con.subtarget = case.get("subtarget", "")
    con.influence = 0
    cube["tag"] = case.get("tag", 3)


def describe():
    cube, rig = bpy.data.objects["Cube"], bpy.data.objects["Armature"]
    con = cube.constraints[0]
    active = rig.data.bones.active
    return [f"active {bpy.context.view_layer.objects.active.name}", *(f"selected {o.name}" for o in sorted(bpy.data.objects, key=lambda o: o.name) if o.select_get()),
            f"mode {rig.mode}", f"bone {active.name if active and rig.mode == 'POSE' else '-'}", *(f"{b.name} {b.select if rig.mode == 'POSE' else '-'} {b.hide}" for b in sorted(rig.pose.bones, key=lambda b: b.name)),
            *(f"{c.name} {c.is_visible}" for c in rig.data.collections), f"target {con.target.name if con.target else '-'} {con.subtarget}", f"tag {cube['tag']} default {cube.id_properties_ui('tag').as_dict().get('default')}"]


def run(case, output):
    ctx = bpy.context
    ctx.preferences.view.show_splash = False
    offset = 40
    ready = False
    links = []
    webbrowser.open = links.append
    if case["tab"] == "OBJECT":
        for name in dir(bpy.types):
            if name.startswith("OBJECT_PT_") and name not in {"OBJECT_PT_context_object", "OBJECT_PT_custom_props", "OBJECT_PT_transform"}:
                bpy.utils.unregister_class(getattr(bpy.types, name))
        panel = bpy.types.OBJECT_PT_custom_props
        bpy.utils.unregister_class(panel)
        panel.bl_options = set()
        bpy.utils.register_class(panel)

    def tick():
        nonlocal ready, offset
        try:
            area = next(a for a in ctx.screen.areas if a.type == "PROPERTIES")
            region = next(r for r in area.regions if r.type == "WINDOW")
            if not ready:
                furnish(case)
                area.spaces.active.context = case["tab"]
                ready = True
                return 0.3
            with ctx.temp_override(area=area, region=region):
                if bpy.ops.ui.copy_data_path_button.poll():
                    bpy.ops.ui.copy_data_path_button()
                    if ctx.window_manager.clipboard == case["path"]:
                        before = describe()
                        _, area_name, name = case["feature"].split(".")
                        status = getattr(getattr(bpy.ops, area_name), name)()
                        if status != {"FINISHED"}:
                            raise RuntimeError(status)

                        def finish():
                            output.write_text(json.dumps([before, describe(), links]))
                            bpy.ops.wm.quit_blender()
                        bpy.app.timers.register(finish, first_interval=0.3)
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
