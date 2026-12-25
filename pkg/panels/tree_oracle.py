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
        result = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": tmp, "TMPDIR": tmp},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=75)
        if result.returncode or not out.exists():
            raise RuntimeError(result.stdout.decode(errors="replace")[-800:])
        answer = json.loads(out.read_text())
    if case.get("tall"):  # Growing and shrinking scrolls the rows, so only the scene is compared.
        return {"changed": answer["changed"], "out": {"objects": items.text(answer["objects"]), "state": items.text(answer["state"])}}
    return {"changed": answer["changed"], "out": {
        "rows": items.text(answer["rows"]), "selected": items.text(answer["selected"]),
        "objects": items.text(answer["objects"]), "state": items.text(answer["state"]), "first": items.values([answer["first"]], writer)}}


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
    if kind == "stack":
        cube.constraints.new("COPY_LOCATION")
        cube.constraints.new("LIMIT_SCALE")
        for _ in range(2):
            cube.modifiers.new("Array", "ARRAY")
        turn = bpy.data.actions.new("Turn")
        for ob in (cube, light):
            ob.animation_data_create().action = turn
        cube.driver_add("location", 0)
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
        bpy.ops.object.mode_set(mode={"pose": "POSE", "edit": "EDIT"}.get(kind, "OBJECT"))
        bones = data.collections["Bones"] if "Bones" in data.collections else data.collections.new("Bones")
        data.collections.new("Inner", parent=bones)
        if kind == "edit":
            for bone in data.edit_bones:
                bone.select = bone.select_head = bone.select_tail = False
        if kind == "pose":
            for bone in ctx.object.pose.bones:
                bone.select = False
            ctx.object.pose.bones["Tip"].constraints.new("LIMIT_SCALE")


def describe(ctx):
    """What the operators can change, a line for each data-block."""
    out = []
    layer = ctx.view_layer
    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        here = ob.name in layer.objects
        anim = ob.animation_data
        stacks = [ob.constraints, *(b.constraints for b in (ob.pose.bones if ob.pose else []))]
        out.append(" ".join([
            "object", ob.name, str(int(ob.use_fake_user)), "hidden" if here and ob.hide_get() else "-", ob.parent.name if ob.parent else "-",
            ob.data.name if ob.data else "-", ob.instance_collection.name if ob.instance_collection else "-",
            "in", *sorted(c.name for c in ob.users_collection if c != ctx.scene.collection),
            "constraints", *(f"{c.name}:{int(c.enabled)}" for s in stacks for c in s),
            "modifiers", *(f"{m.name}:{int(m.show_viewport)}{int(m.show_render)}" for m in ob.modifiers),
            "slots", *(s.material.name if s.material else "-" for s in ob.material_slots if s.link == "OBJECT"),
            "action", anim.action.name if anim and anim.action else "-", "drivers", str(len(anim.drivers) if anim else 0)]))
    for ob in sorted((o for o in bpy.data.objects if o.type == "ARMATURE"), key=lambda o: o.name):
        if ob.mode == "POSE":
            out.extend(f"pose {b.name} {int(b.select)}{int(b.hide)}" for b in ob.pose.bones)
        else:
            # Python does not show whether a bone is selected outside of edit and pose mode.
            out.extend(f"bone {b.name} {int(getattr(b, 'select', False))}{int(b.hide)}" for b in (ob.data.edit_bones if ob.mode == "EDIT" else ob.data.bones))
    for mesh in sorted(bpy.data.meshes, key=lambda m: m.name):
        out.append(" ".join(["mesh", mesh.name, str(len(mesh.vertices)), *(m.name if m else "-" for m in mesh.materials)]))
    for blocks in (bpy.data.collections, bpy.data.materials, bpy.data.actions):
        for x in sorted((b for b in blocks if b.name != "Dots Stroke"), key=lambda b: b.name):
            out.append(" ".join([x.id_type.lower(), x.name, str(int(x.use_fake_user))]))
    hidden = []

    def visit(lc):
        for child in lc.children:
            hidden.append(f"layer {child.name} {int(child.hide_viewport)}")
            visit(child)

    visit(layer.layer_collection)
    home = layer.active_layer_collection.collection
    active = layer.objects.active
    return [*out, *hidden, "home " + ("-" if home == ctx.scene.collection else home.name), "active " + (active.name if active else "-")]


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
    if case.get("tall"):  # A click needs a row that is in view, so the Outliner takes the whole window meanwhile.
        steps = [["maximize", 0], *steps, ["maximize", 0]]
    state = {"step": -1}

    def look(region):
        top = region.view2d.region_to_view(0, region.height)[1]
        return ids(ctx), sorted(o.name for o in ctx.view_layer.objects if o.select_get()), max(0, round(-top / 20))

    def tick():
        try:
            a = next(a for a in ctx.screen.areas if a.type == "OUTLINER")
            r = next(r for r in a.regions if r.type == "WINDOW")
            with ctx.temp_override(area=a, region=r):
                step = state["step"]
                if state.pop("click", False):
                    result = bpy.ops.outliner.item_activate("INVOKE_DEFAULT")
                    if "FINISHED" not in result:
                        raise RuntimeError(("click", steps[step], result))
                    state["step"] += 1
                    return 0.25
                if step == -1:
                    if r.height != 163:
                        raise RuntimeError(f"The Outliner is {r.height} pixels high")
                    furnish(ctx, case.get("scene", "default"))
                elif step < len(steps):
                    name, props = steps[step]
                    if step == len(steps) - 1 and "active" in case:
                        ctx.view_layer.objects.active = bpy.data.objects[case["active"]]
                    if name == "pick":
                        for i, row in enumerate(props):
                            y = r.height - 10 - 20 * row
                            bpy.ops.outliner.select_box(xmin=0, xmax=200, ymin=y, ymax=y, wait_for_input=False, mode="ADD" if i else "SET")
                        result = {"FINISHED"}
                    elif name == "maximize":
                        result = bpy.ops.screen.screen_full_area()
                    elif name == "click":
                        row, depth = props
                        ctx.window.cursor_warp(r.x + 20 * depth + 50, r.y + r.height - 10 - 20 * row)
                        state["click"] = True
                        return 0.25
                    else:
                        if name == "id_remap":
                            blocks = bpy.data.materials if props["id_type"] == "MATERIAL" else bpy.data.objects
                            props = {**props, **{k: blocks[props[k]].session_uid for k in ("old_id", "new_id")}}
                        result = getattr(bpy.ops.outliner, name)(**props)
                    if "FINISHED" not in result:
                        raise RuntimeError((name, result))
                elif step < len(steps) + 4:
                    # Not every operator has the tree built again.
                    a.tag_redraw()
                else:
                    selected, objects, first = look(r)
                    lines = describe(ctx)
                    output.write_text(json.dumps({
                        "changed": True, "selected": selected, "objects": objects, "state": lines, "first": first, "rows": rows(ctx, r)}))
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
