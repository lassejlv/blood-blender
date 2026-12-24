# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the .fix files the Blood tests read, and builds the meshes they are about.

Run a script beside this one in the real Blender:
    ~/blender/blender --background --factory-startup --python pkg/uv/tests/oracle/NAME.py
"""
import math
import os
import random
import struct

import bmesh
import bpy
import numpy as np

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
KINDS = {"float32": 0, "int32": 1, "float64": 2, "uint8": 3}


def write(name, arrays):
    """Write tests/data/NAME.fix from a dict of names to numpy arrays (or lists)."""
    assert bpy.app.version == (5, 3, 1), bpy.app.version_string
    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, name + ".fix")
    with open(path, "wb") as f:
        f.write(b"UVFIX01\n")
        for key, value in arrays.items():
            a = np.asarray(value)
            if a.dtype == bool:
                a = a.astype(np.uint8)
            elif a.dtype.kind in "iu" and a.dtype != np.uint8:
                a = a.astype(np.int32)
            a = np.ascontiguousarray(a).ravel()
            k = key.encode()
            f.write(struct.pack("<I", len(k)) + k + struct.pack("<BQ", KINDS[a.dtype.name], a.size) + a.tobytes())
    print("wrote", os.path.normpath(path), os.path.getsize(path))


def get(items, prop, width, dtype):
    a = np.zeros(len(items) * width, dtype)
    items.foreach_get(prop, a)
    return a


def uvs(me):
    """The active UV map of a mesh that is not in edit mode."""
    return get(me.uv_layers.active.uv, "vector", 2, np.float32)


def mesh(name, me):
    """The arrays `Fixture.mesh` reads. The object must not be in edit mode."""
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    offsets = list(get(me.polygons, "loop_start", 1, np.int32)) + [len(me.loops)]
    return {
        name + ".positions": get(me.vertices, "co", 3, np.float32),
        name + ".edges": get(me.edges, "vertices", 2, np.int32),
        name + ".face_offsets": np.array(offsets, np.int32),
        name + ".corner_verts": get(me.loops, "vertex_index", 1, np.int32),
        name + ".corner_edges": get(me.loops, "edge_index", 1, np.int32),
        name + ".seams": get(me.edges, "use_seam", 1, bool),
        name + ".uvs": uvs(me),
    }


def add(name, bm):
    """Make `bm` the mesh of a new object, the only one, active and selected."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    return ob


def edit(ob):
    """Enter edit mode with everything selected, UVs too."""
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    with uv_editor():
        bpy.ops.uv.select_all(action="SELECT")


def done(ob):
    """Leave edit mode and give the mesh back."""
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob.data


def uv_editor():
    """The context of a UV editor. Some operators (stitch) crash or refuse without one."""
    window = bpy.context.window_manager.windows[0]
    areas = [a for a in window.screen.areas if a.ui_type == "UV"]
    area = areas[0] if areas else next(a for a in window.screen.areas if a.type == "DOPESHEET_EDITOR")
    area.ui_type = "UV"
    region = next(r for r in area.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


# Meshes. Each returns a new bmesh, the same one every time.


def seam_where(bm, test):
    for e in bm.edges:
        e.seam = bool(test(e))
    return bm


def cube(cuts=0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    if cuts:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    return bm


def sphere(u=16, v=8):
    """A ball cut open from pole to pole."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1.0)
    return seam_where(bm, lambda e: all(abs(w.co.y) < 1e-5 and w.co.x >= -1e-5 for w in e.verts))


def cylinder(n=16):
    """A tube with two caps, all cut apart, and the tube cut open."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=1.0, radius2=0.6, depth=2.0)
    bm.edges.ensure_lookup_table()
    side = next(e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1.0)
    return seam_where(bm, lambda e: e == side or any(len(f.verts) > 4 for f in e.link_faces))


def torus(major=24, minor=10):
    bm = bmesh.new()
    rings = []
    for i in range(major):
        a = 2 * math.pi * i / major
        rings.append([
            bm.verts.new(((1 + 0.35 * math.cos(b)) * math.cos(a), (1 + 0.35 * math.cos(b)) * math.sin(a), 0.35 * math.sin(b)))
            for b in (2 * math.pi * j / minor for j in range(minor))
        ])
    for i in range(major):
        for j in range(minor):
            a, b = rings[i], rings[(i + 1) % major]
            bm.faces.new((a[j], b[j], b[(j + 1) % minor], a[(j + 1) % minor]))
    bm.verts.index_update()
    first = {v.index for v in rings[0]}
    line = {r[0].index for r in rings}
    return seam_where(bm, lambda e: all(v.index in first for v in e.verts) or all(v.index in line for v in e.verts))


def hills(n=12, height=0.35, seed=1, holes=0):
    """A square sheet with bumps, and holes if asked for."""
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=1.0)
    waves = [(rng.uniform(1, 4), rng.uniform(1, 4), rng.uniform(0, 6)) for _ in range(5)]
    for v in bm.verts:
        v.co.z = height * sum(math.sin(a * v.co.x + b * v.co.y + c) for a, b, c in waves) / 2
    if holes:
        bm.faces.ensure_lookup_table()
        inner = [f for f in bm.faces if not any(e.is_boundary for e in f.edges)]
        bmesh.ops.delete(bm, geom=rng.sample(inner, holes), context="FACES_ONLY")
    return bm


def monkey(seams=True):
    """Suzanne: triangles and quads, several pieces, eye holes."""
    bm = bmesh.new()
    bmesh.ops.create_monkey(bm)
    if seams:
        seam_where(bm, lambda e: all(abs(v.co.x) < 1e-5 for v in e.verts) and max(v.co.y for v in e.verts) > -0.3)
    return bm


def star(points=7, depth=0.3):
    """A solid whose two caps are concave polygons, all faces cut apart."""
    bm = bmesh.new()
    ring = [(math.cos(math.pi * i / points) * (1.0 if i % 2 else 0.45), math.sin(math.pi * i / points) * (1.0 if i % 2 else 0.45)) for i in range(2 * points)]
    low = [bm.verts.new((x, y, 0)) for x, y in ring]
    high = [bm.verts.new((x, y, depth)) for x, y in ring]
    bm.faces.new(low[::-1])
    bm.faces.new(high)
    for i in range(2 * points):
        k = (i + 1) % (2 * points)
        bm.faces.new((low[i], low[k], high[k], high[i]))
    return seam_where(bm, lambda e: True)


MESHES = {
    "cube": cube,
    "cube_cut": lambda: seam_where(cube(3), lambda e: e.calc_face_angle(0) > 0.1),
    "sphere": sphere,
    "cylinder": cylinder,
    "torus": torus,
    "hills": hills,
    "holes": lambda: hills(n=14, seed=5, holes=6),
    "monkey": monkey,
    "star": star,
}
