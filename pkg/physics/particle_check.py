# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender particle_object.cc checks including the context system and ordered targets."""
import bpy
import drivers
import items


def particles(case, w):
    bpy.data.batch_remove(list(bpy.data.particles))
    bpy.ops.mesh.primitive_plane_add()
    ob = bpy.context.object
    for _ in range(case.get("systems", 1)):
        bpy.ops.object.particle_system_add()
    guide = case["feature"] == "force.GUIDE"
    _, module, name = ("op.object.particle_system_add" if guide else case["feature"]).split(".")
    owner = ob
    if name == "copy_particle_systems":
        owner.particle_systems[1].settings.count = 7
        bpy.ops.mesh.primitive_plane_add(location=(2, 0, 0))
        ob = bpy.context.object
        bpy.ops.object.particle_system_add()
        owner.select_set(True)
        bpy.context.view_layer.objects.active = owner

    def snapshot():
        numbers = [len(ob.particle_systems)]
        labels = []
        for i, ps in enumerate(ob.particle_systems):
            labels.extend([ob.modifiers[i].name, ps.name, ps.settings.name])
            numbers.extend([i == ob.particle_systems.active_index, ps.seed, ps.settings.count,
                            ps.active_particle_target_index, len(ps.targets)])
            for t in ps.targets:
                numbers.extend([t.system, t.time, t.duration])
        return numbers, labels

    with bpy.context.temp_override(particle_system=owner.particle_systems.active):
        if name.startswith("target_"):
            for i in range(2):
                bpy.ops.particle.new_target()
                ob.particle_systems.active.targets[i].time = 4 + i
            if name == "target_move_down":
                bpy.ops.particle.target_move_up()
        before = snapshot()
        result = getattr(getattr(bpy.ops, module), name)(**case.get("props", {}))
    assert "FINISHED" in result
    numbers, labels = snapshot()
    out = {"systems": items.values(numbers, w)}
    if labels:
        out["names"] = items.text(labels)
    if name == "particle_system_add" and len(ob.particle_systems) == 1:
        if guide:
            bpy.ops.object.effector_add(type="GUIDE")
        s = ob.particle_systems.active.settings
        s.count = 12
        s.frame_end = 1
        for frame in range(1, 21):
            bpy.context.scene.frame_set(frame)
            if frame in (1, 4, 20):
                data = drivers.evaluated(ob).particle_systems[0].particles
                out[f"positions {frame}"] = items.values([p.location[:] for p in data], w, 3)
                out[f"velocity {frame}"] = items.values([p.velocity[:] for p in data], w, 3)
    changed = before != (numbers, labels)
    if guide:
        changed = any(abs(p.velocity.x) > 0.001 for p in data)
    return {"changed": changed, "out": out}
