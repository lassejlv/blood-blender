# SPDX-License-Identifier: GPL-3.0-or-later
"""What the mesh primitives do to a mesh that is being edited or sculpted, from the real Blender, for
pkg/ops/primitives_into_tests.blood. The mesh they start from is in the file too.

    ~/blender/blender -b --factory-startup -P pkg/ops/fixtures/primitives_into.py
"""
import json
import os

import bpy

PLACE = {"location": (1, 2, 3), "rotation": (0.1, 0.2, 0.3)}
SHAPES = [("plane", {}), ("cube", {}), ("cube", {"size": 0.3, "scale": (1, 2, 3), **PLACE}), ("cube", {"calc_uvs": False}), ("circle", {"vertices": 5, "fill_type": "NGON"}),
          ("circle", {"vertices": 4}), ("cylinder", {"vertices": 5, **PLACE}), ("cone", {"vertices": 4}), ("ico_sphere", {"subdivisions": 1}), ("grid", {"x_subdivisions": 2, "y_subdivisions": 3}),
          ("monkey", {}), ("torus", {"major_segments": 3, "minor_segments": 4, **PLACE})]


def f32(x):
    return float("%.9g" % x)


def plain(x):
    return [f32(y) for y in x] if hasattr(x, "__len__") and not isinstance(x, str) else f32(x) if isinstance(x, float) else x


def mesh_of(m):
    out = {"verts": [f32(x) for v in m.vertices for x in v.co], "edges": [v for e in m.edges for v in e.vertices], "faces": [list(p.vertices) for p in m.polygons], "attributes": {}}
    for a in m.attributes:
        if a.name in ("position", ".edge_verts", ".corner_vert", ".corner_edge"):
            continue
        key = {"FLOAT2": "vector", "FLOAT_VECTOR": "vector", "FLOAT_COLOR": "color", "BYTE_COLOR": "color"}.get(a.data_type, "value")
        out["attributes"][a.name] = {"type": a.data_type, "domain": a.domain, "values": [plain(getattr(d, key)) for d in a.data]}
    for i, k in enumerate(m.shape_keys.key_blocks if m.shape_keys else []):
        out["attributes"][".shape_key.%d" % i] = {"type": "FLOAT_VECTOR", "domain": "POINT", "values": [plain(d.co) for d in k.data]}
    out["groups"] = [[[g.group, f32(g.weight)] for g in v.groups] for v in m.vertices]
    out["active_uv"] = m.uv_layers.active.name if m.uv_layers.active else ""
    return out


def start(kind):
    """`bare` is a cube without anything, `keyed` one with shape keys and `rich` one with everything else."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(calc_uvs=kind == "rich")
    o = bpy.context.object
    if kind == "keyed":
        o.shape_key_add(name="Basis")
        for d in o.shape_key_add(name="Up", from_mix=False).data:
            d.co.z += 1
        o.active_shape_key_index = 0
    if kind != "rich":
        return o
    o.location, o.rotation_euler, o.scale = (0.5, -1, 2), (0.3, -0.2, 0.7), (1, 2, 0.5)
    m = o.data
    m.uv_layers.new(name="Second")
    m.uv_layers.active = m.uv_layers["Second"]
    m.shade_smooth()
    m.color_attributes.new("Painted", "FLOAT_COLOR", "POINT")
    m.color_attributes.new("Bytes", "BYTE_COLOR", "CORNER")
    for name, kind, domain in (("number", "FLOAT", "POINT"), ("count", "INT", "FACE"), ("on", "BOOLEAN", "EDGE")):
        a = m.attributes.new(name, kind, domain)
        for i, d in enumerate(a.data):
            d.value = i % 2 == 1 if kind == "BOOLEAN" else i + 1
    g = o.vertex_groups.new(name="Some")
    g.add([1, 3], 0.5, "REPLACE")
    for i in range(2):
        m.materials.append(bpy.data.materials.new("M%d" % i))
    o.active_material_index = 1
    m.polygons[2].material_index = 1
    m.vertices[0].hide = True
    bpy.context.view_layer.update()
    return o


out = []
for kind in ("bare", "keyed", "rich"):
    o = start(kind)
    case = {"start": kind, "object": o.name, "location": plain(o.location), "rotation": plain(o.rotation_euler), "scale": plain(o.scale), "mesh": mesh_of(o.data), "adds": []}
    # In Sculpt Mode Blender deletes the shape keys.
    for mode in ("EDIT",) if kind == "keyed" else ("EDIT", "SCULPT"):
        for name, args in SHAPES:
            if name == "monkey" and (kind, mode) != ("bare", "EDIT"):
                continue
            o = start(kind)
            # Without an undo step to add to, Blender crashes in Sculpt Mode in the background.
            bpy.ops.ed.undo_push(message="start")
            bpy.ops.object.mode_set(mode=mode)
            bpy.ops.ed.undo_push(message="mode")
            getattr(bpy.ops.mesh, "primitive_%s_add" % name)(**args)
            now = bpy.context.object
            entry = {"mode": mode, "op": "mesh.primitive_%s_add" % name, "args": args, "active": now.name, "now": now.mode, "objects": sorted(x.name for x in bpy.data.objects)}
            bpy.ops.object.mode_set(mode="OBJECT")
            entry["mesh"] = mesh_of(now.data)
            case["adds"].append(entry)
    out.append(case)
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "primitives_into.json")
with open(path, "w") as f:
    f.write(json.dumps(out, separators=(",", ":")).replace('{"mode"', '\n{"mode"') + "\n")
