# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare cache transitions and sample whole baked grids in non-sequential order."""
import tempfile
import bpy
import drivers
import items


def gas_bake(case, w):
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_cube_add(size=1)
    bpy.ops.object.quick_smoke()
    ob = bpy.context.object
    domain = ob.modifiers[0].domain_settings
    name = case["feature"].split(".")[-1]
    out = {}

    def pause(s, *_):
        if s.frame_current == 3 and domain.is_cache_baking_any:
            bpy.ops.fluid.pause_bake()

    def flags():
        return [scene.frame_current, domain.cache_frame_pause_data,
                *(getattr(domain, "has_cache_baked_" + k) for k in ("data", "noise", "mesh", "particles", "guide", "any"))]

    with tempfile.TemporaryDirectory() as folder:
        domain.cache_directory = folder
        domain.cache_type = "ALL"
        domain.cache_data_format = "UNI"
        domain.resolution_max = 12
        domain.cache_frame_end = 5
        domain.cache_resumable = True
        scene.frame_set(2)
        before = flags()
        if name == "pause_bake":
            bpy.app.handlers.frame_change_post.append(pause)
        try:
            assert "FINISHED" in bpy.ops.fluid.bake_all()
        finally:
            if name == "pause_bake":
                bpy.app.handlers.frame_change_post.remove(pause)
        if name.startswith("free"):
            before = flags()
            assert "FINISHED" in getattr(bpy.ops.fluid, name)()
        after = flags()
        out["cache"] = items.values(after, w)
        if not name.startswith("free"):
            for t in (1, 3, 2):
                scene.frame_set(t)
                grid = drivers.evaluated(ob).modifiers[0].domain_settings
                out[f"density {t}"] = items.values(grid.density_grid[:], w)
                out[f"velocity {t}"] = items.values(grid.velocity_grid[:], w, 3)
        changed = after[1] == 3 if name == "pause_bake" else before != after
    return {"changed": changed, "out": out}
