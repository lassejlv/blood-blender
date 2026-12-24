# SPDX-License-Identifier: GPL-3.0-or-later
"""Soft bodies, frame by frame. Every object keeps an identity matrix unless the case is about it,
so that the mesh Blender returns is the solver's own state with nothing rounded in between."""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix, positions

f = Fix()
NAMES = []
FLOATS = ["friction", "mass", "speed", "goal_default", "goal_spring", "goal_friction", "goal_min", "goal_max", "pull",
          "push", "damping", "bend", "shear", "ball_size", "ball_stiff", "ball_damp", "error_threshold"]
INTS = ["spring_length", "plastic", "aero", "step_min", "step_max", "choke", "fuzzy", "use_goal", "use_edges",
        "use_stiff_quads", "use_edge_collision", "use_face_collision", "use_self_collision", "use_auto_step"]


def world(ob, dg=None):
    v = np.array([x.co[:] for x in ob.data.vertices], "f4")
    m = np.array(ob.matrix_world, "f4")
    return np.stack([v[:, 0] * m[i, 0] + v[:, 1] * m[i, 1] + v[:, 2] * m[i, 2] + m[i, 3] for i in range(3)], 1)


def mesh(name, co, faces, edges=()):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, c)) for c in co], list(edges), faces)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def grid(n, size, z=0.0, bump=0.0):
    r = np.random.RandomState(3)
    co = [(size * (i / (n - 1) - 0.5), size * (j / (n - 1) - 0.5), z + bump * r.rand()) for j in range(n) for i in range(n)]
    faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)]
    return co, faces


def ball(radius, z, x=0.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=radius)
    ob = bpy.context.object
    co = [(v.co.x + x, v.co.y, v.co.z + z) for v in ob.data.vertices]
    faces = [tuple(p.vertices) for p in ob.data.polygons]
    bpy.data.objects.remove(ob)
    return co, faces


def case(name, build, frames, keep=None, collider=None, wind=None, move=None, groups=None, slide=None, **props):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    ob = build()
    if move:
        ob.matrix_world = move
    if collider:
        co, faces, move_by = collider()
        c = mesh("collider", co, faces)
        c.modifiers.new("c", "COLLISION")
        # `damping` is for soft bodies, particles have `damping_factor`.
        c.collision.damping, c.collision.thickness_inner, c.collision.thickness_outer = 0.3, 0.2, 0.1
        if move_by:
            for fr in (1, 1 + frames):
                c.location = [x * (fr - 1) / frames for x in move_by]
                c.keyframe_insert("location", frame=fr)
            for fc in c.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
    if wind:
        e = bpy.data.objects.new("field", None)
        sc.collection.objects.link(e)
        e.location = (-0.8, 0.3, 0.2)
        e.rotation_euler = (0.2, 1.2, 0.1)
        bpy.context.view_layer.objects.active = e
        bpy.ops.object.forcefield_toggle()
        for k, v in wind.items():
            setattr(e.field, k, v)
        bpy.context.view_layer.update()
        f.add(f"{name}.wind", "f", [[r[c] for r in e.matrix_world] for c in range(4)])
        f.add(f"{name}.wind_values", "f", [e.field.strength, e.field.flow, e.field.noise, e.field.size])
    if slide:
        for fr in (1, 1 + frames):
            ob.location = [x * (fr - 1) / frames for x in slide]
            ob.keyframe_insert("location", frame=fr)
    # Last, so that Blender builds the body from the scene as it is on frame 1.
    sc.frame_set(1)
    md = ob.modifiers.new("soft", "SOFT_BODY")
    s = md.settings
    for k, v in (groups or {}).items():
        g = ob.vertex_groups.new(name=k)
        for i, w in enumerate(v):
            g.add([i], float(w), "REPLACE")
        setattr(s, "vertex_group_" + k, k)
    for k, v in props.items():
        setattr(s, k, v)
    s.use_estimate_matrix = True
    out, col, mats = [], [], []
    for fr in range(1, frames + 2):
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        out.append(positions(ob, dg))
        mats.append([[r[c] for r in ob.evaluated_get(dg).matrix_world] for c in range(4)])
        if collider:
            col.append(world(c.evaluated_get(dg)))
    ev = ob.evaluated_get(dg).modifiers["soft"].settings
    f.add(f"{name}.estimate", "f", [*ev.location_mass_center, *[x for c in ev.rotation_estimate.col for x in c],
                                    *[x for c in ev.scale_estimate.col for x in c]])
    me = ob.data
    me.calc_loop_triangles()
    f.add(f"{name}.rest", "f", [v.co[:] for v in me.vertices])
    f.add(f"{name}.edges", "i", [e.vertices[:] for e in me.edges])
    f.add(f"{name}.offsets", "i", [p.loop_start for p in me.polygons] + [len(me.loops)])
    f.add(f"{name}.corners", "i", [l.vertex_index for l in me.loops])
    f.add(f"{name}.tris", "i", [t.vertices[:] for t in me.loop_triangles])
    f.add(f"{name}.floats", "f", [getattr(s, k) for k in FLOATS])
    f.add(f"{name}.ints", "i", [int(getattr(s, k)) for k in INTS]
          + [int(s.aerodynamics_type == "LIFT_FORCE"),
             ["MANUAL", "AVERAGE", "MINIMAL", "MAXIMAL", "MINMAX"].index(s.collision_type)])
    for k, v in (groups or {}).items():
        f.add(f"{name}.group_{k}", "f", v)
    if collider:
        c.data.calc_loop_triangles()
        f.add(f"{name}.collider", "f", col if move_by else col[:1])
        f.add(f"{name}.collider_tris", "i", [t.vertices[:] for t in c.data.loop_triangles])
    if move or slide:
        f.add(f"{name}.matrix", "f", mats)
    f.add(f"{name}.frames", "i", [frames])
    f.add(f"{name}.positions", "f", out)
    a = np.array(out)
    assert np.isfinite(a).all(), name
    print(name, "moved", round(float(np.abs(a[-1] - a[0]).max()), 4), "largest", round(float(np.abs(a).max()), 3))
    NAMES.append(name)


sheet = lambda: mesh("sheet", *grid(6, 2.0, 0.0, 0.1))
blob = lambda: mesh("ball", *ball(0.5, 0.75))
floor = lambda: ([(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)], [(0, 1, 2, 3)], None)
rising = lambda: ([(-2, -2, -0.2), (2, -2, -0.2), (2, 2, -0.2), (-2, 2, -0.2)], [(0, 1, 2, 3)], (0.3, 0.0, 0.5))
pins = [1.0 if i in (0, 5) else 0.0 for i in range(36)]
ramp = [round(0.2 + 0.7 * (i % 6) / 5, 3) for i in range(36)]

case("goal", sheet, 12)
case("fall", sheet, 8, use_goal=False)
case("hang", sheet, 20, groups={"goal": pins}, goal_default=1.0, pull=0.9, push=0.9, bend=0.3)
case("quads", sheet, 12, groups={"goal": pins, "mass": ramp, "spring": ramp}, goal_default=1.0, pull=0.8, push=0.6,
     use_stiff_quads=True, shear=0.7, bend=0.2, spring_length=80, damping=5.0, goal_friction=3.0, friction=2.0)
case("aero", sheet, 12, groups={"goal": pins}, goal_default=1.0, aero=3000)
case("lift", sheet, 12, groups={"goal": pins}, goal_default=1.0, aero=8000, aerodynamics_type="LIFT_FORCE",
     wind={"type": "WIND", "strength": 30.0, "flow": 0.0})
case("wind", sheet, 12, groups={"goal": pins}, goal_default=1.0,
     wind={"type": "WIND", "strength": 60.0, "noise": 10.0, "seed": 7})
case("turbulence", sheet, 10, goal_default=0.5, wind={"type": "TURBULENCE", "strength": 80.0, "size": 0.7})
case("plastic", sheet, 12, groups={"goal": pins}, goal_default=1.0, pull=0.3, plastic=40)
case("bounce", blob, 24, collider=floor, use_goal=False, pull=0.9, push=0.9, bend=1.0, use_stiff_quads=True, mass=0.5)
case("lifted", blob, 16, collider=rising, use_goal=False, pull=0.9, push=0.9, bend=1.0, use_stiff_quads=True, mass=0.5)
case("edges", sheet, 16, collider=lambda: (*ball(0.4, -0.55), None), use_goal=False, use_edge_collision=True, pull=0.7,
     push=0.7)
case("faces", sheet, 16, collider=lambda: (*ball(0.4, -0.55), None), use_goal=False, use_face_collision=True, pull=0.7,
     push=0.7)
case("itself", blob, 14, collider=floor, use_goal=False, use_self_collision=True, pull=0.4, push=0.2, ball_size=0.8)
case("matrix", sheet, 12, move=Matrix(((0.8, -0.6, 0, 1), (0.6, 0.8, 0, 2), (0, 0, 1.2, 0.5), (0, 0, 0, 1))))
case("carried", sheet, 12, groups={"goal": ramp}, slide=(1.5, 0.0, 0.5))


def curve_case(name, kind, frames):
    """A poly curve comes back point for point; a Bezier curve does once a segment."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    cu = bpy.data.curves.new("c", "CURVE")
    cu.dimensions = "3D"
    pts, weights = [], []
    for k in range(2):
        sp = cu.splines.new(kind)
        n = 5 - k
        (sp.points if kind == "POLY" else sp.bezier_points).add(n - 1)
        for i in range(n):
            w = [1.0, 0.8, 0.5, 0.2, 0.0][i]
            c = (i * 0.5, k * 0.7 + 0.1 * i * i, 0.05 * i)
            if kind == "POLY":
                sp.points[i].co = (*c, 1.0)
                sp.points[i].weight_softbody = w
                pts.append(c)
            else:
                b = sp.bezier_points[i]
                b.handle_left_type = b.handle_right_type = "FREE"
                b.co, b.weight_softbody = c, w
                b.handle_left, b.handle_right = (c[0] - 0.15, c[1], c[2] + 0.02), (c[0] + 0.15, c[1] + 0.05, c[2])
                pts += [tuple(b.handle_left), tuple(b.co), tuple(b.handle_right)]
            weights.append(w)
        sp.resolution_u = 4
    ob = bpy.data.objects.new("c", cu)
    sc.collection.objects.link(ob)
    sc.frame_set(1)
    s = ob.modifiers.new("soft", "SOFT_BODY").settings
    s.goal_default, s.pull, s.push = 1.0, 0.9, 0.9
    out = []
    for fr in range(1, frames + 2):
        sc.frame_set(fr)
        out.append(positions(ob, bpy.context.evaluated_depsgraph_get()))
    f.add(f"{name}.rest", "f", pts)
    f.add(f"{name}.weights", "f", weights)
    f.add(f"{name}.positions", "f", out)
    print(name, "moved", float(np.abs(np.array(out[-1]) - np.array(out[0])).max()), np.array(out).shape)


def lattice_case(name, frames):
    """Python cannot read a deformed lattice, so a mesh with a vertex at each point shows it."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    la = bpy.data.lattices.new("l")
    la.points_u, la.points_v, la.points_w = 4, 3, 3
    la.interpolation_type_u = la.interpolation_type_v = la.interpolation_type_w = "KEY_LINEAR"
    ob = bpy.data.objects.new("l", la)
    sc.collection.objects.link(ob)
    w = [round(1.0 - (i % 12) / 24, 3) for i in range(36)]
    for i, p in enumerate(la.points):
        p.weight_softbody = w[i]
    pts = [p.co[:] for p in la.points]
    probe = mesh("probe", pts, [])
    md = probe.modifiers.new("l", "LATTICE")
    md.object = ob
    sc.frame_set(1)
    s = ob.modifiers.new("soft", "SOFT_BODY").settings
    s.goal_default, s.use_stiff_quads, s.bend, s.pull = 0.9, True, 0.5, 0.8
    out = []
    for fr in range(1, frames + 2):
        sc.frame_set(fr)
        out.append(positions(probe, bpy.context.evaluated_depsgraph_get()))
    f.add(f"{name}.rest", "f", pts)
    f.add(f"{name}.weights", "f", w)
    f.add(f"{name}.positions", "f", out)
    print(name, "moved", float(np.abs(np.array(out[-1]) - np.array(out[0])).max()), np.array(out).shape)


curve_case("poly", "POLY", 10)
curve_case("bezier", "BEZIER", 10)
lattice_case("lattice", 8)
f.add("names", "b", list(",".join(NAMES).encode()))
f.save("tests/data/softbody.fix")
