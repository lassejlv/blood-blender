# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs a case of oracle.py in a Blender of its own, which starts fresh, and in a window when something has to be
drawn. The window is on a screen that only exists in memory."""
import json
import os
import subprocess
import sys
import tempfile
import traceback

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))


def run(case, w, window=False):
    """In the Blender that parity started."""
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "answer.json")
        command = [bpy.app.binary_path, *([] if window else ["-b"]), "--factory-startup", "-t", "2", "--python-exit-code", "1",
                   "-P", os.path.abspath(__file__), "--", json.dumps([case, sys.path[:4]]), out]
        if window and sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24 -dpi 96", *command]
        ran = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        if not os.path.exists(out):
            raise RuntimeError(ran.stdout.decode(errors="replace")[-900:])
        with open(out) as f:
            answer = json.load(f)
    for item in answer["out"].values():
        if "values" in item:
            item["values"] = w.array(item["values"])
    return answer


class Plain:
    """Takes the place of the writer until the answer is back."""

    def array(self, values, kind="f32"):
        return [float(x) for x in values]


def main():
    (case, paths), answer = json.loads(sys.argv[-2]), sys.argv[-1]
    sys.path[:0] = [HERE, *paths]
    import oracle

    def work():
        done = oracle.tracks_here(case, Plain())
        with open(answer, "w") as f:
            json.dump(done, f)

    if bpy.app.background:
        work()
        return

    # The editor gets its regions when Blender is back at its events.
    left = [2]

    def tick():
        left[0] -= 1
        try:
            if left[0]:
                area = max(bpy.context.window_manager.windows[0].screen.areas, key=lambda a: a.width * a.height)
                area.type = "CLIP_EDITOR"
                area.spaces.active.view = "DOPESHEET"
                return 0.3
            work()
        except Exception:
            traceback.print_exc()
        sys.stdout.flush()
        os._exit(0)

    bpy.context.preferences.view.show_splash = False
    bpy.app.timers.register(tick, first_interval=0.5)


if __name__ == "__main__":
    main()
