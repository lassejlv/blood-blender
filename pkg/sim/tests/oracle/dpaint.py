# SPDX-License-Identifier: GPL-3.0-or-later
"""Dynamic paint on the vertices of a small bumpy grid, frame by frame.

Displace and wave surfaces are read from the evaluated vertices (only z is kept, the largest part
of a move along the normal), weights from the vertex group, and
paint from the byte colours that the modifier writes (colour and wetness).

The wave, smudge and speed settings of a brush have no update callback, so the brush is tagged by
hand. A canvas that moves is painted where it was on the frame before: Blender declares no relation
between the paint and the transform of the same object. The script records the transforms as they
are, and the test passes the earlier one.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix, positions

f = Fix()
NAMES = []
N = 14
KINDS = ["PAINT", "DISPLACE", "WEIGHT", "WAVE"]
SOURCES = ["VOLUME", "DISTANCE", "VOLUME_DISTANCE", "PARTICLE_SYSTEM", "POINT"]
FALLOFFS = ["CONSTANT", "SMOOTH", "RAMP"]
RAYS = ["CANVAS", "BRUSH", "Z_AXIS"]
WAVES = ["CHANGE", "DEPTH", "FORCE", "REFLECT"]
S_FLOATS = ["color_dry_threshold", "brush_influence_scale", "brush_radius_scale", "depth_clamp", "displace_factor",
            "spread_speed", "color_spread_speed", "drip_velocity", "drip_acceleration", "shrink_speed", "wave_damping",
            "wave_speed", "wave_timescale", "wave_spring", "wave_smoothness"]
S_INTS = ["use_antialiasing", "frame_substeps", "use_drying", "use_dry_log", "dry_speed", "use_dissolve",
          "use_dissolve_log", "dissolve_speed", "use_incremental_displace", "use_spread", "use_drip", "use_shrink",
          "use_wave_open_border"]
B_FLOATS = ["paint_alpha", "paint_wetness", "paint_distance", "smooth_radius", "solid_radius", "velocity_max",
            "smudge_strength", "wave_factor", "wave_clamp"]
B_INTS = ["use_absolute_alpha", "use_paint_erase", "use_proximity_project", "use_proximity_ramp_alpha",
          "invert_proximity", "use_negative_volume", "use_particle_radius", "use_velocity_alpha", "use_velocity_color",
          "use_velocity_depth", "use_smudge"]


def linear(ob):
    for fc in ob.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"


def cols(m):
    return [[r[c] for r in m] for c in range(4)]


def shared(me, bd):
    """Every case has the same canvas and brush mesh."""
    f.add("verts", "f", [v.co[:] for v in me.vertices])
    f.add("normals", "f", [v.vector[:] for v in me.vertex_normals])
    f.add("edges", "i", [e.vertices[:] for e in me.edges])
    f.add("corners", "i", [l.vertex_index for l in me.loops])
    bd.calc_loop_triangles()
    f.add("brush_verts", "f", [v.co[:] for v in bd.vertices])
    f.add("brush_normals", "f", [v.vector[:] for v in bd.vertex_normals])
    f.add("brush_tris", "i", [t.vertices[:] for t in bd.loop_triangles])


def setup(kind, frames, path=((-0.7, -0.4, 0.1), (0.7, 0.5, 0.0)), surface=None, brush=None, canvas_move=None, ramp=None, image=False,
          particles=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.frame_end = frames
    r = np.random.RandomState(4)
    co = [(2 * i / (N - 1) - 1, 2 * j / (N - 1) - 1, 0.06 * r.rand()) for j in range(N) for i in range(N)]
    faces = [(j * N + i, j * N + i + 1, (j + 1) * N + i + 1, (j + 1) * N + i) for j in range(N - 1) for i in range(N - 1)]
    me = bpy.data.meshes.new("canvas")
    me.from_pydata(co, [], faces)
    ob = bpy.data.objects.new("canvas", me)
    sc.collection.objects.link(ob)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=0.35)
    br = bpy.context.object
    for fr, at in ((1, path[0]), (frames, path[1])):
        br.location = at
        br.keyframe_insert("location", frame=fr)
    linear(br)
    if canvas_move:
        for fr, at in ((1, (0, 0, 0)), (frames, canvas_move)):
            ob.location = at
            ob.keyframe_insert("location", frame=fr)
        linear(ob)
    sc.frame_set(1)
    if particles:
        br.modifiers.new("particles", "PARTICLE_SYSTEM")
        ps = br.particle_systems[-1]
        for k, v in particles.items():
            setattr(ps.settings, k, v)
    bm = br.modifiers.new("dp", "DYNAMIC_PAINT")
    bm.ui_type = "BRUSH"
    bpy.context.view_layer.objects.active = br
    bpy.ops.dpaint.type_toggle(type="BRUSH")
    b = bm.brush_settings
    for k, v in (brush or {}).items():
        setattr(b, k, v)
    if particles:
        b.particle_system = ps
    br.update_tag()
    if ramp:
        for el, (at, c) in zip(b.paint_ramp.elements, ramp):
            el.position, el.color = at, c
    bpy.context.view_layer.objects.active = ob
    cm = ob.modifiers.new("dp", "DYNAMIC_PAINT")
    cm.ui_type = "CANVAS"
    bpy.ops.dpaint.type_toggle(type="CANVAS")
    s = cm.canvas_settings.canvas_surfaces[0]
    if image:
        s.surface_format = "IMAGE"
    s.surface_type = kind
    s.frame_start, s.frame_end = 1, frames
    for k, v in (surface or {}).items():
        setattr(s, k, v)
    return sc, ob, br, s, b


def record(name, kind, frames, sc, ob, br, s, b, canvas_m):
    cm = ob.modifiers["dp"]
    me = ob.data
    brush_m = []
    f.add(f"{name}.init", "f", s.init_color if s.init_color_type == "COLOR" else [])
    # The brush at every moment the solver asks for: frame 0, then each sub-step. This comes last,
    # because it steps the scene again.
    steps = s.frame_substeps + 1
    cm.show_viewport = False
    for k in range(frames * steps + 1):
        sc.frame_set(k // steps, subframe=(k % steps) / steps)
        brush_m.append(cols(br.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world))
    if not NAMES:
        shared(me, br.data)
    if b.use_proximity_project and b.ray_direction == "BRUSH":
        # A sphere's mean normal is roundoff-sized. Even the order of the faces in a
        # newly-created sphere can change its direction, so keep this brush's own normals.
        f.add(f"{name}.normals", "f", [v.vector[:] for v in br.data.vertex_normals])
    f.add(f"{name}.brush_matrix", "f", brush_m)
    f.add(f"{name}.canvas_matrix", "f", canvas_m)
    f.add(f"{name}.surface_floats", "f", [getattr(s, k) for k in S_FLOATS])
    f.add(f"{name}.surface_ints", "i", [KINDS.index(kind)] + [int(getattr(s, k)) for k in S_INTS])
    f.add(f"{name}.brush_floats", "f", [getattr(b, k) for k in B_FLOATS] + list(b.paint_color))
    f.add(f"{name}.brush_ints", "i", [SOURCES.index(b.paint_source), FALLOFFS.index(b.proximity_falloff),
                                      RAYS.index(b.ray_direction), WAVES.index(b.wave_type)]
          + [int(getattr(b, k)) for k in B_INTS])
    f.add(f"{name}.paint_ramp", "f", [[e.position, *e.color] for e in b.paint_ramp.elements])
    f.add(f"{name}.velocity_ramp", "f", [[e.position, *e.color] for e in b.velocity_ramp.elements])
    f.add(f"{name}.frames", "i", [frames])


def case(name, kind, frames, path=((-0.7, -0.4, 0.1), (0.7, 0.5, 0.0)), surface=None, brush=None, canvas_move=None, ramp=None,
         particles=None, scale=None, force=None, second=False):
    sc, ob, br, s, b = setup(kind, frames, path, surface, brush, canvas_move, ramp, particles=particles)
    if scale:
        ob.scale = scale
        f.add(f"{name}.scale", "f", ob.scale)
    if force:
        bpy.ops.object.effector_add(type="FORCE", location=(0.45, -0.6, 0.01))
        effector = bpy.context.object
        effector.field.strength = force
        bpy.context.view_layer.update()
        f.add(f"{name}.force", "f", [effector.field.strength, effector.field.falloff_power])
        f.add(f"{name}.field_matrix", "f", cols(effector.matrix_world))
        bpy.context.view_layer.objects.active = ob
    if second:
        other = br.copy()
        sc.collection.objects.link(other)
        other.animation_data_clear()
        other.location = (0.03, 0.11, 0.05)
        other.modifiers["dp"].brush_settings.paint_color = (0.8, 0.17, 0.1)
        other.update_tag()
        f.add(f"{name}.second", "f", [*other.location, *other.modifiers["dp"].brush_settings.paint_color])
    if kind == "PAINT":
        bpy.ops.dpaint.output_toggle(output="A")
        bpy.ops.dpaint.output_toggle(output="B")
    if kind == "WEIGHT":
        ob.vertex_groups.new(name=s.output_name_a or "dp_weight")
        s.output_name_a = ob.vertex_groups[0].name
    out, wet, canvas_m = [], [], []
    for fr in range(1, frames + 1):
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        m = ev.data
        if particles:
            system = br.evaluated_get(dg).particle_systems[-1]
            live = [p for p in system.particles if p.alive_state in ("ALIVE", "DYING")]
            f.add(f"{name}.particles.{fr}", "f", [[*p.location, *p.velocity, p.size] for p in live])
            if fr == 1:
                part = system.settings
                f.add(f"{name}.particle_settings", "f", [part.particle_size, part.size_random, part.timestep])
        if kind in ("DISPLACE", "WAVE"):
            xyz = positions(ob, dg)
            out.append(xyz if scale else xyz[:, 2])
        elif kind == "WEIGHT":
            w = np.zeros(len(m.vertices), "f4")
            for v in m.vertices:
                for g in v.groups:
                    w[v.index] = g.weight
            out.append(w)
        else:
            c = np.zeros((len(m.vertices), 4), "u1")
            d = np.zeros(len(m.vertices), "u1")
            ca, wa = m.color_attributes[s.output_name_a], m.color_attributes[s.output_name_b]
            for l in m.loops:
                c[l.vertex_index] = [round(x * 255) for x in ca.data[l.index].color_srgb]
                d[l.vertex_index] = round(wa.data[l.index].color_srgb[0] * 255)
            out.append(c)
            wet.append(d)
        canvas_m.append(cols(ev.matrix_world))
    record(name, kind, frames, sc, ob, br, s, b, canvas_m)
    a = np.array(out)
    f.add(f"{name}.out", "b" if kind == "PAINT" else "f", a)
    if wet:
        f.add(f"{name}.wet", "b", wet)
    print(name, "values changed", int((a[-1] != a[0]).sum()), "of", a[0].size, "max", float(np.abs(a).max()))
    NAMES.append(name)


if __name__ == "__main__":
    case("displace", "DISPLACE", 8)
    case("displace_smooth", "DISPLACE", 6, surface={"use_antialiasing": True, "depth_clamp": 0.2})
    case("displace_near", "DISPLACE", 6, brush={"paint_source": "POINT", "paint_distance": 0.5})
    case("wave", "WAVE", 16)
    case("wave_depth", "WAVE", 12, brush={"wave_type": "DEPTH", "wave_factor": 0.8},
         surface={"use_wave_open_border": True, "wave_timescale": 1.7, "wave_smoothness": 0.4})
    case("wave_reflect", "WAVE", 8, brush={"wave_type": "REFLECT"})
    case("wave_force", "WAVE", 12, brush={"wave_type": "FORCE", "wave_clamp": 0.15}, surface={"frame_substeps": 2})
    case("weight", "WEIGHT", 8, brush={"paint_source": "DISTANCE", "paint_distance": 0.4})
    case("weight_dissolve", "WEIGHT", 8, surface={"use_dissolve": True, "dissolve_speed": 10},
         brush={"paint_source": "VOLUME_DISTANCE", "paint_distance": 0.3, "proximity_falloff": "RAMP"},
         ramp=[(0.0, (1, 0, 0, 0.9)), (0.8, (0, 1, 0, 0.1))])
    case("paint", "PAINT", 8)
    case("paint_smooth", "PAINT", 8, surface={"use_antialiasing": True}, brush={"paint_source": "VOLUME_DISTANCE",
         "paint_distance": 0.25})
    case("erase", "PAINT", 6, brush={"use_paint_erase": True, "paint_alpha": 0.6}, surface={"init_color_type": "COLOR",
         "init_color": (0.9, 0.5, 0.1, 1.0)})
    case("incremental", "DISPLACE", 6, surface={"use_incremental_displace": True, "brush_influence_scale": 0.3})
    case("paint_near", "PAINT", 8, brush={"paint_source": "DISTANCE", "paint_distance": 0.5, "use_absolute_alpha": False,
                                          "paint_alpha": 0.6}, surface={"dry_speed": 8, "use_dry_log": False})
    case("paint_project", "PAINT", 6, brush={"paint_source": "DISTANCE", "paint_distance": 0.6,
                                             "use_proximity_project": True, "ray_direction": "Z_AXIS"},
         path=((-0.6, -0.4, 0.5), (0.6, 0.4, 0.5)))
    case("paint_speed", "PAINT", 8, brush={"use_velocity_alpha": True, "velocity_max": 0.4}, canvas_move=(0.0, 0.4, 0.0))
    case("smudge", "PAINT", 10, brush={"use_smudge": True, "smudge_strength": 0.6, "paint_alpha": 0.5})
    case("spread", "PAINT", 10, surface={"use_spread": True, "spread_speed": 1.5, "dry_speed": 40})
    case("shrink", "PAINT", 10, surface={"use_shrink": True, "shrink_speed": 2.0})
    case("drip", "PAINT", 10, surface={"use_drip": True, "drip_velocity": 0.5, "drip_acceleration": 0.3},
         canvas_move=(0.2, 0.0, 0.3))
    case("everything", "PAINT", 8, surface={"use_spread": True, "use_shrink": True, "use_dissolve": True,
                                            "dissolve_speed": 30, "frame_substeps": 1})
    f.add("names", "b", list(",".join(NAMES).encode()))
    f.save("tests/data/dpaint.fix")
