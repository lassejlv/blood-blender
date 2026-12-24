# SPDX-License-Identifier: GPL-3.0-or-later
"""Every mesh primitive from the real Blender, for pkg/ops/primitives_tests.blood.

    ~/blender/blender -b --factory-startup -P pkg/ops/fixtures/primitives.py
"""
import json
import os

import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
PLACE = {"location": (1, 2, 3), "rotation": (0.1, 0.2, 0.3)}
FILLS = ("NOTHING", "NGON", "TRIFAN")
CASES = [("plane", {}), ("plane", {"size": 3.5, "calc_uvs": False}), ("cube", {}), ("cube", {"size": 0.3, "scale": (1, 2, 3), **PLACE}),
         ("grid", {}), ("grid", {"x_subdivisions": 2, "y_subdivisions": 3, "size": 5}), ("monkey", {}), ("monkey", {"size": 1.3})]
CASES += [("circle", {"vertices": n, "fill_type": f}) for n in (3, 4, 9, 32) for f in FILLS]
CASES += [("cylinder", {"vertices": n, "end_fill_type": f}) for n in (3, 4, 5, 9, 32) for f in FILLS]
CASES += [("cylinder", {"radius": 0.4, "depth": 5, "scale": (1, 2, 3), **PLACE})]
CASES += [("cone", {"vertices": n, "end_fill_type": f, **r}) for n in (3, 4, 7) for f in FILLS
          for r in ({}, {"radius1": 0, "radius2": 1.5}, {"radius1": 0.5, "radius2": 1})]
CASES += [("cone", {}), ("cone", {"radius1": 0, "radius2": 0})]
CASES += [("uv_sphere", {"segments": s, "ring_count": r}) for s, r in ((3, 3), (4, 3), (5, 3), (4, 4), (5, 4), (8, 5), (32, 16), (7, 12))]
CASES += [("uv_sphere", {"radius": 2.5, "scale": (1, 2, 3)})]
CASES += [("ico_sphere", {"subdivisions": n, "radius": r}) for n, r in ((1, 1), (2, 1), (3, 2.5), (4, 1))]
CASES += [("quad_sphere", {"segments": s, "method": m}) for s in (1, 2, 3, 4) for m in ("EVEN_AREA", "EVEN_ANGLE")]
CASES += [("torus", {"major_segments": 3, "minor_segments": 4}), ("torus", {}), ("torus", {"mode": "EXT_INT", "major_segments": 9, "minor_segments": 5, **PLACE})]


def f32(x):
    return float("%.9g" % x)


out = []
for name, args in CASES:
    getattr(bpy.ops.mesh, "primitive_%s_add" % name)(**args)
    o = bpy.context.object
    m = o.data
    uv = m.uv_layers.active
    out.append({
        "op": "mesh.primitive_%s_add" % name, "args": args, "name": o.name.split(".")[0],
        "location": [f32(x) for x in o.location], "rotation": [f32(x) for x in o.rotation_euler], "scale": list(o.scale),
        "verts": [f32(x) for v in m.vertices for x in v.co],
        "edges": [v for e in m.edges for v in e.vertices],
        "faces": [list(p.vertices) for p in m.polygons],
        "smooth": sum(p.use_smooth for p in m.polygons),
        "uvs": [f32(x) for d in uv.data for x in d.uv] if uv else [],
    })
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "primitives.json")
with open(path, "w") as f:
    f.write("[" + ",\n".join(json.dumps(c, separators=(",", ":")) for c in out) + "]\n")
