# SPDX-License-Identifier: GPL-3.0-or-later
"""Select a real Outliner row in Blender 5.3.1; background mode never builds its tree."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def collection(case, writer):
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
        "tree": items.text(answer["tree"]), "flags": items.values(answer["flags"], writer)}}


def snapshot(ctx):
    layer = ctx.view_layer
    names = []
    flags = []

    def visit(lc, parent):
        c = lc.collection
        names.extend([c.name, c.color_tag])
        names.append(parent)
        flags.extend([c.hide_viewport, c.hide_render, lc.exclude, lc.holdout, lc.indirect_only, lc.hide_viewport])
        for child in lc.children:
            visit(child, c.name)

    for child in layer.layer_collection.children:
        visit(child, "")
    for obj in sorted(ctx.scene.objects, key=lambda o: o.name):
        kids = obj.instance_collection
        names.extend([obj.name, obj.data.name if obj.data else "", kids.name if kids else ""])
        exists = obj.name in layer.objects
        flags.extend([exists, exists and obj.hide_get(), exists and obj.visible_get(), exists and obj.select_get()])
    home = layer.active_layer_collection.collection
    names.extend(["" if home == ctx.scene.collection else home.name, layer.objects.active.name if layer.objects.active else ""])
    return names, list(map(int, flags))


def run(case, output):
    ctx = bpy.context
    ctx.preferences.view.show_splash = False
    step = 0
    before = None
    adding = case["feature"] == "op.outliner.collection_new"

    def tick():
        nonlocal step, before
        try:
            a = next(a for a in ctx.screen.areas if a.type == "OUTLINER")
            r = next(r for r in a.regions if r.type == "WINDOW")
            with ctx.temp_override(area=a, region=r):
                collection = bpy.data.collections.get("Collection")
                if step == 0:
                    if adding:
                        collection.color_tag = "COLOR_03"
                    nested = bpy.data.collections.new("Nested")
                    collection.children.link(nested)
                    nested.objects.link(bpy.data.objects["Light"])
                    collection.objects.unlink(bpy.data.objects["Light"])
                    if case.get("sibling"):
                        other = bpy.data.collections.new("Other")
                        ctx.scene.collection.children.link(other)
                        other.objects.link(bpy.data.objects["Camera"])
                    ctx.window.cursor_warp(r.x + 89, r.y + r.height - 33)
                elif step == 1:
                    bpy.ops.outliner.item_activate("INVOKE_DEFAULT")
                elif step == 2:
                    if collection not in ctx.selected_ids:
                        raise RuntimeError("No active Collection row")
                    for op in case.get("setup", []):
                        result = getattr(bpy.ops.outliner, op)()
                        if "FINISHED" not in result:
                            raise RuntimeError((op, result))
                    if "active" in case:
                        ctx.view_layer.active_layer_collection = ctx.view_layer.layer_collection.children[case["active"]]
                    step = 3
                    # Object selection sync replaces the Outliner selection on the next redraw.
                    if "collection_objects_select" not in case.get("setup", []):
                        return 0.18
                if step == 3:
                    before = snapshot(ctx)
                    op = case["feature"].split(".")[-1]
                    result = getattr(bpy.ops.outliner, op)(**case.get("props", {}))
                    if "FINISHED" not in result:
                        raise RuntimeError((op, result))
                elif step == 4:
                    tree, flags = snapshot(ctx)
                    output.write_text(json.dumps({"tree": tree, "flags": flags, "changed": (tree, flags) != before}))
                    bpy.ops.wm.quit_blender()
                    return None
            step += 1
            return 0.18
        except Exception:
            traceback.print_exc()
            sys.stderr.flush()
            os._exit(1)

    bpy.app.timers.register(tick, first_interval=0.5)


if __name__ == "__main__":
    run(json.loads(sys.argv[-2]), Path(sys.argv[-1]))
