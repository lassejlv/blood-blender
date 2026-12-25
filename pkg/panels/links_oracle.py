# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender would open: its browser and its file manager are replaced by a list."""
import subprocess
import webbrowser

import bpy
import items


def links(case, writer):
    out = []
    old = webbrowser.open, subprocess.check_call
    webbrowser.open = out.append
    subprocess.check_call = lambda args: out.append(args[-1])
    name = case["feature"].split(".")[-1]
    try:
        for value in case["open"]:
            before = len(out)
            try:
                getattr(bpy.ops.wm, name)(**{case["name"]: value})
            except RuntimeError:
                pass
            if len(out) == before:
                out.append("-")
    finally:
        webbrowser.open, subprocess.check_call = old
    return {"changed": any(x != "-" for x in out), "out": {"links": items.text(out)}}
