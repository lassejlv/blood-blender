# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes `.fix` files: named arrays that base/fixture_tests.blood reads.

Run the oracle scripts with the real Blender 5.3.1, from any folder:
    ~/blender/blender --background --factory-startup --python pkg/sim/tests/oracle/NAME.py
"""
import os
import struct

import numpy as np

KINDS = {"f": (0, "<f4"), "i": (1, "<i4"), "d": (2, "<f8"), "b": (3, "u1")}
SIM = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Fix:
    def __init__(self):
        self.parts = [b"SIMFIX1\n"]

    def add(self, name, kind, values):
        code, dtype = KINDS[kind]
        a = np.asarray(values, dtype=dtype).ravel()
        n = name.encode()
        self.parts.append(struct.pack("<I", len(n)) + n + struct.pack("<BQ", code, a.size) + a.tobytes())

    def save(self, path):
        """`path` is relative to pkg/sim."""
        full = os.path.join(SIM, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(b"".join(self.parts))
        print("wrote", path, sum(map(len, self.parts)), "bytes")


def positions(obj, depsgraph, world=False):
    """The evaluated mesh of `obj`, N by 3."""
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    a = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", a)
    ev.to_mesh_clear()
    a = a.reshape(-1, 3)
    if world:
        m = np.array(ev.matrix_world, np.float32)
        a = a @ m[:3, :3].T + m[:3, 3]
    return a
