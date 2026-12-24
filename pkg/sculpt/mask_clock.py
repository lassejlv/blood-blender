# SPDX-License-Identifier: GPL-3.0-or-later
"""BLI_time_now_seconds in sculpt_mask_init.cc uses integer steady-clock seconds as a seed."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import bpy


def measure(case):
    if int(time.monotonic()) != case["seed"]:
        raise RuntimeError("libfaketime did not set Blender's monotonic clock to the requested seed")
    mesh = bpy.data.meshes.new("Two grids")
    points = [(x + offset, y, 0) for offset in (0, 4) for y in range(3) for x in range(3)]
    faces = [(i, i + 1, i + 4, i + 3) for i in (0, 1, 3, 4, 9, 10, 12, 13)]
    mesh.from_pydata(points, [], faces)
    for i, v in enumerate(mesh.attributes.new(".sculpt_face_set", "INT", "FACE").data):
        v.value = i + 1
    obj = bpy.data.objects.new("Patch", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.ed.undo_push(message="Initialize sculpt undo")
    bpy.ops.sculpt.sculptmode_toggle()
    if bpy.ops.sculpt.mask_init(**case["props"]) != {"FINISHED"}:
        raise RuntimeError("Blender did not initialize the mask")
    return [x.value for x in mesh.attributes[".sculpt_mask"].data]


def run(case, writer):
    import items
    library = next(Path("/usr/lib").glob("*/faketime/libfaketime.so.1"), None)
    if library is None:
        raise RuntimeError("sculpt.mask_init requires libfaketime: install faketime and libfaketime on Ubuntu")
    clock = datetime.fromtimestamp(case["seed"], timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "mask.json")
        env = {**os.environ, "LD_PRELOAD": str(library), "FAKETIME": clock, "TZ": "UTC"}
        env.pop("FAKETIME_DONT_FAKE_MONOTONIC", None)
        proc = subprocess.run([bpy.app.binary_path, "-t", "1", "-b", "--factory-startup", "--python-exit-code", "1",
                               "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(path)],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60, env=env)
        if proc.returncode or not path.exists():
            raise RuntimeError(proc.stdout.decode(errors="replace")[-800:])
        masks = json.loads(path.read_text())
    return {"out": {"mask": items.values(masks, writer)}, "changed": any(masks)}


if __name__ == "__main__":
    Path(sys.argv[-1]).write_text(json.dumps(measure(json.loads(sys.argv[-2]))))
