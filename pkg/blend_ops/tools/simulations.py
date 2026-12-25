# SPDX-License-Identifier: GPL-3.0-or-later
"""For check.sh: sets up simulations in Blender (without a file), or reads those that this program
saved, runs them and prints where everything is.
usage: blender -b [FILE] -P simulations.py
"""
import bpy

if not bpy.data.filepath:
    ops = bpy.ops
    cube = bpy.data.objects["Cube"]
    bpy.context.view_layer.objects.active = cube
    ops.object.modifier_add(type="COLLISION")
    ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8, size=3, location=(0, 0, 2))
    ops.object.modifier_add(type="CLOTH")
    ops.mesh.primitive_ico_sphere_add(subdivisions=2, location=(5, 0, 2))
    ops.object.modifier_add(type="SOFT_BODY")
    ops.mesh.primitive_plane_add(size=2, location=(-5, 0, 0))
    ops.object.particle_system_add()
    ops.object.effector_add(type="WIND", location=(-7, 0, 0))
    ops.mesh.primitive_cube_add(size=1, location=(0, 6, 3))
    ops.rigidbody.object_add(type="ACTIVE")
    ops.mesh.primitive_plane_add(size=4, location=(0, 6, 0))
    ops.rigidbody.object_add(type="PASSIVE")
scene = bpy.context.scene
for frame in range(1, 21):
    scene.frame_set(frame)
graph = bpy.context.evaluated_depsgraph_get()
print("== simulated")
for ob in sorted(scene.objects, key=lambda o: o.name):
    if ob.type != "MESH":
        continue
    e = ob.evaluated_get(graph)
    points = [e.matrix_world @ v.co for v in e.data.vertices]
    for s in e.particle_systems:
        points += [p.location for p in s.particles]
    print(ob.name, len(points), " ".join("%.4f" % (sum(p[i] for p in points) / len(points)) for i in range(3)), "%.4f" % min(p[2] for p in points))
print("--")
