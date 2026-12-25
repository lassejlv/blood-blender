# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the views that the checks of drawing look through: NAME.blend, where Blender finds them, and views.json, with the
matrices for the port. A Blender without a window cannot turn its view, but it keeps the one in a file.

    xvfb-run -a -s "-screen 0 1920x1080x24 -dpi 96" blender --factory-startup --window-geometry 0 0 1920 1080 -P views.py
    blender -b --factory-startup -P views.py
"""
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "../../../tools/parity/oracle"))
import drivers

VIEWS = {
    "front": ("ORTHO", (.7071067810, .7071067810, 0, 0), (0, 0, 0), 8),
    "side": ("PERSP", (.65, .45, .32, .52), (.3, -.2, .4), 9),
}


def make():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.context.preferences.view.show_splash = False
    with drivers.window_override():
        rv = bpy.context.region_data
        for name, (rv.view_perspective, rv.view_rotation, rv.view_location, rv.view_distance) in VIEWS.items():
            rv.update()
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, name + ".blend"), copy=True, compress=True)
    os._exit(0)


def read():
    out = {}
    for name in VIEWS:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, name + ".blend"), load_ui=True)
        with drivers.window_override():
            rv, region = bpy.context.region_data, bpy.context.region
            flat = lambda m: [x for col in m.transposed() for x in col]
            out[name] = {"width": region.width, "height": region.height, "view": flat(rv.view_matrix), "window": flat(rv.window_matrix)}
    with open(os.path.join(HERE, "../views.json"), "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


if bpy.app.background:
    read()
else:
    bpy.app.timers.register(make, first_interval=1)
