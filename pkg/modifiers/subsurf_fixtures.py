# SPDX-License-Identifier: GPL-3.0-or-later
"""Run with blender -b --factory-startup -P pkg/modifiers/subsurf_fixtures.py."""
import json
from pathlib import Path
import sys

import bpy

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder.parents[1] / "tools/parity/oracle"))
import items


def snapshot(name, mesh):
    data = items.mesh(mesh, items.Writer(folder, name))
    for attr in mesh.attributes:
        if attr.name in data["attributes"]:
            data["attributes"][attr.name]["type"] = attr.data_type
    (folder / (name + ".json")).write_text(json.dumps(data, separators=(",", ":")) + "\n")


def mesh_object(name, vertices, edges, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, edges, faces, shade_flat=False)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


wire = mesh_object("wire", [(0, 1, 0), (1, 1, 0), (2, -1, 0), (0, 0, 3)], [(0, 1), (1, 2)], [])
snapshot("subsurf_wire", wire.data)
obj = mesh_object("patch", [(0, 0, 0), (1, 0, 0), (1, 1, .3), (0, 1, .1), (2, 1, -.5)],
                  [], [(0, 1, 2, 3), (2, 1, 4)])
me = obj.data
for name, kind, domain, values in [
    ("crease_edge", "FLOAT", "EDGE", [.2, .6, .8, 0, .4, .2]),
    ("crease_vert", "FLOAT", "POINT", [0, 1, .4, 0, 0]),
    ("heat", "FLOAT", "POINT", [1, 2, 0, -1, .3]),
    ("sharp_face", "BOOLEAN", "FACE", [True, False]),
    ("sharp_edge", "BOOLEAN", "EDGE", [True, False, False, True, False, False]),
    ("material_index", "INT", "FACE", [0, 1]),
    ("mask", "FLOAT", "CORNER", [0, .3, .8, 1, .45, .2, .9]),
]:
    attr = me.attributes.new(name, kind, domain)
    attr.data.foreach_set("value", values)
uv = me.uv_layers.new(name="UVMap")
for i, loop in enumerate(me.loops):
    uv.uv[i].vector = me.vertices[loop.vertex_index].co.xy
snapshot("subsurf_patch", me)
mod = obj.modifiers.new("m", "SUBSURF")
mod.levels = 1
snapshot("subsurf_expected", obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
