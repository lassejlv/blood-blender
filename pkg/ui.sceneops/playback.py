# SPDX-License-Identifier: GPL-3.0-or-later
"""Sample playback transitions synchronously, before the first timer event.

animation_cancel only returns the window-system PASS_THROUGH routing flag.
The registry has no event propagation, so compare the resulting frame and
playback state rather than assigning a synthetic completion result.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy


def run(case):
    scene = bpy.context.scene
    for time in case.get("keys", []):
        bpy.context.object.keyframe_insert(data_path="location", frame=time)
    scene.frame_set(case.get("frame", 51))
    if case.get("playing"):
        bpy.ops.screen.animation_play()
        scene.frame_set(case.get("later", 85))

    def state():
        return [scene.frame_current, scene.frame_subframe, int(bpy.context.screen.is_animation_playing)]

    before = state()
    op = getattr(bpy.ops.screen, case["feature"].split(".")[-1])
    status = op(**case.get("props", {}))
    after = state()
    return {"changed": before != after, "status": sorted(status), "state": after}


def playback(case, writer):
    import items
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "out.json")
        command = [bpy.app.binary_path, "-t", "2", "--factory-startup", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(path)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", *command]
        process = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder},
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=75)
        if process.returncode or not path.exists():
            raise RuntimeError(process.stdout.decode(errors="replace")[-550:])
        data = json.loads(path.read_text())
    out = {"state": items.values(data["state"], writer, 3)}
    if case["feature"] != "op.screen.animation_cancel":
        out["status"] = items.text(data["status"])
    return {"out": out, "changed": data["changed"]}


if __name__ == "__main__":
    Path(sys.argv[-1]).write_text(json.dumps(run(json.loads(sys.argv[-2]))))
    bpy.ops.wm.quit_blender()
