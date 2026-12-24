# SPDX-License-Identifier: GPL-3.0-or-later
"""Records matrix and rotation conversions from `mathutils`, which calls blenlib."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from mathutils import Euler, Matrix, Quaternion, Vector

random.seed(1)
u = random.uniform
ORDERS = ["XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"]

cases = []
for n in range(60):
    order = n % 6
    e = Euler([u(-7, 7) for _ in range(3)], ORDERS[order])
    if n % 10 == 9:
        e[ORDERS[order].index("Y") if order != 0 else 1] = 1.5707964
    old = Euler([u(-9, 9) for _ in range(3)], ORDERS[order])
    q = Quaternion([u(-1, 1) for _ in range(4)]).normalized()
    p = Quaternion([u(-1, 1) for _ in range(4)]).normalized()
    m = Matrix([[u(-3, 3) for _ in range(4)] for _ in range(4)])
    m[3][:] = (0, 0, 0, 1)
    if n % 7 == 6:
        for r in range(3):
            m[r][n % 3] = 0
    b = Matrix([[u(-3, 3) for _ in range(4)] for _ in range(4)])
    t = u(0, 1)
    axis = Vector([u(-1, 1) for _ in range(3)])
    angle = u(-4, 4)
    v = Vector([u(-5, 5) for _ in range(3)])
    loc, rot, size = m.decompose()
    ax, an = q.to_axis_angle()
    d = m.determinant()
    cases.append({
        "order": order + 1, "e": list(e), "old": list(old), "q": list(q), "p": list(p), "m": flat(m), "b": flat(b),
        "t": t, "axis": list(axis), "angle": angle, "v": list(v),
        "e_m3": flat(e.to_matrix()), "e_q": list(e.to_quaternion()),
        "q_m3": flat(q.to_matrix()), "q_e": list(q.to_euler(ORDERS[order])),
        "q_e_old": list(q.to_euler(ORDERS[order], old)),
        "m_e": list(m.to_3x3().to_euler(ORDERS[order])), "m_q": list(m.to_quaternion()),
        "slerp": list(q.slerp(p, t)), "qp": list(q @ p), "qv": list(q @ v),
        "q_axis": list(ax), "q_angle": an, "axis_m3": flat(Matrix.Rotation(angle, 3, axis)),
        "loc": list(loc), "rot": list(rot), "size": list(size),
        "inv": flat(m.inverted()) if d else [0.0] * 16, "has_inv": bool(d),
        "b_inv": flat(b.inverted()), "mb": flat(m @ b), "mv": list(m @ v),
        "lerp": flat(b.to_3x3().to_4x4().lerp(m, t)),
        "track": list(v.to_track_quat(["X", "Y", "Z", "-X", "-Y", "-Z"][n % 6], "XYZ"[(n % 3 + 1 + n // 6 % 2) % 3])),
        "track_axis": n % 6, "track_up": (n % 3 + 1 + n // 6 % 2) % 3,
        "swing": list(q.to_swing_twist("XYZ"[n % 3])[0]), "twist": q.to_swing_twist("XYZ"[n % 3])[1], "swing_axis": n % 3,
        "expmap": list(q.to_exponential_map()), "diff": list(axis.rotation_difference(v)),
    })
dump("math.json", cases)
