# SPDX-License-Identifier: GPL-3.0-or-later
"""Packs numbers with the meshoptimizer that Blender ships: python make.py path/to/libmeshoptimizer.so"""
import base64
import ctypes
import json
import os
import sys

import numpy

lib = ctypes.CDLL(sys.argv[1])
for name in ("meshopt_encodeVertexBuffer", "meshopt_encodeIndexBuffer", "meshopt_encodeIndexSequence"):
    getattr(lib, name).restype = ctypes.c_size_t
for name in ("Vertex", "Index"):
    getattr(lib, "meshopt_encode%sVersion" % name).argtypes = [ctypes.c_int]
S, P = ctypes.c_size_t, ctypes.c_void_p
cases = []


def text(x):
    return base64.b64encode(x).decode()


def elements(name, a, version, filter="", given=None):
    """`given` are the numbers before the filter, `a` what is packed."""
    a = numpy.ascontiguousarray(a)
    size = a.dtype.itemsize * a.shape[1]
    raw = a.tobytes()
    lib.meshopt_encodeVertexVersion(version)
    room = ctypes.create_string_buffer(len(raw) * 2 + 4096)
    n = lib.meshopt_encodeVertexBuffer(room, S(len(room)), raw, S(len(a)), S(size))
    plain = ctypes.create_string_buffer(raw, len(raw) + 64)
    if filter:
        getattr(lib, "meshopt_decodeFilter" + filter)(plain, S(len(a)), S(size))
    cases.append({"name": name, "mode": "ATTRIBUTES", "version": version, "size": size, "count": len(a), "filter": filter,
                  "given": text(given.tobytes()) if given is not None else "", "raw": text(raw),
                  "plain": text(plain.raw[:len(raw)]), "packed": text(room.raw[:n])})


def filtered(name, call, data, size, bits, *more):
    data = numpy.asarray(data, "f4")
    out = ctypes.create_string_buffer(len(data) * size)
    getattr(lib, "meshopt_encodeFilter" + call)(out, S(len(data)), S(size), ctypes.c_int(bits), data.tobytes(), *more)
    return numpy.frombuffer(out.raw, "u1").reshape(len(data), size), data


def indices(name, v, triangles):
    v = numpy.asarray(v, "u4")
    room = ctypes.create_string_buffer(len(v) * 8 + 4096)
    lib.meshopt_encodeIndexVersion(1)
    call = lib.meshopt_encodeIndexBuffer if triangles else lib.meshopt_encodeIndexSequence
    n = call(room, S(len(room)), v.tobytes(), S(len(v)))
    plain = ctypes.create_string_buffer(len(v) * 4)
    undo = lib.meshopt_decodeIndexBuffer if triangles else lib.meshopt_decodeIndexSequence
    assert undo(plain, S(len(v)), S(4), room.raw[:n], S(n)) == 0
    cases.append({"name": name, "mode": "TRIANGLES" if triangles else "INDICES", "version": 1, "size": 4, "count": len(v), "filter": "",
                  "given": "", "raw": text(v.tobytes()), "plain": text(plain.raw), "packed": text(room.raw[:n])})


r = numpy.random.default_rng(5)
wave = numpy.stack([numpy.sin(numpy.arange(300) * 0.05 * k) * 3 for k in (1, 2, 3)], 1).astype("f4")
turns = r.normal(size=(70, 4)).astype("f4")
turns /= numpy.linalg.norm(turns, axis=1, keepdims=True)
for version in (0, 1):
    elements("wave", wave, version)
    elements("noise", r.integers(0, 256, (33, 8), "u1"), version)
    elements("steps", (numpy.arange(520) // 7).astype("u2").reshape(-1, 2), version)
    elements("still", numpy.full((40, 4), 7, "u1"), version)
    elements("one", numpy.array([[1.5, -2.0]], "f4"), version)
    elements("wide", r.integers(0, 3, (90, 64), "u1"), version)
    for name, call, data, size, bits, more in (("exponential", "Exp", wave, 12, 12, (1,)), ("quaternion", "Quat", turns, 8, 8, ()),
                                               ("octahedral", "Oct", turns, 4, 8, ()), ("octahedral wide", "Oct", turns, 8, 12, ()),
                                               ("color", "Color", abs(turns), 4, 8, ()), ("color wide", "Color", abs(turns), 8, 12, ())):
        packed, given = filtered(name, call, data, size, bits, *more)
        if size == 8 or call == "Oct" and size == 8:
            packed = numpy.frombuffer(packed.tobytes(), "i2").reshape(-1, 4)
        elements(name, packed, version, call, given)
grid = [x for j in range(11) for i in range(11) for a in [j * 12 + i] for x in (a, a + 1, a + 12, a + 1, a + 13, a + 12)]
indices("grid", grid, True)
indices("scattered", r.integers(0, 70000, 300), True)
indices("again", grid[:90] + grid[:90] + [2 ** 32 - 2, 5, 0], True)
indices("fan", [x for i in range(60) for x in (0, i + 1, i + 2)], True)
indices("line", [x for i in range(80) for x in (i, i + 1)], False)
indices("far", r.integers(0, 2 ** 32, 60, "u8"), False)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cases.json"), "w") as f:
    f.write("[" + ",\n".join(json.dumps(c) for c in cases) + "]\n")
print(len(cases), "cases")
