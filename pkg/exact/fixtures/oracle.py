# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs mesh booleans in the real Blender and writes inputs and results to a file.

Used by make_fixtures.py, and by hand for larger runs:

    ~/blender/blender --background --factory-startup --python make_fixtures.py -- SET COUNT SEED OUT

The file, little-endian:

    "BXC1"  u32 cases
    case:   u32 bytes that follow in this case
            u8 op (0 intersect, 1 union, 2 difference)  u8 solver (0 exact, 1 float, 2 manifold)
            u8 flags (1 self intersection, 2 hole tolerant, 4 has "isect" on result edges)  u8 operands
            f64 seconds Blender took
            operand: f32[16] transform, row major
                     u32 count, i16[count] material remap
                     mesh
            result:  u8 1 if there is a mesh, then the mesh
    mesh:   u32 verts edges faces corners
            f32[3] positions, u32[2] edges, u32 face_offsets[faces + 1], u32 corner_verts, u32 corner_edges
            u32 attributes, each: u8 len, name, u8 domain, u8 type, values
    domain: 0 point, 1 edge, 2 face, 3 corner
    type:   0 f32, 1 f32[2], 2 f32[3], 3 f32[4] colour, 4 i32, 5 i8, 6 bool, 7 i32[2], 8 u8[4] colour, 9 quaternion, 10 i16[2], 11 f32[4]
"""
import gzip
import struct

import bpy
import numpy as np
from mathutils import Matrix

OPS = ["INTERSECT", "UNION", "DIFFERENCE"]
SOLVERS = ["EXACT", "FLOAT", "MANIFOLD"]
DOMAINS = ["POINT", "EDGE", "FACE", "CORNER"]
TYPES = {
    "FLOAT": (0, "value", 1, np.float32),
    "FLOAT2": (1, "vector", 2, np.float32),
    "FLOAT_VECTOR": (2, "vector", 3, np.float32),
    "FLOAT_COLOR": (3, "color", 4, np.float32),
    "INT": (4, "value", 1, np.int32),
    "INT8": (5, "value", 1, np.int8),
    "BOOLEAN": (6, "value", 1, np.uint8),
    "INT32_2D": (7, "value", 2, np.int32),
    "BYTE_COLOR": (8, "color", 4, np.uint8),
    "QUATERNION": (9, "value", 4, np.float32),
    "INT16_2D": (10, "value", 2, np.int16),
    "FLOAT4": (11, "vector", 4, np.float32),
}


def material_remap(dest, src, mode, slots):
    """What `MOD_boolean.cc` hands to the solver. `slots` are the result's materials so far ("TRANSFER")."""
    if mode == "INDEX":
        d, s = list(dest), list(src)
        if not s:
            return [0]
        out = [i if len(d) >= len(s) or i < len(d) else 0 for i in range(len(s))]
        for i, m in enumerate(s):
            if not (i < len(d) and d[i] == m) and m in d:
                out[i] = d.index(m)
        return out
    out = []
    for m in src:
        if m is None:
            out.append(-1)
            continue
        if m not in slots:
            slots.append(m)
        out.append(slots.index(m))
    return out


def get(coll, prop, n, dtype):
    a = np.empty(n, dtype=dtype)
    if n:
        coll.foreach_get(prop, a)
    return a


def pack_mesh(me):
    nv, ne, nf, nc = len(me.vertices), len(me.edges), len(me.polygons), len(me.loops)
    out = [struct.pack("<4I", nv, ne, nf, nc)]
    out.append(get(me.vertices, "co", nv * 3, np.float32).tobytes())
    out.append(get(me.edges, "vertices", ne * 2, np.int32).tobytes())
    starts = get(me.polygons, "loop_start", nf, np.int32)
    out.append(np.append(starts, np.int32(nc)).astype(np.int32).tobytes())
    out.append(get(me.loops, "vertex_index", nc, np.int32).tobytes())
    out.append(get(me.loops, "edge_index", nc, np.int32).tobytes())
    attrs = [a for a in me.attributes if not a.is_internal and a.name != "position" and a.data_type in TYPES]
    out.append(struct.pack("<I", len(attrs)))
    for a in attrs:
        code, prop, width, dtype = TYPES[a.data_type]
        name = a.name.encode()
        out.append(struct.pack("<B", len(name)) + name + struct.pack("<BB", DOMAINS.index(a.domain), code))
        n = len(a.data) * width
        if a.data_type == "BYTE_COLOR":
            v = np.empty(n, np.float32)
            a.data.foreach_get("color_srgb", v)
            v = np.rint(v * 255).astype(np.uint8)
        elif a.data_type == "BOOLEAN":
            v = np.empty(n, bool)
            a.data.foreach_get(prop, v)
            v = v.astype(np.uint8)
        else:
            v = np.empty(n, dtype)
            a.data.foreach_get(prop, v)
        out.append(v.tobytes())
    return b"".join(out)


def make_mesh(name, verts, faces, attrs=(), edges=()):
    """attrs: (name, domain, type, flat values)"""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], list(edges), [tuple(map(int, f)) for f in faces])
    me.update(calc_edges=True)
    for aname, domain, kind, values in attrs:
        if aname == "material_index":
            me.polygons.foreach_set("material_index", np.asarray(values, np.int32))
            continue
        a = me.attributes.new(aname, kind, domain)
        a.data.foreach_set(TYPES[kind][1], np.asarray(values).ravel())
    return me


def tag_attrs(me, rng, base=0):
    """Attributes on every domain, so that a result says where each element came from."""
    nv, ne, nf, nc = len(me.vertices), len(me.edges), len(me.polygons), len(me.loops)
    def add(name, kind, domain, values):
        a = me.attributes.new(name, kind, domain)
        a.data.foreach_set(TYPES[kind][1], np.asarray(values).ravel())
    add("p_id", "INT", "POINT", np.arange(nv, dtype=np.int32) + 1000 * base)
    add("p_f", "FLOAT", "POINT", rng.random(nv, dtype=np.float32))
    add("e_id", "INT", "EDGE", np.arange(ne, dtype=np.int32) + 1000 * base)
    add("f_id", "INT", "FACE", np.arange(nf, dtype=np.int32) + 1000 * base)
    add("c_uv", "FLOAT2", "CORNER", rng.random(nc * 2, dtype=np.float32))
    add("c_v", "FLOAT_VECTOR", "CORNER", rng.random(nc * 3, dtype=np.float32))
    add("p_b", "BOOLEAN", "POINT", rng.random(nv) < 0.4)
    add("c_i", "INT", "CORNER", rng.integers(-1000, 1000, nc).astype(np.int32))
    add("c_b", "BOOLEAN", "CORNER", rng.random(nc) < 0.4)
    add("c_i8", "INT8", "CORNER", rng.integers(-100, 100, nc).astype(np.int32))
    add("c_i2", "INT32_2D", "CORNER", rng.integers(-1000, 1000, nc * 2).astype(np.int32))
    add("c_col", "BYTE_COLOR", "CORNER", rng.random(nc * 4, dtype=np.float32))
    add("c_fcol", "FLOAT_COLOR", "CORNER", rng.random(nc * 4, dtype=np.float32))
    q = rng.normal(size=(nc, 4))
    add("c_q", "QUATERNION", "CORNER", (q / np.linalg.norm(q, axis=1, keepdims=True)).astype(np.float32) if nc else [])
    add("c_f4", "FLOAT4", "CORNER", rng.random(nc * 4, dtype=np.float32))
    add("c_s2", "INT16_2D", "CORNER", rng.integers(-1000, 1000, nc * 2).astype(np.int16))
    if base != 2:
        add("one_only", "FLOAT", "POINT", rng.random(nv, dtype=np.float32))
    # One name, another domain and type in every operand.
    kinds = [("BOOLEAN", "FACE", nf, 1), ("INT", "EDGE", ne, 1), ("FLOAT", "POINT", nv, 1), ("FLOAT_VECTOR", "CORNER", nc, 3), ("BOOLEAN", "EDGE", ne, 1), ("INT8", "FACE", nf, 1)]
    kind, domain, n, w = kinds[int(rng.integers(len(kinds)))]
    add("odd", kind, domain, rng.random(n) < 0.5 if kind == "BOOLEAN" else rng.integers(-9, 9, n * w).astype(np.float32 if "FLOAT" in kind else np.int32))
    if nf:
        me.polygons.foreach_set("material_index", rng.integers(0, 3, nf).astype(np.int32))


class Runner:
    """One scene that is reused; nothing is left behind between cases."""

    def __init__(self):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        self.scene = bpy.context.scene
        self.coll = self.scene.collection
        self.extra = bpy.data.collections.new("operands")

    def run(self, meshes, op, solver="EXACT", use_self=False, hole=False, transforms=None, threshold=1e-6, keep=False, material_mode=None):
        transforms = transforms or [Matrix.Identity(4) for _ in meshes]
        obs = []
        for i, me in enumerate(meshes):
            ob = bpy.data.objects.new("o%03d" % i, me)
            ob.matrix_world = transforms[i]
            self.coll.objects.link(ob)
            obs.append(ob)
        md = obs[0].modifiers.new("b", "BOOLEAN")
        md.operation = op
        md.solver = solver
        md.use_self = use_self
        md.use_hole_tolerant = hole
        md.double_threshold = threshold
        if material_mode:
            md.material_mode = material_mode
        if len(meshes) == 2:
            md.object = obs[1]
        else:
            for ob in obs[1:]:
                self.extra.objects.link(ob)
            md.operand_type = "COLLECTION"
            md.collection = self.extra
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        ev = obs[0].evaluated_get(dg)
        me = ev.data
        seconds = ev.modifiers[0].execution_time
        flags = (1 if use_self else 0) | (2 if hole else 0)
        body = [struct.pack("<4Bd", OPS.index(op), SOLVERS.index(solver), flags, len(meshes), seconds)]
        slots = []
        for m in list(meshes[0].materials) or [None]:
            if m not in slots:
                slots.append(m)
        for i, m in enumerate(meshes):
            t = Matrix.Identity(4) if i == 0 else ev.matrix_world.inverted() @ obs[i].evaluated_get(dg).matrix_world
            body.append(np.array(t, np.float32).tobytes())
            remap = material_remap(meshes[0].materials, m.materials, material_mode, slots) if material_mode and i else []
            body.append(struct.pack("<I%dh" % len(remap), len(remap), *remap))
            body.append(pack_mesh(m))
        body.append(struct.pack("<B", 1))
        body.append(pack_mesh(me))
        blob = b"".join(body)
        stats = (len(me.vertices), len(me.edges), len(me.polygons), seconds)
        for ob in obs:
            bpy.data.objects.remove(ob)
        if not keep:
            for m in meshes:
                bpy.data.meshes.remove(m)
        return struct.pack("<I", len(blob)) + blob, stats


def write(path, cases):
    with (gzip.GzipFile(path, "wb", 9, mtime=0) if path.endswith(".gz") else open(path, "wb")) as f:
        f.write(b"BXC1" + struct.pack("<I", len(cases)))
        for c in cases:
            f.write(c)
