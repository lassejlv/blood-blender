# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the PLY fixtures with the real Blender:

    ~/blender/blender --background --factory-startup --python pkg/formats/testdata/ply/make.py
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bpy

import dump
import scenes


def out(name):
    return os.path.join(HERE, name)


# Blender writes loose edges without the offset of their object, and reads past its UVs when some
# objects have none, so each export takes objects where neither shows.
EXPORTS = {
    "uvs": (["Box", "Smooth ball"], dict(export_normals=True)),
    "plate": (["Plate"], dict(export_colors="SRGB")),
    "text": (["Plate"], dict(ascii_format=True, export_colors="LINEAR", export_normals=True, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=0.3)),
    "bent": (["Bent"], dict(ascii_format=True, export_normals=True)),
    "cut": (["Box", "Smooth ball"], dict(ascii_format=True, export_normals=True, export_uv=False, export_triangulated_mesh=True)),
    "both": (["Plate", "Bent"], dict(export_uv=False, export_colors="NONE", export_attributes=False)),
}


def build():
    dump.clear()
    objects = scenes.static()
    m = objects[2].data
    n = len(m.vertices)
    for name, kind, make in (
        ("whole", "INT", lambda i: i * 7 - 3), ("flag", "BOOLEAN", lambda i: i % 3 == 0), ("small", "INT8", lambda i: i - 5),
        ("flow", "FLOAT_VECTOR", lambda i: (i, i * 0.5, -i)), ("place", "FLOAT2", lambda i: (i * 0.1, 1 - i * 0.1)),
        ("turn", "QUATERNION", lambda i: (1, i * 0.1, 0, 0)), ("pair", "INT32_2D", lambda i: (i, -i)),
    ):
        a = m.attributes.new(name, kind, "POINT")
        for i in range(n):
            setattr(a.data[i], "vector" if kind in ("FLOAT_VECTOR", "FLOAT2") else "value", make(i))
    b = m.attributes.new("bytes", "BYTE_COLOR", "POINT")
    for i in range(n):
        b.data[i].color = (i / n, 0.5, 1 - i / n, 1)
    return objects


objects = build()
scene = dump.dump()
for m in scene["meshes"]:
    if m["name"] == "Plate":
        # The first FLOAT2 attribute becomes the active UV map whatever its domain, but uv_layers hides it.
        m["active_uv"] = "place"
with open(out("static.json"), "w") as f:
    f.write(dump.text(scene))
for name, (chosen, options) in EXPORTS.items():
    for o in objects:
        o.select_set(o.name in chosen)
    bpy.ops.wm.ply_export(filepath=out(name + ".ply"), check_existing=False, export_selected_objects=True, **options)

os.makedirs(out("in"), exist_ok=True)


def write(name, data):
    with open(out("in/" + name + ".ply"), "wb") as f:
        f.write(data)


HEAD = "ply\nformat %s 1.0\ncomment made by make.py\nobj_info nothing\n"
VERTS = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0.5, 0.5, 1), (0.50001, 0.5, 1)]
big = (HEAD % "binary_big_endian" + "element vertex 6\nproperty double x\nproperty double y\nproperty double z\n"
       "property ushort red\nproperty ushort green\nproperty ushort blue\nproperty short level\nproperty char tiny\n"
       "element material 2\nproperty list uchar float values\nproperty int id\n"
       "element face 4\nproperty uchar kind\nproperty list int short vertex_index\nproperty list uchar float uv\n"
       "element edge 2\nproperty float vertex1\nproperty uint vertex2\nend_header\n").encode()
for i, v in enumerate(VERTS):
    big += struct.pack(">ddd HHH hb", *v, i * 10000, 65535 - i * 10000, 32768, i * 100 - 250, i - 3)
for i in range(2):
    big += struct.pack(">B %df i" % (i + 1), i + 1, *([1.5] * (i + 1)), i)
for f in ((0, 1, 2, 3), (0, 1, 4), (1, 2), (2, 3, 5)):
    big += struct.pack(">B i %dh B 2f" % len(f), 9, len(f), *f, 2, 0.5, 0.25)
big += struct.pack(">fI fI", 0, 5, 4, 1)
write("big", big)
write("words", (HEAD % "ascii" + "element vertex 6\nproperty float x\nproperty float y\nproperty float z\n"
                "property float nx\nproperty float ny\nproperty float nz\nproperty float s\nproperty float t\n"
                "property list uchar int skipped\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\n"
                "property float .hide_vert\nproperty float mass\n"
                "element face 6\nproperty list uchar uint vertex_indices\nend_header\n"
                + "".join("%g %g %g 0 0 %d %g %g 2 7 8 %d 128 255 %d 1 %g\n" % (*v, 1 if i else 0, v[0], v[1], i * 50, 255 - i, i * 1.25)
                          for i, v in enumerate(VERTS))
                + "4 0 1 2 3\r\n3 0 1 4\n2 0 1\n3 0 1 99\n3 1 2\n3 4 1 0\n").encode())
write("strips", (HEAD % "ascii" + "element vertex 6\nproperty float x\nproperty float y\nproperty float z\n"
                 "element tristrips 1\nproperty list int int vertex_indices\nend_header\n"
                 + "".join("%g %g %g\n" % v for v in VERTS) + "9 0 1 2 3 -1 1 2 4 4\n").encode())
write("points", (HEAD % "ascii" + "element vertex 3\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\n"
                 "property float ny\nproperty float nz\nproperty int count\nend_header\n0 0 0 0 0 1 5\n1 0 0 0 1 0 6\n0 1 0 1 0 0 7\n").encode())
names = ["x", "y", "z", "nx", "ny", "nz", "f_dc_0", "f_dc_1", "f_dc_2"] + ["f_rest_%d" % i for i in range(27)] + [
    "opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3", "extra"]
splat = (HEAD % "binary_little_endian" + "element vertex 5\n" + "".join("property float %s\n" % n for n in names) + "end_header\n").encode()
for i in range(5):
    splat += struct.pack("<%df" % len(names), *[((i * 31 + k * 17) % 23) / 7 - 1.5 for k in range(len(names))])
write("splat", splat)

IMPORTS = {
    "uvs": {}, "plate": {}, "text": dict(forward_axis="NEGATIVE_Z", up_axis="Y", import_colors="LINEAR"), "bent": dict(global_scale=3.0),
    "both": dict(merge_verts=True), "big": {}, "words": {}, "words_plain": dict(import_attributes=False, import_colors="NONE"),
    "words_merged": dict(merge_verts=True), "strips": {}, "points": {}, "splat": {},
}
for name, options in IMPORTS.items():
    dump.clear()
    source = name.split("_")[0]
    bpy.ops.wm.ply_import(filepath=out(source + ".ply" if source in EXPORTS else "in/" + source + ".ply"), **options)
    dump.save(out(os.path.join("want", name + ".json")))
