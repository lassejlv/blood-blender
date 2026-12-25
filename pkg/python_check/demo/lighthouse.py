# SPDX-License-Identifier: GPL-3.0-or-later
"""A small lighthouse on a rock at dusk, made only with `bpy` and `mathutils`: the same script runs in Blender and here.

    out/python_check.main pkg/python_check/demo/lighthouse.py OUT.png
    blender --background --factory-startup --python pkg/python_check/demo/lighthouse.py -- OUT.png
"""
import math
import random
import sys

import bpy
from mathutils import Matrix, Vector, noise

for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
scene = bpy.context.scene


def material(name, color, roughness=0.6, glow=0.0, metallic=0.0):
    m = bpy.data.materials.new(name)
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    if glow:
        p.inputs["Emission Color"].default_value = (*color, 1)
        p.inputs["Emission Strength"].default_value = glow
    return m


def add(name, verts, faces, mats, smooth=False, slots=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    if slots:
        me.polygons.foreach_set("material_index", slots)
    me.polygons.foreach_set("use_smooth", [smooth] * len(faces))
    me.update()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob


def lathe(name, profile, n, mats, smooth=False, bands=None):
    """Turns a profile of (radius, height) around the z axis."""
    verts = [Matrix.Rotation(math.tau * k / n, 3, 'Z') @ Vector((r, 0, z)) for r, z in profile for k in range(n)]
    faces = [(j * n + k, j * n + (k + 1) % n, (j + 1) * n + (k + 1) % n, (j + 1) * n + k) for j in range(len(profile) - 1) for k in range(n)]
    return add(name, verts, faces, mats, smooth, [bands[i // n] for i in range(len(faces))] if bands else None)


red, white = material("Red", (0.55, 0.035, 0.02)), material("White", (0.8, 0.76, 0.68))
dark, lamp = material("Iron", (0.02, 0.022, 0.028), 0.35, metallic=0.8), material("Lamp", (1.0, 0.62, 0.2), glow=30)
rock, water, wood = material("Rock", (0.16, 0.13, 0.12), 0.95), material("Sea", (0.008, 0.05, 0.075), 0.12), material("Wood", (0.2, 0.09, 0.04))

# The rock: a ball that noise pushes out, flat on top.
n, m = 48, 24
verts = []
for j in range(m + 1):
    for i in range(n):
        a, b = math.tau * i / n, math.pi * j / m
        d = Vector((math.cos(a) * math.sin(b), math.sin(a) * math.sin(b), math.cos(b)))
        p = d * (2.6 + 0.9 * noise.fractal(d * 1.7 + Vector((3, 1, 0)), 0.9, 2.0, 5))
        p.z = min(p.z * 0.55, 0.75 + 0.05 * noise.noise(p * 3))
        verts.append(p)
add("Rock", verts, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(m) for i in range(n)], [rock])

# The sea: waves from two sines and noise.
size, cells = 60.0, 200
verts = []
for y in range(cells + 1):
    for x in range(cells + 1):
        p = Vector((x / cells - 0.5, y / cells - 0.5, 0)) * size
        p.z = 0.05 * math.sin(p.x * 1.3 + p.y * 0.4) + 0.12 * noise.noise(p * 0.7) + 0.04 * noise.noise(p * 2.3)
        verts.append(p)
w = cells + 1
add("Sea", verts, [(y * w + x, y * w + x + 1, (y + 1) * w + x + 1, (y + 1) * w + x) for y in range(cells) for x in range(cells)], [water], True)

# The tower with its stripes, the gallery, the lamp room and the roof.
steps = 10
tower = lathe("Tower", [(0.78 - 0.32 * t / steps, 0.7 + 3.6 * t / steps) for t in range(steps + 1)], 40, [red, white], True, [i // 2 % 2 for i in range(steps)])
lathe("Gallery", [(0.4, 4.24), (0.72, 4.3), (0.72, 4.38), (0.0, 4.38)], 40, [dark])
lathe("Light", [(0.0, 4.4), (0.2, 4.45), (0.24, 4.7), (0.2, 4.95), (0.0, 5.0)], 24, [lamp], True)
lathe("Roof", [(0.46, 4.98), (0.44, 5.06), (0.2, 5.35), (0.05, 5.5), (0.03, 5.8), (0.0, 5.82)], 24, [red], True)
for k in range(8):
    turn = Matrix.Rotation(math.tau * k / 8, 4, 'Z')
    for r, height, z in ((0.36, 0.6, 4.68), (0.68, 0.3, 4.52)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.018, depth=height, location=turn @ Vector((r, 0, z)))
        bpy.context.object.data.materials.append(dark)
bpy.ops.mesh.primitive_torus_add(major_radius=0.68, minor_radius=0.02, major_segments=40, minor_segments=8, location=(0, 0, 4.68))
bpy.context.object.data.materials.append(dark)

# A hut with a pitched roof, softened by a bevel.
hut = add("Hut", [(x, y, z) for z in (0, 0.55) for y in (-0.4, 0.4) for x in (-0.55, 0.55)] + [(-0.55, 0, 0.95), (0.55, 0, 0.95)],
          [(0, 2, 3, 1), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 8, 6, 2), (1, 3, 7, 9, 5), (4, 5, 9, 8), (6, 8, 9, 7)], [white, red], False, [0, 0, 0, 0, 0, 1, 1])
hut.location, hut.rotation_euler = (1.35, -0.75, 0.68), (0, 0, 0.5)
soft = hut.modifiers.new("Soft", 'BEVEL')
soft.width, soft.segments = 0.03, 3

# Posts of a jetty that lean a little, each its own way.
random.seed(4)
for k in range(7):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.05, depth=1.5, location=(-2.3 - 0.55 * k, -1.2 - 0.2 * k, 0.1), rotation=(random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 0))
    bpy.context.object.data.materials.append(wood)

glow = bpy.data.objects.new("Glow", bpy.data.lights.new("Glow", 'POINT'))
glow.data.energy, glow.data.color, glow.location = 260, (1, 0.6, 0.25), (0, 0, 4.7)
sun = bpy.data.objects.new("Dusk", bpy.data.lights.new("Dusk", 'SUN'))
sun.data.energy, sun.data.color, sun.data.angle = 2.2, (1.0, 0.5, 0.3), 0.05
sun.rotation_euler = Vector((0.75, -0.5, 0.28)).to_track_quat('Z', 'Y').to_euler()
eye = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
eye.location, eye.data.lens = (3.4, -12.5, 1.9), 42
eye.rotation_euler = (Vector((-0.4, 0, 2.55)) - eye.location).to_track_quat('-Z', 'Y').to_euler()
for ob in (glow, sun, eye):
    scene.collection.objects.link(ob)
scene.camera = eye

scene.world = bpy.data.worlds.new("Dusk")
scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.09, 0.11, 0.22, 1)
scene.render.engine = 'CYCLES'
scene.view_settings.view_transform = 'Standard'
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 960, 960, 100
if hasattr(scene, "cycles"):
    scene.cycles.samples = 96
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
scene.render.filepath = sys.argv[-1]
bpy.ops.render.render(write_still=True)
print("saved", scene.render.filepath, len(scene.objects), "objects", sum(len(o.data.polygons) for o in scene.objects if o.type == 'MESH'), "faces")
