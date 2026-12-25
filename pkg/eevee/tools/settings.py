# SPDX-License-Identifier: GPL-3.0-or-later
"""Drivers for tools/parity: what EEVEE of the real Blender draws with a setting.

A case has `build`, a scene of `PARITY` in scene.py, `scene`, the file that scene.py wrote of it for the
port, and `props` for `scene.eevee`. EEVEE needs a GPU, and the Blender that asks has none, so another one
draws, on Vulkan:

    ~/blender/blender --background --gpu-backend vulkan --python pkg/eevee/tools/settings.py -- CASE.json OUT
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def picture(case, writer):
    import bpy
    import items
    import numpy

    with tempfile.TemporaryDirectory() as folder:
        question = Path(folder) / "case.json"
        question.write_text(json.dumps(case))
        run = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--gpu-backend", "vulkan", "--python-exit-code", "1", "--python", __file__, "--", str(question), folder],
                             capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        files = [Path(folder) / f"{n}.ref.f32" for n in ("before", "after")]
        if run.returncode or not all(f.exists() for f in files):
            raise RuntimeError("the drawing Blender stopped: " + (run.stdout + run.stderr)[-400:])
        before, after = (numpy.fromfile(f, "<f4") for f in files)
        size = json.loads((Path(folder) / "size.json").read_text())
    # scene.py keeps rows from the top, and pictures here start at the bottom.
    rows = after.reshape(size[1], size[0], 4)[::-1]
    return {"changed": not numpy.array_equal(before, after), "out": {"picture": items.image(rows, size[0], size[1], 4, writer)}}


def draw(question, folder):
    import bpy

    sys.path.insert(0, str(HERE))
    import scene

    case = json.loads(question.read_text())
    scene.PARITY[case["build"]]()
    s = bpy.context.scene
    (folder / "size.json").write_text(json.dumps([s.render.resolution_x, s.render.resolution_y]))
    scene.render(folder / "before")
    for name, value in case["props"].items():
        setattr(s.eevee, name, value)
    scene.render(folder / "after")


if __name__ == "__main__":
    draw(*(Path(a).resolve() for a in sys.argv[sys.argv.index("--") + 1:]))
