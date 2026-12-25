# SPDX-License-Identifier: GPL-3.0-or-later
"""Ocean geometry and UVs, plus the exact bytes of each foam and spray layer."""
import bpy
import tempfile
import time
from pathlib import Path
import drivers
import items


def ocean(case, w):
    ob = drivers.add_object("Sea", items.make_mesh(case["mesh"]))
    mod = ob.modifiers.new("Ocean", "OCEAN")
    items.set_props(mod, case["props"])
    me = drivers.evaluated(ob).data
    out = {"mesh": items.mesh(me, w)}
    for layer in me.color_attributes:
        if layer.data_type == "BYTE_COLOR":
            out[layer.name] = items.values([[round(v * 255) for v in x.color_srgb] for x in layer.data], w, 4)
            del out["mesh"]["attributes"][layer.name]
    changed = len(me.vertices) != len(ob.data.vertices) or any(
        (a.co - b.co).length > 0 for a, b in zip(me.vertices, ob.data.vertices)
    )
    return {"changed": changed, "out": out}


def bake(case, w):
    bpy.ops.mesh.primitive_cube_add()
    mod = bpy.context.object.modifiers.new("Ocean", "OCEAN")
    mod.viewport_resolution = mod.resolution = 3
    mod.frame_end = 3
    mod.time = 1.75
    mod.use_foam = mod.use_spray = mod.use_normals = case["layers"]
    out = {}
    with tempfile.TemporaryDirectory() as folder:
        mod.filepath = folder
        bpy.ops.object.ocean_bake(modifier=mod.name)
        expected = 15 if case["layers"] else 3
        for _ in range(200):
            files = sorted(Path(folder).glob("*.exr"))
            if len(files) == expected and all(p.stat().st_size for p in files):
                break
            time.sleep(0.025)
        assert len(files) == expected
        for path in files:
            image = bpy.data.images.load(str(path))
            image.colorspace_settings.name = "Non-Color"
            out[path.name] = items.image(image.pixels[:], *image.size, 4, w)
            bpy.data.images.remove(image)
    return {"changed": bool(out), "out": out}
