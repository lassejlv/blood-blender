# SPDX-License-Identifier: GPL-3.0-or-later
"""How long Blender takes for the scenes of benches/softbody.blood. Writes nothing."""
import time

import bpy

for name, own in (("hang", False), ("self_collision", True)):
    best = 1e9
    for run in range(5):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        n = 50
        co = [(i * 2 / (n - 1) - 1, j * 2 / (n - 1) - 1, 0) for j in range(n) for i in range(n)]
        faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)]
        me = bpy.data.meshes.new("m")
        me.from_pydata(co, [], faces)
        ob = bpy.data.objects.new("m", me)
        bpy.context.collection.objects.link(ob)
        bpy.context.scene.frame_set(1)
        g = ob.vertex_groups.new(name="g")
        g.add([0, 49], 1.0, "REPLACE")
        s = ob.modifiers.new("s", "SOFT_BODY").settings
        s.vertex_group_goal = "g"
        s.goal_default, s.pull, s.push, s.bend, s.use_stiff_quads, s.use_self_collision = 1.0, 0.9, 0.9, 0.3, True, own
        bpy.context.scene.frame_set(1)
        t = time.perf_counter()
        for fr in range(2, 22):
            bpy.context.scene.frame_set(fr)
        best = min(best, time.perf_counter() - t)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    print("TIME", name, round(best * 1000, 1), "ms for 20 frames, z", ev.vertices[1300].co.z)
