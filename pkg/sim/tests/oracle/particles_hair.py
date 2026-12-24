# SPDX-License-Identifier: GPL-3.0-or-later
"""Hair: how it grows, and the paths of parents and of children.

The settings of each case stand twice: here, and in particles/hair_tests.blood.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix
from particles_common import add_mesh, add_system, clear, drop_systems, matrix

scene = clear()
bpy.ops.mesh.primitive_monkey_add(location=(1, 2, 3), rotation=(0.3, -0.5, 1.1), scale=(1, 1.3, 0.8))
turned = bpy.context.object
turned.scale = (1.0, 1.3, 0.8)
me = turned.data
for p in me.polygons:
    p.use_smooth = p.index % 3 != 0
group = turned.vertex_groups.new(name="group")
for v in me.vertices:
    group.add([v.index], max(0.0, min(1.0, 0.75 * v.co.x + 0.6)), "REPLACE")
# The same head without a place of its own. Paths come back through the matrix of the object and its
# inverse, so only this one gives them as they are.
plain = turned.copy()
plain.location = plain.rotation_euler = (0, 0, 0)
plain.scale = (1, 1, 1)
scene.collection.objects.link(plain)
bpy.context.view_layer.update()
OB = {"turned": turned, "plain": plain}


def table(curve):
    curve.initialize()
    return [curve.evaluate(curve.curves[0], i / 256) for i in range(257)]


def bend_curve(s, which, points):
    setattr(s, {"clump": "use_clump_curve", "twist": "use_twist_curve", "roughness": "use_roughness_curve"}[which], True)
    m = getattr(s, which + "_curve")
    c = m.curves[0]
    c.points[0].location = points[0]
    c.points[-1].location = points[-1]
    for x, y in points[1:-1]:
        c.points.new(x, y)
    m.update()
    return m


def add(f, name, where="plain", seed=0, child_seed=0, groups=(), curves=None, weights=None, change=None, extra=0, **settings):
    scene.frame_set(1)
    ob = OB[where]
    base = dict(type="HAIR", count=8, display_step=3, normal_factor=0.12, factor_random=0.05, hair_step=4)
    ps = add_system(ob, seed=seed)
    s = ps.settings
    s.type = "HAIR"
    s.render_type = "PATH"
    for k, v in {**base, **settings}.items():
        setattr(s, k, v)
    ps.child_seed = child_seed
    for g in groups:
        setattr(ps, "vertex_group_" + g, "group")
    for k, points in (curves or {}).items():
        f.add(f"{name}.{k}_curve", "f", table(bend_curve(s, k, points)))
    for k, v in (weights or {}).items():
        setattr(s.effector_weights, k, v)
    if change:
        change(s)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    e = ev.particle_systems[-1]
    n = len(e.particles)
    children = len(e.child_particles)
    if not children:
        f.add(f"{name}.keys", "f", [k.co_local[:] for p in e.particles for k in p.hair_keys])
        f.add(f"{name}.times", "f", [k.time for p in e.particles for k in p.hair_keys])
        first = 0
    else:
        first = n
    points = 2 ** s.display_step + 1 + extra
    paths = [e.co_hair(object=ev, particle_no=i, step=k)[:] for i in range(first, n + children) for k in range(points)]
    f.add(f"{name}.paths", "f", paths)
    f.add(f"{name}.counts", "i", [n, children, points])
    print(name, n, children, "longest", float(np.abs(np.array(paths)).max()))
    drop_systems(ob)


if __name__ == "__main__":
    f = Fix()
    add_mesh(f, plain)
    f.add("mesh.group", "f", [group.weight(i) for i in range(len(me.vertices))])
    f.add("matrix", "f", matrix(turned))
    add(f, "straight", seed=1)
    add(f, "bspline", seed=2, use_hair_bspline=True, path_start=0.1, path_end=0.8, length_random=0.5, hair_step=3,
        integrator="RK4", brownian_factor=0.05, damping=0.01)
    add(f, "turned", where="turned", seed=3, groups=["length"], tangent_factor=0.05, tangent_phase=0.4)
    add(f, "absolute", seed=4, use_absolute_path_time=True, path_start=10, path_end=77, subframes=1, drag_factor=0.5)
    add(f, "vertices", where="turned", seed=5, emit_from="VERT", hair_step=6)
    add(f, "volume", seed=6, emit_from="VOLUME", distribution="RAND")
    add(f, "short", seed=8, physics_type="NO")
    bpy.ops.object.effector_add(type="WIND", rotation=(0.9, 0.3, 0.0))
    wind = bpy.context.object
    wind.field.strength = 0.6
    wind.field.flow = 0.2
    wind.field.noise = 0.5
    wind.field.seed = 3
    bpy.context.view_layer.update()
    f.add("wind.matrix", "f", matrix(wind))
    add(f, "blown", seed=9, groups=["field"], effect_hair=0.01, damping=0.02)
    add(f, "grown", where="turned", seed=10, weights=dict(apply_to_hair_growing=True, gravity=0.001, wind=0.02))
    bpy.data.objects.remove(wind)
    f.save("tests/data/particles_hair.fix")
