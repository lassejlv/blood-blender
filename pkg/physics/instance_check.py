# SPDX-License-Identifier: GPL-3.0-or-later
"""Collection instance weights, order and active item for a particle system."""
import bpy
import items


def instance_edit(case, w):
    bpy.ops.mesh.primitive_plane_add()
    bpy.ops.object.particle_system_add()
    ps = bpy.context.object.particle_systems.active
    s = ps.settings
    group = bpy.data.collections.new("Things")
    for name in ("Red", "Green", "Blue"):
        group.objects.link(bpy.data.objects.new(name, None))
    s.render_type = "COLLECTION"
    s.instance_collection = group
    s.use_collection_count = True
    s.instance_weights[1].count = 3
    s.active_instanceweight_index = 1
    op = case["feature"].split(".")[-1]
    if op == "dupliob_refresh":
        group.objects.link(bpy.data.objects.new("White", None))

    def snapshot():
        return ([i.name.rsplit(": ", 1)[0] for i in s.instance_weights],
                [s.active_instanceweight_index, *(i.count for i in s.instance_weights)])

    before = snapshot()
    with bpy.context.temp_override(particle_system=ps):
        assert "FINISHED" in getattr(bpy.ops.particle, op)()
    names, weights = snapshot()
    return {"changed": before != (names, weights), "out": {"order": items.text(names), "weights": items.values(weights, w)}}
