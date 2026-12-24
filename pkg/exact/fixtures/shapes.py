# SPDX-License-Identifier: GPL-3.0-or-later
"""Random inputs for the boolean solvers. Every shape is (verts, faces) with plain Python numbers."""
import math

import numpy as np


def cube(s=1.0):
    v = [(x * s, y * s, z * s) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    f = [(0, 1, 3, 2), (2, 3, 7, 6), (6, 7, 5, 4), (4, 5, 1, 0), (2, 6, 4, 0), (7, 3, 1, 5)]
    return v, f


def tetra():
    v = [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]
    return v, [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)]


def octa():
    v = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    f = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    return v, f


def uv_sphere(seg, rings):
    v = [(0.0, 0.0, 1.0)]
    for r in range(1, rings):
        p = math.pi * r / rings
        for s in range(seg):
            t = 2 * math.pi * s / seg
            v.append((math.sin(p) * math.cos(t), math.sin(p) * math.sin(t), math.cos(p)))
    v.append((0.0, 0.0, -1.0))
    f = []
    at = lambda r, s: 1 + (r - 1) * seg + s % seg
    for s in range(seg):
        f.append((0, at(1, s), at(1, s + 1)))
        for r in range(1, rings - 1):
            f.append((at(r, s), at(r + 1, s), at(r + 1, s + 1), at(r, s + 1)))
        f.append((at(rings - 1, s), len(v) - 1, at(rings - 1, s + 1)))
    return v, f


def cylinder(n, star=1.0):
    """n-gon caps; with star != 1 they are concave."""
    v, f = [], []
    for z in (-1.0, 1.0):
        for i in range(n):
            t = 2 * math.pi * i / n
            r = star if i % 2 else 1.0
            v.append((r * math.cos(t), r * math.sin(t), z))
    f.append(tuple(range(n - 1, -1, -1)))
    f.append(tuple(range(n, 2 * n)))
    for i in range(n):
        j = (i + 1) % n
        f.append((i, j, n + j, n + i))
    return v, f


def torus(a, b, r=0.4):
    v, f = [], []
    for i in range(a):
        t = 2 * math.pi * i / a
        for j in range(b):
            p = 2 * math.pi * j / b
            q = 1 + r * math.cos(p)
            v.append((q * math.cos(t), q * math.sin(t), r * math.sin(p)))
    for i in range(a):
        for j in range(b):
            f.append((i * b + j, (i + 1) % a * b + j, (i + 1) % a * b + (j + 1) % b, i * b + (j + 1) % b))
    return v, f


def grid(n, m, bump=0.0, rng=None):
    v, f = [], []
    for i in range(n + 1):
        for j in range(m + 1):
            v.append((2 * i / n - 1, 2 * j / m - 1, 0.0 if rng is None else bump * float(rng.random())))
    for i in range(n):
        for j in range(m):
            a = i * (m + 1) + j
            f.append((a, a + m + 1, a + m + 2, a + 1))
    return v, f


def l_shape():
    p = [(-1, -1), (1, -1), (1, 0), (0, 0), (0, 1), (-1, 1)]
    n = len(p)
    v = [(x, y, z) for z in (-1, 1) for x, y in p]
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return v, f


def join(*shapes):
    v, f = [], []
    for sv, sf in shapes:
        o = len(v)
        v += list(sv)
        f += [tuple(i + o for i in face) for face in sf]
    return v, f


def flip(s):
    return s[0], [tuple(reversed(f)) for f in s[1]]


def scale(s, k):
    k = (k, k, k) if np.isscalar(k) else k
    return [(x * k[0], y * k[1], z * k[2]) for x, y, z in s[0]], s[1]


def move(s, d):
    return [(x + d[0], y + d[1], z + d[2]) for x, y, z in s[0]], s[1]


def rotate(s, m):
    return [tuple(float(c) for c in m @ np.array(p)) for p in s[0]], s[1]


def random_rotation(rng):
    q = rng.normal(size=4)
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def shell(k=0.5, inner=None):
    """A closed surface with a cavity."""
    return join(cube(), flip(scale(inner or cube(), k)))


def drop_faces(s, rng, count):
    keep = list(s[1])
    for _ in range(min(count, len(keep) - 1)):
        keep.pop(int(rng.integers(len(keep))))
    return s[0], keep


def soup(rng, n, snap):
    v, f = [], []
    pts = rng.uniform(-1, 1, (max(4, n), 3))
    if snap:
        pts = np.round(pts * snap) / snap
    v = [tuple(map(float, p)) for p in pts]
    for _ in range(n):
        k = 3 if rng.random() < 0.7 else 4
        f.append(tuple(int(i) for i in rng.choice(len(v), k, replace=False)))
    return v, f


def closed(rng, size=1):
    """A closed shape with outward normals."""
    k = int(rng.integers(0, 10))
    if k <= 2:
        return cube()
    if k == 3:
        return tetra()
    if k == 4:
        return octa()
    if k == 5:
        return uv_sphere(int(rng.integers(3, 7 + 6 * size)), int(rng.integers(3, 5 + 4 * size)))
    if k == 6:
        return cylinder(int(rng.integers(3, 10 + 8 * size)))
    if k == 7:
        return cylinder(2 * int(rng.integers(3, 7 + 2 * size)), 0.5)
    if k == 8:
        return torus(int(rng.integers(3, 8 + 4 * size)), int(rng.integers(3, 6 + 3 * size)))
    return l_shape()


def place(s, rng, mode):
    if mode == "free":
        s = scale(rotate(s, random_rotation(rng)), float(rng.uniform(0.4, 1.4)))
        return move(s, rng.uniform(-0.9, 0.9, 3))
    if mode == "grid":
        k = [float(rng.choice([0.5, 1.0, 1.0, 1.5, 2.0])) for _ in range(3)]
        s = scale(s, k)
        return move(s, [float(d) / 2 for d in rng.integers(-4, 5, 3)])
    if mode == "turn":
        t = float(rng.choice([0.25, 0.5, 1.0])) * math.pi / 2
        m = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
        return move(rotate(s, m), [0, 0, float(rng.integers(-2, 3)) / 2])
    return s


def rounded(s):
    a = np.asarray(s[0], np.float32).reshape(-1, 3)
    return [tuple(float(c) for c in p) for p in a], s[1]


def operands(rng, kind, count=2):
    out = []
    if kind == "free":
        out = [place(closed(rng), rng, "free") for _ in range(count)]
    elif kind == "coplanar":
        out = [place(closed(rng), rng, "grid") for _ in range(count)]
    elif kind == "turn":
        out = [place(closed(rng), rng, "turn" if i else "same") for i in range(count)]
    elif kind == "same":
        s = place(closed(rng), rng, "free")
        out = [s for _ in range(count)]
    elif kind == "nested":
        for i in range(count):
            s = shell(float(rng.choice([0.25, 0.5, 0.75])), closed(rng) if rng.random() < 0.5 else None)
            out.append(place(s, rng, rng.choice(["grid", "free", "same"])))
    elif kind == "touch":
        a = cube()
        d = [0.0, 0.0, 0.0]
        for ax in rng.choice(3, int(rng.integers(1, 4)), replace=False):
            d[int(ax)] = float(rng.choice([-2.0, 2.0]))
        out = [a] + [move(closed(rng), [d[0], d[1], d[2] * (i + 1)]) for i in range(count - 1)]
    elif kind == "open":
        for i in range(count):
            r = rng.random()
            if r < 0.4:
                s = grid(int(rng.integers(1, 7)), int(rng.integers(1, 7)), 0.3, rng if rng.random() < 0.5 else None)
            else:
                s = drop_faces(closed(rng), rng, int(rng.integers(1, 4))) if i or r < 0.7 else closed(rng)
            out.append(place(s, rng, rng.choice(["free", "grid"])))
    elif kind == "self":
        for i in range(count):
            out.append(join(*[place(closed(rng, 0), rng, rng.choice(["free", "grid"])) for _ in range(int(rng.integers(1, 4)))]))
    elif kind == "soup":
        snap = int(rng.choice([0, 1, 2, 4]))
        out = [soup(rng, int(rng.integers(1, 14)), snap) for _ in range(count)]
    else:
        raise ValueError(kind)
    return [rounded(s) for s in out]


KINDS = ["free", "coplanar", "turn", "same", "nested", "touch", "open", "self", "soup"]
