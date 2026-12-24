# SPDX-License-Identifier: GPL-3.0-or-later
"""Timeline View2D.cur in Blender 5.3.1. A background region has no window for pan."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def measure(case):
    area = next(a for a in bpy.context.screen.areas if a.type == "DOPESHEET_EDITOR")
    region = next(r for r in area.regions if r.type == "WINDOW")
    if bpy.app.version != (5, 3, 1) or (region.width, region.height) != (1180, 35):
        raise RuntimeError(f"Expected 5.3.1 at 1440x900, got {bpy.app.version} {region.width}x{region.height}")
    # DNA_view2d_types.h: the first two members are rctf tot and cur.
    cur = (ctypes.c_float * 4).from_address(region.view2d.as_pointer() + 16)
    with bpy.context.temp_override(window=bpy.context.window, area=area, region=region):
        bpy.context.preferences.view.smooth_view = 0
        if case.get("top"):
            bpy.ops.view2d.pan(deltay=case["top"])
        before = list(cur)
        op = getattr(bpy.ops.view2d, case["feature"].split(".")[-1])
        result = op(**case.get("props", {}))
        return {"cur": list(cur), "changed": before != list(cur), "status": sorted(result)}


def timeline(case, writer):
    import items
    with tempfile.TemporaryDirectory() as folder:
        result = Path(folder, "result.json")
        command = [bpy.app.binary_path, "-t", "2", "--factory-startup", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(result)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1440x900x24 -dpi 96", *command]
        run = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder},
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=70)
        if run.returncode or not result.exists():
            raise RuntimeError(run.stdout.decode(errors="replace")[-500:])
        data = json.loads(result.read_text())
    return {"out": {"cur": items.values(data["cur"], writer, 4), "status": items.text(data["status"])},
            "changed": data["changed"]}


if __name__ == "__main__":
    def tick():
        try:
            Path(sys.argv[-1]).write_text(json.dumps(measure(json.loads(sys.argv[-2]))))
        except Exception:
            traceback.print_exc()
            os._exit(1)
        os._exit(0)

    bpy.app.timers.register(tick, first_interval=0.5)
