# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 point cache flags, in-memory samples and vertex positions after rewinding."""
import re
import bpy
import drivers
import items


def point_cache(case, w):
    bpy.ops.mesh.primitive_plane_add()
    ob = bpy.context.object
    bpy.ops.object.modifier_add(type="SOFT_BODY" if case["soft"] else "CLOTH")
    modifier = ob.modifiers[0]
    if case["soft"]:
        modifier.settings.use_goal = False
    cache = modifier.point_cache
    cache.frame_end = 8
    scene = bpy.context.scene
    for frame in range(1, 6):
        scene.frame_set(frame)
    op = case["feature"].split(".")[-1]
    if op in ("add", "remove"):
        with bpy.context.temp_override(point_cache=cache):
            bpy.ops.ptcache.bake(bake=True)
            if op == "remove":
                bpy.ops.ptcache.add()
        before = len(modifier.point_cache.point_caches)
        with bpy.context.temp_override(point_cache=modifier.point_cache):
            assert "FINISHED" in getattr(bpy.ops.ptcache, op)()
        cache = modifier.point_cache
        values = [len(cache.point_caches), cache.point_caches.active_index, cache.is_baked, cache.frame_start, cache.frame_end]
        return {"changed": values[0] != before, "out": {"slots": items.values(values, w)}}
    with bpy.context.temp_override(point_cache=cache):
        if op.startswith("free"):
            bpy.ops.ptcache.bake(bake=True)
        before = cache.is_baked
        result = getattr(bpy.ops.ptcache, op)(**case.get("props", {}))
    assert "FINISHED" in result
    count = int(re.match(r"\d+", cache.info).group())
    changed = cache.is_baked != before
    out = {"cache": items.values([cache.is_baked, count, scene.frame_current], w)}
    for frame in (5, 3, 4):
        scene.frame_set(frame)
        out[f"frame {frame}"] = items.values([v.co[:] for v in drivers.evaluated(ob).data.vertices], w, 3)
    return {"changed": changed, "out": out}
