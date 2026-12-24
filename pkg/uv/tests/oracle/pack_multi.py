# SPDX-License-Identifier: GPL-3.0-or-later
"""Two meshes in edit mode at once, packed into one square."""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np

import fix

bpy.context.scene.tool_settings.use_uv_select_sync = False
meshes = []
for name in ("cylinder", "star"):
    ob = fix.add(name, fix.MESHES[name]())
    fix.edit(ob)
    with fix.uv_editor():
        bpy.ops.uv.smart_project(island_margin=0.0)
    meshes.append(fix.done(ob))
obs = []
for me in meshes:
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.select_set(True)
    obs.append(ob)
out = {}
for me in meshes:
    out.update(fix.mesh(me.name, me))
bpy.data.objects.remove(next(o for o in bpy.data.objects if o not in obs))
fix.edit(obs[0])
order = [o.data.name for o in bpy.context.objects_in_mode_unique_data]
bpy.ops.uv.pack_islands(shape_method="CONVEX", rotate_method="CARDINAL", margin=0.01)
bpy.ops.object.mode_set(mode="OBJECT")
for me in meshes:
    out[me.name + ".after"] = fix.uvs(me)
print("order", order)
out["order"] = np.array([[m.name for m in meshes].index(n) for n in order], np.int32)
fix.write("pack_multi", out)
