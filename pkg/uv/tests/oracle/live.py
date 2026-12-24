# SPDX-License-Identifier: GPL-3.0-or-later
"""Live unwrap: some UVs are pinned, some of the pins are dragged, and the island follows."""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np

import fix

out = {}
for name in ("sphere", "hills", "holes", "monkey"):
    ob = fix.add(name, fix.MESHES[name]())
    me = ob.data
    fix.edit(ob)
    bpy.ops.uv.unwrap(method="CONFORMAL", margin=0.0)
    fix.done(ob)
    out |= fix.mesh(name, me)
    flat = fix.uvs(me).reshape(-1, 2)
    # Pin the UVs nearest to three places, and drag the last one.
    spots = [flat[np.argmin(((flat - p) ** 2).sum(1))] for p in ((0.2, 0.2), (0.8, 0.3), (0.5, 0.8))]
    near = [(np.abs(flat - s) < 1e-6).all(1) for s in spots]
    pins = near[0] | near[1] | near[2]
    layer = me.uv_layers.active.name
    me.attributes.new(".pn." + layer, "BOOLEAN", "CORNER").data.foreach_set("value", pins)
    out[name + ".pins"] = pins
    for method in ("ANGLE_BASED", "CONFORMAL"):
        # The method is a tool setting that only the unwrap operator changes. With its holes filled
        # the monkey is unsteady, see unwrap.py.
        fix.edit(ob)
        bpy.ops.uv.unwrap(method=method, fill_holes=name != "monkey")
        fix.done(ob)
        me.uv_layers.active.uv.foreach_set("vector", flat.ravel())
        bpy.ops.object.mode_set(mode="EDIT")
        with fix.uv_editor():
            bpy.context.scene.tool_settings.use_uv_select_sync = False
            bpy.ops.uv.select_all(action="DESELECT")
        fix.done(ob)
        for a in me.attributes:
            if a.name == ".uv_select_vert":
                a.data.foreach_set("value", near[2])
        bpy.ops.object.mode_set(mode="EDIT")
        with fix.uv_editor():
            bpy.context.space_data.uv_editor.use_live_unwrap = True
            bpy.ops.transform.translate(value=(0.15, -0.1, 0.0))
        fix.done(ob)
        moved = fix.uvs(me).reshape(-1, 2)
        print(name, method, [a.name for a in me.attributes], np.abs(moved - flat).max(1)[near[2]].max(), (np.abs(moved - flat).max(1) > 1e-4).mean())
        out[f"{name}.{method}"] = moved
    out[name + ".dragged"] = near[2]
fix.write("live", out)
