# SPDX-License-Identifier: GPL-3.0-or-later
"""Test the RNA-visible 3D View regions after Blender has processed redraw notifiers."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import bpy


def snapshot(area):
    space = area.spaces.active
    header = next(r for r in area.regions if r.type == "HEADER")
    return [int(space.show_region_header), int(header.alignment == "BOTTOM"), int(space.show_region_toolbar),
            int(space.show_region_ui), int(space.show_region_asset_shelf), len(space.region_quadviews)]


def run(case, output):
    steps = iter([*case.get("setup", []), case])
    before = None

    def tick():
        nonlocal before
        try:
            area = next(a for a in bpy.context.screen.areas if a.type == "VIEW_3D")
            step = next(steps, None)
            if step is None:
                after = snapshot(area)
                output.write_text(json.dumps({"changed": before != after, "regions": after}))
                bpy.ops.wm.quit_blender()
                return None
            before = snapshot(area)
            name = step["feature"].split(".")[-1]
            target = "HEADER" if name == "region_flip" else "WINDOW"
            region = next(r for r in area.regions if r.type == target)
            with bpy.context.temp_override(area=area, region=region):
                status = getattr(bpy.ops.screen, name)(**step.get("props", {}))
                if "FINISHED" not in status:
                    raise RuntimeError(f"{name}: {status}")
            return .5
        except Exception:
            traceback.print_exc()
            os._exit(1)
    bpy.app.timers.register(tick, first_interval=.25)


def measure(case, writer):
    import items
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "answer.json")
        command = [bpy.app.binary_path, "-t", "2", "--factory-startup", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(path)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", *command]
        p = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder},
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=75)
        if p.returncode or not path.exists():
            raise RuntimeError(p.stdout.decode(errors="replace")[-550:])
        result = json.loads(path.read_text())
    return {"changed": result["changed"], "out": {"regions": items.values(result["regions"], writer, 1)}}


if __name__ == "__main__":
    run(json.loads(sys.argv[-2]), Path(sys.argv[-1]))
