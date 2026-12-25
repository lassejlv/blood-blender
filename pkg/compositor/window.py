# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs a Viewer node in the real Blender, on a screen that only exists in memory."""
import json
import os
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import bpy


def run(case):
    """In the Blender that parity started, which has no window."""
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "answer.json"
        command = [bpy.app.binary_path, "--factory-startup", "-t", "2", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps([case, sys.path[:4]]), str(out)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1280x800x24 -dpi 96", *command]
        ran = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        if not out.exists():
            raise RuntimeError(ran.stdout.decode(errors="replace")[-900:])
        return json.loads(out.read_text())


def steps(case):
    import oracle
    scene = bpy.context.scene
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 48, 36, 75
    c = oracle.comp.Cases()
    viewer = c.node("CompositorNodeViewer")
    if "image" in case:
        image = c.image(oracle.source(case["image"], case.get("vary_alpha", False)))
        if "transform" in case:
            image = c.node("CompositorNodeTransform", case["transform"], {"Image": image}).outputs[0]
        c.tree.links.new(image, viewer.inputs[0])
    else:
        viewer.inputs[0].default_value = case["color"]
    c.tree.nodes.active = viewer
    area = max(bpy.context.screen.areas, key=lambda a: a.width * a.height)
    area.type = "NODE_EDITOR"
    area.ui_type = "CompositorNodeTree"
    space = area.spaces.active
    space.node_tree = c.tree
    space.show_backdrop = True
    yield
    viewer.inputs[0].default_value = viewer.inputs[0].default_value[:]
    c.tree.update_tag()
    last = None
    for _ in range(100):
        yield
        found = bpy.data.images.get("Viewer Node")
        if not found or not found.has_data:
            continue
        now = [list(found.size), list(found.pixels)]
        # The first picture is a placeholder, and the compositor works beside the window.
        if now == last and found.size[0] != 256:
            return {"size": now[0], "pixels": now[1]}
        last = now
    raise RuntimeError("the Viewer shows nothing")


def main():
    (case, paths), answer = json.loads(sys.argv[-2]), Path(sys.argv[-1])
    sys.path[:0] = [str(Path(__file__).resolve().parent), *paths]
    bpy.context.preferences.view.show_splash = False
    doing = steps(case)

    def tick():
        try:
            next(doing)
            return 0.05
        except StopIteration as end:
            answer.write_text(json.dumps(end.value))
        except Exception:
            traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)

    bpy.app.timers.register(tick, first_interval=0.5)


if __name__ == "__main__":
    main()
