# SPDX-License-Identifier: GPL-3.0-or-later
"""Live checks of blenkernel/intern/softbody.cc and effect.cc via Blender's dependency graph."""
import bpy
import drivers
import items
import numpy as np


def soft(case, w):
    obj = drivers.add_object("sheet", items.make_mesh(case["mesh"]))
    settings = obj.modifiers.new("soft", "SOFT_BODY").settings
    group = obj.vertex_groups.new(name="pin")
    group.add(case["pins"], 1.0, "REPLACE")
    settings.vertex_group_goal = group.name
    items.set_props(settings, case["props"])
    out = {}
    for frame in range(1, max(case["read"]) + 1):
        bpy.context.scene.frame_set(frame)
        if frame in case["read"]:
            mesh = drivers.evaluated(obj).data
            out[f"frame {frame}"] = items.mesh(mesh, w)
    changed = any((v.co - u.co).length > 0.001 for v, u in zip(mesh.vertices, obj.data.vertices))
    return {"changed": changed, "out": out}


def force(case, w):
    kind = case["feature"].split(".")[1]
    mesh = bpy.data.meshes.new("emitter")
    mesh.from_pydata([case["position"]], [], [])
    obj = drivers.add_object("emitter", mesh)
    obj.modifiers.new("particles", "PARTICLE_SYSTEM")
    s = obj.particle_systems[0].settings
    s.count, s.frame_start, s.frame_end, s.lifetime = 1, 1, 1, 100
    s.emit_from, s.normal_factor, s.object_align_factor = "VERT", 0.0, case["velocity"]
    s.physics_type, s.integrator = "NEWTON", "EULER"
    s.mass, s.particle_size = 1.0, case["size"]
    s.effector_weights.gravity = 0.0
    src = drivers.add_object("field", None)
    bpy.context.view_layer.objects.active = src
    bpy.ops.object.forcefield_toggle()
    src.field.type = kind
    src.field.seed = 7
    items.set_props(src.field, case["props"])
    if kind == "CHARGE":
        s.force_field_1.type, s.force_field_1.strength = "CHARGE", 0.6
        s.use_self_effect = False
    if kind == "TEXTURE":
        src.field.texture = bpy.data.textures.new("gradient", "BLEND")
    positions, velocities = [], []
    for frame in range(1, 5):
        bpy.context.scene.frame_set(frame)
        p = drivers.evaluated(obj).particle_systems[0].particles[0]
        positions.append(p.location[:])
        velocities.append(p.velocity[:])
    return {"changed": bool(np.max(np.abs(np.diff(velocities, axis=0))) > 1e-6),
            "out": {"location": items.values(positions, w, 3), "velocity": items.values(velocities, w, 3)}}
