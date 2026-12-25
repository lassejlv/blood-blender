# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe the geometry notifier from optimize_exec in sculpt_ops.cc."""
import bpy
import drivers
import items


def run(case, writer):
    with drivers.window_override():
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4)
        bpy.ops.ed.undo_push(message="Initialize sculpt undo")
        bpy.ops.sculpt.sculptmode_toggle()
        obj = bpy.context.object
        bpy.context.view_layer.update()
        dirty = []

        def observe(scene, graph):
            for update in graph.updates:
                if update.id.original == obj and update.is_updated_geometry:
                    dirty.append(1)

        def consume():
            bpy.context.view_layer.update()
            marked = int(bool(dirty))
            dirty.clear()
            return marked

        bpy.app.handlers.depsgraph_update_post.append(observe)
        try:
            before = consume()
            bpy.ops.sculpt.optimize()
            after = consume()
            next_update = consume()
        finally:
            bpy.app.handlers.depsgraph_update_post.remove(observe)
        return {"out": {"dirty": items.values([before, after, next_update], writer),
                        "positions": items.values([x for v in obj.data.vertices for x in v.co], writer, 3)},
                "changed": before != after}
