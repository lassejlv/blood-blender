# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs cloth in Blender 5.3.1 frame by frame and writes what went in and what came out.

The other cloth_*.py scripts build the scenes. Positions are the evaluated mesh; the objects sit at
the origin unless a scene says otherwise, so they are the solver's own numbers, bit for bit.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix

# In the order in which cloth_common_tests.blood reads them.
FLOATS = ["time_scale", "mass", "air_damping", "tension_stiffness", "tension_stiffness_max", "compression_stiffness",
          "compression_stiffness_max", "shear_stiffness", "shear_stiffness_max", "bending_stiffness",
          "bending_stiffness_max", "tension_damping", "compression_damping", "shear_damping", "bending_damping",
          "pin_stiffness", "shrink_min", "shrink_max", "sewing_force_max", "internal_spring_max_length",
          "internal_spring_max_diversion", "internal_tension_stiffness", "internal_tension_stiffness_max",
          "internal_compression_stiffness", "internal_compression_stiffness_max", "uniform_pressure_force",
          "target_volume", "pressure_factor", "fluid_density", "goal_friction", "goal_default", "internal_friction",
          "voxel_cell_size", "density_target", "density_strength"]
BOOLS = ["use_sewing_springs", "use_dynamic_mesh", "use_internal_springs", "internal_spring_normal_check",
         "use_pressure", "use_pressure_volume"]
COLL_FLOATS = ["distance_min", "impulse_clamp", "self_distance_min", "self_friction", "self_impulse_clamp"]
GROUPS = {"pin": "vertex_group_mass", "structural": "vertex_group_structural_stiffness",
          "shear": "vertex_group_shear_stiffness", "bending": "vertex_group_bending", "shrink": "vertex_group_shrink",
          "internal": "vertex_group_intern", "pressure": "vertex_group_pressure"}
COLL_GROUPS = {"self": "vertex_group_self_collisions", "object": "vertex_group_object_collisions"}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, 250
    return sc


def mesh_object(name, verts, faces, edges=()):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [tuple(e) for e in edges], [tuple(f) for f in faces])
    me.update(calc_edges=True, calc_edges_loose=True)
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def sheet(nx, ny, size=1.0, z=0.0, triangles=False, wave=0.0):
    """A grid of quads, or of quads and triangles mixed; `wave` bends it out of its plane."""
    verts = []
    for y in range(ny):
        for x in range(nx):
            u, v = x / (nx - 1) - 0.5, y / (ny - 1) - 0.5
            verts.append((u * size, v * size, z + wave * np.sin(5 * u) * np.cos(4 * v)))
    faces = []
    for y in range(ny - 1):
        for x in range(nx - 1):
            a = y * nx + x
            q = (a, a + 1, a + nx + 1, a + nx)
            if triangles and (x + y) % 3 == 0:
                faces += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
            else:
                faces.append(q)
    return verts, faces


def ball(sub, radius, at=(0, 0, 0), jitter=0.0):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    r = np.random.RandomState(5)
    verts = [tuple(np.array(v.co[:]) * radius * (1 + jitter * r.rand()) + np.array(at)) for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


def group(ob, name, weights):
    g = ob.vertex_groups.new(name=name)
    for i, w in enumerate(weights):
        if w is not None:
            g.add([i], float(w), "REPLACE")


def cloth(ob, settings=None, collision=None, groups=None):
    """Adds the modifier. `groups` maps the names of GROUPS and COLL_GROUPS to weights."""
    md = ob.modifiers.new("Cloth", "CLOTH")
    for k, v in (settings or {}).items():
        setattr(md.settings, k, v)
    for k, v in (collision or {}).items():
        setattr(md.collision_settings, k, v)
    for k, w in (groups or {}).items():
        group(ob, k, w)
        if k in GROUPS:
            setattr(md.settings, GROUPS[k], k)
        else:
            setattr(md.collision_settings, COLL_GROUPS[k], k)
    return md


def collider(ob, **props):
    ob.modifiers.new("Collision", "COLLISION")
    for k, v in props.items():
        setattr(ob.collision, k, v)
    return ob


def matrix(ob):
    """Columns, as Blender stores them."""
    return np.array([list(r) for r in ob.matrix_world], "f4").T.ravel()


def to_world(m, co):
    """`mul_m4_v3`, with its order of additions."""
    m = m.reshape(4, 4)
    return np.stack([co[:, 0] * m[0, i] + co[:, 1] * m[1, i] + m[2, i] * co[:, 2] + m[3, i] for i in range(3)], 1)


def coordinates(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    a = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", a)
    ev.to_mesh_clear()
    return a.reshape(-1, 3)


def triangles(me):
    me.calc_loop_triangles()
    return np.array([t.vertices[:] for t in me.loop_triangles], "i4").reshape(-1, 3)


def weights(ob, name):
    i = ob.vertex_groups[name].index
    out = []
    for v in ob.data.vertices:
        w = [g.weight for g in v.groups if g.group == i]
        out.append(w[0] if w else (-1.0 if name == "pin" else 0.0))
    return out


def dump_settings(f, name, st, co):
    f.add(name + ".floats", "f", [getattr(st, k) for k in FLOATS])
    f.add(name + ".bools", "i", [getattr(st, k) for k in BOOLS]
          + [st.bending_model == "ANGULAR", st.quality, co.use_collision, co.use_self_collision, co.collision_quality])
    f.add(name + ".coll", "f", [getattr(co, k) for k in COLL_FLOATS])


def record(f, name, ob, frames, colliders=(), source=None, keep=1, digits=None):
    """Steps to frame `frames` and stores every `keep`th result. `source` is an object without the
    cloth whose evaluated mesh is what goes into it, where that moves."""
    sc = bpy.context.scene
    md = next(m for m in ob.modifiers if m.type == "CLOTH")
    me = ob.data
    f.add(name + ".verts", "f", [v.co[:] for v in me.vertices])
    f.add(name + ".edges", "i", [e.vertices[:] for e in me.edges])
    f.add(name + ".offsets", "i", [p.loop_start for p in me.polygons] + [len(me.loops)])
    f.add(name + ".corner_verts", "i", [l.vertex_index for l in me.loops])
    f.add(name + ".corner_edges", "i", [l.edge_index for l in me.loops])
    f.add(name + ".tris", "i", triangles(me))
    if md.settings.rest_shape_key:
        f.add(name + ".rest", "f", [p.co[:] for p in md.settings.rest_shape_key.data])
    dump_settings(f, name, md.settings, md.collision_settings)
    f.add(name + ".world", "f", [*(sc.gravity[:] if sc.use_gravity else (0, 0, 0)), md.settings.effector_weights.gravity])
    for k in list(GROUPS) + list(COLL_GROUPS):
        if k in ob.vertex_groups:
            f.add(f"{name}.group.{k}", "f", weights(ob, k))
    out, mats, given = [], [], []
    walls = [[] for _ in colliders]
    for fr in range(1, frames + 1):
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        out.append(coordinates(ob, dg))
        mats.append(matrix(ob.evaluated_get(dg)))
        if source:
            given.append(coordinates(source, dg))
        for w, c in zip(walls, colliders):
            w.append(to_world(matrix(c.evaluated_get(dg)), coordinates(c, dg)))
    f.add(name + ".keep", "i", [keep, frames])
    f.add(name + ".frames", "f", np.array(out)[::keep])
    moving = any((m != mats[0]).any() for m in mats)
    f.add(name + ".matrix", "f", mats if moving else mats[:1])
    if source:
        f.add(name + ".input", "f", given)
    for i, (w, c) in enumerate(zip(walls, colliders)):
        p = c.collision
        still = all((x == w[0]).all() for x in w)
        f.add(f"{name}.wall{i}.verts", "f", w[:1] if still else w)
        f.add(f"{name}.wall{i}.tris", "i", triangles(c.data))
        f.add(f"{name}.wall{i}.floats", "f", [p.thickness_outer, p.cloth_friction, p.absorption])
        f.add(f"{name}.wall{i}.flags", "i", [p.use_culling, p.use_normal])
    move = float(np.abs(out[-1] - out[0]).max())
    print(f"{name}: {len(me.vertices)} vertices, moved {move:.3f}, finite {np.isfinite(out[-1]).all()}")
    return np.array(out)


KINDS = ["NONE", "FORCE", "VORTEX", "MAGNET", "WIND", "GUIDE", "TEXTURE", "HARMONIC", "CHARGE", "LENNARDJ", "BOID",
         "TURBULENCE", "DRAG"]
SHAPES = ["POINT", "PLANE", "SURFACE", "POINTS", "LINE"]
FIELD = ["strength", "flow", "wind_factor", "size", "falloff_power", "noise"]


def field(kind, at, turn=(0, 0, 0), **props):
    ob = bpy.data.objects.new("field", None)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = at, turn
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.forcefield_toggle()
    ob.field.type = kind
    ob.field.seed = 7
    for k, v in props.items():
        setattr(ob.field, k, v)
    return ob


def dump_fields(f, name, obs):
    bpy.context.view_layer.update()
    f.add(name + ".fields", "i", [[KINDS.index(o.field.type), SHAPES.index(o.field.shape), o.field.use_absorption]
                                  for o in obs])
    f.add(name + ".field_floats", "f", [[getattr(o.field, k) for k in FIELD] for o in obs])
    f.add(name + ".field_matrix", "f", [matrix(o) for o in obs])
