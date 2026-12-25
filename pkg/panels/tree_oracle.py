# SPDX-License-Identifier: GPL-3.0-or-later
"""Read every row of the real Outliner in Blender 5.3.1; background mode never builds its tree."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def tree(case, writer):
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
        "rows": items.text(answer["rows"]), "selected": items.text(answer["selected"]),
        "objects": items.text(answer["objects"]), "first": items.values([answer["first"]], writer)}}


def furnish(ctx, kind):
    """The scenes are the ones that verify_tree.blood sets up."""
    # The rows follow the selection only after it was set once.
    bpy.data.objects["Cube"].select_set(True)
    if kind == "default":
        return
    home = bpy.data.collections["Collection"]
    cube, light, camera = (bpy.data.objects[n] for n in ("Cube", "Light", "Camera"))
    if kind == "rich":
        nested = bpy.data.collections.new("Nested")
        home.children.link(nested)
        nested.objects.link(light)
        home.objects.unlink(light)
        light.parent = cube
        child = bpy.data.objects.new("Child", cube.data)
        home.objects.link(child)
        child.parent = cube
        cube.data.materials.append(None)
        cube.material_slots[1].link = "OBJECT"
        cube.material_slots[1].material = bpy.data.materials.new("Paint")
        cube.constraints.new("COPY_LOCATION").target = camera
        cube.constraints.new("LIMIT_SCALE")
        cube.modifiers.new("Array", "ARRAY")
        cube.modifiers.new("Boolean", "BOOLEAN").object = camera
        for name in ("Group 10", "Group 2", "arm"):
            cube.vertex_groups.new(name=name)
        cube.animation_data_create().action = bpy.data.actions.new("Turn")
        instance = bpy.data.objects.new("Instance", None)
        ctx.scene.collection.objects.link(instance)
        instance.instance_type = "COLLECTION"
        instance.instance_collection = nested
        var = camera.driver_add("location", 0).driver.variables.new()
        var.targets[0].id = cube
        return
    view = next(a for a in ctx.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in view.regions if r.type == "WINDOW")
    with ctx.temp_override(area=view, region=region):
        bpy.ops.object.armature_add(location=(0, 0, 0))
        bpy.ops.object.mode_set(mode="EDIT")
        data = ctx.object.data
        for name, parent in (("Tip", "Bone"), ("Side", "Bone"), ("Free", None)):
            bone = data.edit_bones.new(name)
            bone.head, bone.tail = (0, 0, 1), (0, 0, 2)
            bone.parent = data.edit_bones[parent] if parent else None
        bpy.ops.object.mode_set(mode="POSE" if kind == "pose" else "OBJECT")
        bones = data.collections["Bones"] if "Bones" in data.collections else data.collections.new("Bones")
        data.collections.new("Inner", parent=bones)
        if kind == "pose":
            ctx.object.pose.bones["Tip"].constraints.new("LIMIT_SCALE")


def ids(ctx):
    return [f"{x.id_type} {x.name}" for x in ctx.selected_ids]


def rows(ctx, region):
    """The data-block of each row, found by selecting one row after the other."""
    out = []
    view = region.view2d
    misses = 0
    bpy.ops.outliner.select_all(action="DESELECT")
    height = 20
    while True:
        y = view.view_to_region(0, -height * (len(out) + 0.5), clip=False)[1]
        bpy.ops.outliner.select_box(xmin=0, xmax=400, ymin=y, ymax=y, wait_for_input=False, mode="SET")
        found = ids(ctx)
        # Rows that are no data-block select nothing, so the end is where nothing follows.
        if not found:
            misses += 1
            if misses > 12:
                break
            out.append("-")
            continue
        misses = 0
        out.append(found[0])
    # Rows at the end that are no data-block count too. The view stops at the last row, and shows eight.
    for _ in range(20):
        bpy.ops.outliner.scroll_page(up=False)
    height = round(-view.region_to_view(0, 0)[1] / height)
    return out[:len(out) - misses + 1] + ["-"] * max(0, height - len(out) + misses - 1 if height > 8 else 0)


def run(case, output):
    ctx = bpy.context
    ctx.preferences.view.show_splash = False
    steps = [*case.get("setup", []), [case["feature"].split(".")[-1], case.get("props", {})]]
    state = {"step": -1, "before": None}

    def look(region):
        top = region.view2d.region_to_view(0, region.height)[1]
        return ids(ctx), sorted(o.name for o in ctx.view_layer.objects if o.select_get()), max(0, round(-top / 20))

    def tick():
        try:
            a = next(a for a in ctx.screen.areas if a.type == "OUTLINER")
            r = next(r for r in a.regions if r.type == "WINDOW")
            with ctx.temp_override(area=a, region=r):
                step = state["step"]
                if step == -1:
                    if r.height != 163:
                        raise RuntimeError(f"The Outliner is {r.height} pixels high")
                    furnish(ctx, case.get("scene", "default"))
                elif step < len(steps):
                    name, props = steps[step]
                    if step == len(steps) - 1 and "active" in case:
                        ctx.view_layer.objects.active = bpy.data.objects[case["active"]]
                    result = getattr(bpy.ops.outliner, name)(**props)
                    if "FINISHED" not in result:
                        raise RuntimeError((name, result))
                else:
                    selected, objects, first = look(r)
                    output.write_text(json.dumps({
                        "changed": True, "selected": selected, "objects": objects, "first": first, "rows": rows(ctx, r)}))
                    bpy.ops.wm.quit_blender()
                    return None
            state["step"] += 1
            return 0.25
        except Exception:
            traceback.print_exc()
            sys.stderr.flush()
            os._exit(1)

    bpy.app.timers.register(tick, first_interval=0.6)


if __name__ == "__main__":
    run(json.loads(sys.argv[-2]), Path(sys.argv[-1]))
