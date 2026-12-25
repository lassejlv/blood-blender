# SPDX-License-Identifier: GPL-3.0-or-later
"""Turns Blender data into the results that checks compare, and check inputs into Blender data.

A result is {"name": item}. An item has a "kind" and arrays; an array is a JSON list, or a file of
raw little-endian numbers when it is long: {"file": "3.positions.f32", "type": "f32"}.
See ../README.md for the kinds.
"""
import json
import math
import os

import bpy
import numpy

LONG = 256  # An array longer than this goes into a file.
TYPES = {"f32": numpy.float32, "f64": numpy.float64, "i32": numpy.int32, "u8": numpy.uint8}


class Writer:
    """Where the arrays of one case go."""

    def __init__(self, folder, case):
        self.folder, self.case, self.n = folder, case, 0

    def array(self, values, kind="f32"):
        a = numpy.asarray(values, dtype=TYPES[kind]).ravel()
        if len(a) <= LONG:
            if kind[0] != "f":
                return a.tolist()
            return [x if math.isfinite(x) else str(x) for x in a.tolist()]
        name = "%s.%d.%s" % (self.case, self.n, kind)
        self.n += 1
        a.astype(a.dtype.newbyteorder("<")).tofile(os.path.join(self.folder, name))
        return {"file": name, "type": kind}


def load_array(a, folder):
    if isinstance(a, dict):
        return numpy.fromfile(os.path.join(folder, a["file"]), dtype=numpy.dtype(TYPES[a["type"]]).newbyteorder("<"))
    return numpy.asarray([float(x) if isinstance(x, str) else x for x in a])


ATTRIBUTE = {  # Blender's type: field to read, numbers per element, type of the array
    "FLOAT": ("value", 1, "f32"), "INT": ("value", 1, "i32"), "BOOLEAN": ("value", 1, "u8"),
    "INT8": ("value", 1, "i32"), "FLOAT_VECTOR": ("vector", 3, "f32"), "FLOAT2": ("vector", 2, "f32"),
    "FLOAT_COLOR": ("color", 4, "f32"), "BYTE_COLOR": ("color", 4, "f32"), "QUATERNION": ("value", 4, "f32"),
    "FLOAT4X4": ("value", 16, "f32"), "INT32_2D": ("value", 2, "i32"), "INT16_2D": ("value", 2, "i32"),
    "INT32_3D": ("value", 3, "i32"),
}
BUILT_IN = {"position", ".edge_verts", ".corner_vert", ".corner_edge"}


def attribute_array(attribute, count):
    field, size, kind = ATTRIBUTE[attribute.data_type]
    a = numpy.empty(count * size, dtype={"u8": bool}.get(kind, TYPES[kind]))
    attribute.data.foreach_get(field, a)
    if size == 16:  # Blender stores matrices column by column; results are row by row.
        a = a.reshape(-1, 4, 4).transpose(0, 2, 1).ravel()
    return a, size, kind


def attributes(owner, w, only=None, skip=BUILT_IN):
    out = {}
    for a in sorted(owner.attributes, key=lambda a: a.name):
        if a.name in skip or a.data_type not in ATTRIBUTE or (only is not None and a.name not in only):
            continue
        if only is None and a.name.startswith("."):
            continue
        data, size, kind = attribute_array(a, len(a.data))
        out[a.name] = {"domain": a.domain.lower(), "size": size, "data": w.array(data, kind)}
    return out


def mesh(me, w, only=None):
    """only: the attributes to compare; all visible ones when it is left out."""
    v, e, f, c = len(me.vertices), len(me.edges), len(me.polygons), len(me.loops)
    positions = numpy.empty(v * 3, numpy.float32)
    me.vertices.foreach_get("co", positions)
    edges = numpy.empty(e * 2, numpy.int32)
    me.edges.foreach_get("vertices", edges)
    offsets = numpy.empty(f + 1, numpy.int32)
    if f:
        me.polygons.foreach_get("loop_start", offsets[:-1])
    offsets[-1] = c
    verts, corner_edges = numpy.empty(c, numpy.int32), numpy.empty(c, numpy.int32)
    me.loops.foreach_get("vertex_index", verts)
    me.loops.foreach_get("edge_index", corner_edges)
    return {"kind": "mesh", "positions": w.array(positions), "edges": w.array(edges, "i32"),
            "face_offsets": w.array(offsets, "i32"), "corner_verts": w.array(verts, "i32"),
            "corner_edges": w.array(corner_edges, "i32"), "attributes": attributes(me, w, only)}


def curves(cu, w, only=None):
    """bpy.types.Curves: many curves in flat arrays."""
    offsets = numpy.empty(len(cu.curves) + 1, numpy.int32)
    cu.curve_offset_data.foreach_get("value", offsets)
    positions = numpy.empty(len(cu.points) * 3, numpy.float32)
    cu.points.foreach_get("position", positions)
    return {"kind": "curves", "offsets": w.array(offsets, "i32"), "positions": w.array(positions),
            "attributes": attributes(cu, w, only)}


def points(pc, w, only=None):
    return {"kind": "points", "positions": w.array([x for p in pc.points for x in p.co]),
            "attributes": attributes(pc, w, only)}


def volume(vol, w):
    """Every grid of a volume: its active voxels and tiles in the order of the tree, as x, y, z and the length of the
    side, with their values; every value in the box around them, unless that is very large; and the rest that a grid
    has: background, class, transform and how many leaves there are."""
    import openvdb
    path = os.path.join(w.folder, "%s.vdb" % w.case)
    vol.grids.save(filepath=path)
    out = {}
    for grid in sorted(openvdb.readAll(path)[0], key=lambda g: g.name):
        name = "grid %s" % grid.name
        wide = 3 if isinstance(grid.background, tuple) else 1
        places, found = [], []
        for v in grid.citerOnValues():
            low = v.min
            places += (*low, v.max[0] - low[0] + 1)
            found.append(v.value)
        out[name + " voxels"] = values(places, w, 4, "i32")
        out[name] = values(numpy.asarray(found, numpy.float32).ravel(), w, wide)
        out[name + " background"] = values(numpy.asarray(grid.background, numpy.float32).ravel(), w, wide)
        out[name + " leaves"] = values([grid.leafCount()], w, 1, "i32")
        out[name + " class"] = text([grid.gridClass])
        low, high = grid.evalActiveVoxelBoundingBox()
        size = [b - a + 1 for a, b in zip(low, high)] if found else [0, 0, 0]
        if 0 < size[0] * size[1] * size[2] <= 2000000:
            a = numpy.zeros(size + ([3] if wide == 3 else []), numpy.float32)
            grid.copyToArray(a, ijk=low)
            out[name + " box"] = values(a, w, wide)
        out[name + " transform"] = values([x for i in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))
                                           for x in grid.transform.indexToWorld(i)], w, 3)
    os.remove(path)
    return out


def grease_pencil(gp, w, only=None):
    """The strokes each layer shows, as curves."""
    out = {}
    for layer in gp.layers:
        frame = layer.current_frame()
        if frame is None:
            continue
        d = frame.drawing
        offsets = numpy.empty(len(d.curve_offsets), numpy.int32)
        d.curve_offsets.foreach_get("value", offsets)
        at = d.attributes.get("position")
        positions = attribute_array(at, len(at.data))[0] if at else []
        out["layer " + layer.name] = {
            "kind": "curves", "offsets": w.array(offsets if len(offsets) else [0], "i32"),
            "positions": w.array(positions), "attributes": attributes(d, w, only)}
    return out


def geometry(ob, w, only=None):
    """Whatever an evaluated object holds, by component."""
    return geometry_set(ob.evaluated_geometry(), w, only)


def geometry_set(g, w, only=None):
    out = {}
    if g.mesh is not None:
        out["mesh"] = mesh(g.mesh, w, only)
    if g.curves is not None:
        out["curves"] = curves(g.curves, w, only)
    if g.pointcloud is not None:
        out["points"] = points(g.pointcloud, w, only)
        if g.pointcloud.type != "POINTS":
            out["points type"] = text([g.pointcloud.type])
    if g.volume is not None:
        out.update(volume(g.volume, w))
    if g.grease_pencil is not None:
        out.update(grease_pencil(g.grease_pencil, w, only))
        if g.grease_pencil.stroke_depth_order != "2D":
            out["layers depth"] = text([g.grease_pencil.stroke_depth_order])
    places = g.instances_pointcloud()
    if places is not None and len(places.points):
        at = places.attributes
        out["instances"] = {"kind": "transforms", "matrices": w.array(attribute_array(at["instance_transform"], len(places.points))[0])}
        refs = attribute_array(at[".reference_index"], len(places.points))[0]
        out["instances reference"] = values(refs, w, 1, "i32")
        for i, r in enumerate(g.instance_references()):
            if isinstance(r, bpy.types.GeometrySet):
                for name, item in geometry_set(r, w, only).items():
                    out["instance %d %s" % (i, name)] = item
            else:
                out["instance %d" % i] = text([getattr(r, "name", "")])
    # An object always has a mesh. Without a vertex, and with something beside it, it says nothing.
    if len(out) > 1 and "mesh" in out and not len(g.mesh.vertices):
        del out["mesh"]
    return out


def transforms(matrices, w):
    """4x4 matrices, row after row."""
    return {"kind": "transforms", "matrices": w.array([x for m in matrices for row in m for x in row])}


def values(numbers, w, size=1, kind="f32"):
    return {"kind": "values", "size": size, "values": w.array(numbers, kind)}


def text(lines):
    return {"kind": "text", "text": lines}


def image(pixels, width, height, channels, w):
    return {"kind": "image", "width": width, "height": height, "channels": channels, "pixels": w.array(pixels)}


def image_file(path, w, channels=None):
    """Reads an image without any colour conversion. The first row is the bottom one, as in Blender."""
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    n = im.channels
    a = numpy.empty(im.size[0] * im.size[1] * n, numpy.float32)
    im.pixels.foreach_get(a)
    if channels and channels != n:
        a, n = a.reshape(-1, n)[:, :channels], channels
    out = image(a, im.size[0], im.size[1], n, w)
    bpy.data.images.remove(im)
    return out


# --- inputs -----------------------------------------------------------------------------------


def read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def make_mesh(spec, name="mesh"):
    """A mesh from flat arrays: the same file the port reads."""
    folder = "."
    if isinstance(spec, str):
        folder = os.path.dirname(spec)
        spec = read(spec)
    me = bpy.data.meshes.new(name)
    positions = load_array(spec["positions"], folder).astype(numpy.float32)
    edges = load_array(spec.get("edges", []), folder).astype(numpy.int32)
    offsets = load_array(spec.get("face_offsets", [0]), folder).astype(numpy.int32)
    verts = load_array(spec.get("corner_verts", []), folder).astype(numpy.int32)
    me.vertices.add(len(positions) // 3)
    me.vertices.foreach_set("co", positions)
    if len(edges):
        me.edges.add(len(edges) // 2)
        me.edges.foreach_set("vertices", edges)
    if len(verts):
        me.loops.add(len(verts))
        me.loops.foreach_set("vertex_index", verts)
        me.polygons.add(len(offsets) - 1)
        me.polygons.foreach_set("loop_start", offsets[:-1])
    me.update(calc_edges=bool(len(verts)))
    for n, a in spec.get("attributes", {}).items():
        add_attribute(me, n, a, folder)
    return me


KIND_OF = {(1, "f"): "FLOAT", (1, "i"): "INT", (1, "b"): "BOOLEAN", (2, "f"): "FLOAT2", (3, "f"): "FLOAT_VECTOR",
           (4, "f"): "FLOAT_COLOR", (16, "f"): "FLOAT4X4"}


def add_attribute(owner, name, a, folder="."):
    kind = a.get("type") or KIND_OF[a.get("size", 1), "f"]
    at = owner.attributes.new(name, kind, a["domain"].upper())
    data = load_array(a["data"], folder)
    at.data.foreach_set(ATTRIBUTE[kind][0], data.astype(bool) if kind == "BOOLEAN" else data)


def set_props(owner, props, objects=None):
    """Sets RNA properties from JSON. A name starting with "@" is one of the case's objects."""
    for k, v in (props or {}).items():
        if isinstance(v, str) and v.startswith("@"):
            v = objects[v[1:]]
        p = owner.bl_rna.properties[k]
        if p.type == "ENUM" and p.is_enum_flag:
            v = set(v)
        setattr(owner, k, v)
