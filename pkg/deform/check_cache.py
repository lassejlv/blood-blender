# SPDX-License-Identifier: GPL-3.0-or-later
"""Read the same MDD / PC2 bytes in Blender's MOD_meshcache.cc and Blood."""
from pathlib import Path
import tempfile

import bpy
import drivers
import items


def run(case, w):
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    props = case["props"]
    kind = props["cache_format"]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "motion." + kind.lower())
        path.write_bytes(bytes(case[kind]))
        modifier = ob.modifiers.new("cache", "MESH_CACHE")
        items.set_props(modifier, props)
        modifier.filepath = str(path)
        mesh = drivers.evaluated(ob).data
        return {"out": {"mesh": items.mesh(mesh, w)}, "changed": not drivers.same(ob.data, mesh)}


def sequence(case, w):
    source = drivers.add_object("Motion", items.make_mesh(case["mesh"], "MotionMesh"))
    bpy.context.view_layer.objects.active = source
    source.select_set(True)
    source.shape_key_add(name="Basis")
    for index, positions in enumerate(case["samples"], 1):
        key = source.shape_key_add(name=str(index), from_mix=False)
        for v, co in zip(key.data, positions):
            v.co = co
        for frame in range(1, len(case["samples"]) + 1):
            key.value = float(index == frame)
            key.keyframe_insert("value", frame=frame)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "motion.abc")
        bpy.ops.wm.alembic_export(filepath=str(path), start=1, end=len(case["samples"]),
                                  selected=True, as_background_job=False)
        bpy.ops.cachefile.open(filepath=str(path))
        cache = bpy.data.cache_files[path.name]
        ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
        modifier = ob.modifiers.new("cache", "MESH_SEQUENCE_CACHE")
        modifier.cache_file = cache
        modifier.object_path = "/Motion/MotionMesh"
        items.set_props(modifier, case.get("props"))
        bpy.context.scene.frame_set(case["frame"], subframe=case.get("subframe", 0))
        mesh = drivers.evaluated(ob).data
        result = {"out": {"mesh": items.mesh(mesh, w)}, "changed": not drivers.same(ob.data, mesh)}
        bpy.data.batch_remove([cache])
        return result
