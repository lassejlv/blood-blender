# SPDX-License-Identifier: GPL-3.0-or-later
"""Times in Blender what `armature_timing.blood` times: `blender -t 4 --background --factory-startup --python` this.

The deformation is `Modifier.execution_time` of the evaluated Armature modifier. The pose is a whole
`view_layer.update()` after moving every bone, with nothing but the armature in the scene, so it includes the
dependency graph, which evaluates each bone as a node of its own."""
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy

random.seed(1)
from armature_rig import clear, done, edit, new_object


def chain(count):
    ob = new_object("rig", bpy.data.armatures.new("rig"))
    bones = edit(ob)
    parent = None
    for i in range(count):
        b = bones.new("b%d" % i)
        b.head, b.tail = (0, 0, i * 0.1), (0, 0, i * 0.1 + 0.1)
        b.parent, b.use_connect = parent, parent is not None
        parent = b
    done()
    for p in ob.pose.bones:
        p.rotation_mode = "XYZ"
    return ob


def bend(ob):
    for i, p in enumerate(ob.pose.bones):
        p.rotation_euler = [random.uniform(0, 0.1) for _ in range(3)]
        if i % 10 == 5:
            p.scale = (1.1, 0.95, 1.05)


clear()
rig = chain(100)
POINTS = 100000
mesh = bpy.data.meshes.new("points")
mesh.from_pydata([(random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5), i * 10 / POINTS) for i in range(POINTS)], [], [])
ob = new_object("points", mesh)
groups = [ob.vertex_groups.new(name=b.name) for b in rig.data.bones]
for i in range(POINTS):
    for k in range(4):
        groups[i * 97 // POINTS + k].add([i], random.uniform(0.1, 0.6), "REPLACE")
mod = ob.modifiers.new("armature", "ARMATURE")
mod.object = rig
print("threads:", bpy.context.preferences.system.bl_rna and bpy.context.scene.render.threads)
for name, volume in (("linear", False), ("dual quaternion", True)):
    mod.use_deform_preserve_volume = volume
    best = math.inf
    for _ in range(40):
        bend(rig)
        bpy.context.view_layer.update()
        best = min(best, ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).modifiers[0].execution_time)
    print("deform 100,000 points, 100 bones, %s: %.3f ms" % (name, best * 1000))

clear()
rig = chain(1000)
best = math.inf
for _ in range(100):
    bend(rig)
    start = time.perf_counter()
    bpy.context.view_layer.update()
    best = min(best, time.perf_counter() - start)
print("pose of 1,000 bones: %.3f ms" % (best * 1000))

clear()
rig = chain(40)
SIDES, RINGS = 100, 200
mesh = bpy.data.meshes.new("tube")
points = [(math.cos(s * 2 * math.pi / SIDES) * 0.3, math.sin(s * 2 * math.pi / SIDES) * 0.3, r * 4 / (RINGS - 1)) for r in range(RINGS) for s in range(SIDES)]
faces = [(r * SIDES + s, r * SIDES + (s + 1) % SIDES, (r + 1) * SIDES + (s + 1) % SIDES, (r + 1) * SIDES + s) for r in range(RINGS - 1) for s in range(SIDES)]
mesh.from_pydata(points, [], faces)
skin = new_object("tube", mesh)
bpy.ops.object.select_all(action="DESELECT")
skin.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
start = time.perf_counter()
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
print("automatic weights, 20,000 points, 40 bones: %.0f ms (the whole operator)" % ((time.perf_counter() - start) * 1000))
