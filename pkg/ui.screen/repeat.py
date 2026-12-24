# SPDX-License-Identifier: GPL-3.0-or-later
"""EXEC_DEFAULT with undo explicitly enabled registers the operation in WM history."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy


def snapshot():
    objects = list(bpy.data.objects)
    objects.sort(key=lambda o: o.session_uid)
    names, values = [], []
    for obj in objects:
        names.append(obj.name)
        values.extend([*obj.location, int(obj == bpy.context.active_object), int(obj.select_get()), len(obj.data.vertices)])
        for v in obj.data.vertices:
            values.extend(v.co)
    return names, values


def invoke(step):
    _, group, op = step["feature"].split(".")
    getattr(getattr(bpy.ops, group), op)("EXEC_DEFAULT", True, **step.get("props", {}))


def repeat(case, writer):
    import items
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "result.json")
        command = [bpy.app.binary_path, "-t", "2", "--factory-startup", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps(case), str(path)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", *command]
        p = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder},
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=75)
        if p.returncode or not path.exists():
            raise RuntimeError(p.stdout.decode(errors="replace")[-550:])
        result = json.loads(path.read_text())
    return {"changed": result["changed"], "out": {"objects": items.text(result["names"]),
                                                  "geometry": items.values(result["values"], writer, 1)}}


if __name__ == "__main__":
    case = json.loads(sys.argv[-2])
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for step in case["setup"]:
        invoke(step)
    before = snapshot()
    invoke(case)
    names, values = snapshot()
    Path(sys.argv[-1]).write_text(json.dumps(dict(names=names, values=values, changed=before != (names, values))))
    bpy.ops.wm.quit_blender()
