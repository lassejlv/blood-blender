# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the IES files in tests/data/ies, each with another symmetry, type or oddity, and what the
IES Texture node of the real Blender makes of them."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_ref import DATA, evaluate, np, save

rng = np.random.default_rng(9)
HEAD = "IESNA:LM-63-1995\n[TEST] %s\nTILT=NONE\n"


def lamp(name, kind, v, h, head=None, line="1 1000 %s %d %d %d 1 0.1 0.2 0.05\n%s 0.95 60\n", factor="1.5", ballast="1.0"):
    text = (head or HEAD % name) + line % (factor, len(v), len(h), kind, ballast)
    text += " ".join("%g" % x for x in v) + "\n" + " ".join("%g" % x for x in h) + "\n"
    for i in range(len(h)):
        a = np.radians(np.asarray(v, float))
        row = 800 * np.abs(np.cos(a)) ** (1 + i % 3) * (1 + 0.5 * np.sin(1.7 * i)) + rng.uniform(0, 60, len(v))
        text += " ".join("%.1f" % x for x in row) + "\n"
    return text


r = lambda a, b, s: np.arange(a, b + 0.5 * s, s)
files = {
    "c_full": lamp("full circle", 1, r(0, 180, 15), r(0, 360, 45)),
    "c_quadrant": lamp("one quadrant", 1, r(0, 90, 10), r(0, 90, 22.5)),
    "c_half": lamp("half", 1, r(0, 90, 10), r(0, 180, 30)),
    "c_single": lamp("rotation symmetric", 1, [0, 5, 15, 30, 50, 75, 90, 120, 180], [0]),
    "c_no_360": lamp("last angle left out", 1, r(0, 180, 20), r(0, 330, 30)),
    "c_from_90": lamp("90 to 270", 1, r(0, 90, 15), r(90, 270, 30)),
    "c_part": lamp("part of the circle, upper half only", 1, r(90, 180, 15), [0, 20, 50, 100]),
    "b_quadrant": lamp("type B, mirrored", 2, r(0, 90, 15), r(0, 90, 18)),
    "b_full": lamp("type B", 2, r(-90, 90, 20), r(-90, 90, 30)),
    "a_half": lamp("type A, mirrored", 3, r(-90, 90, 20), r(0, 90, 18)),
    "a_full": lamp("type A", 3, r(-90, 90, 30), r(-90, 90, 22.5)),
    "tilt_include": lamp("tilt", 1, r(0, 90, 15), r(0, 90, 30), "IESNA91\nTILT=INCLUDE\n1\n3\n0 45 90\n1.0 0.95 .9\n"),
    "numbers": lamp("odd numbers", 1, r(0, 90, 15), r(0, 90, 30), factor=".5e+1", ballast="+5.").replace(" ", " , ", 40),
    "crlf": lamp("carriage returns", 1, r(0, 90, 15), r(0, 90, 30)).replace("\n", "\r\n"),
    "real_count": lamp("a real where an integer belongs", 1, r(0, 90, 15), r(0, 90, 30)).replace("\n1 1000", "\n1.5 "),
    "truncated": lamp("cut off", 1, r(0, 90, 15), r(0, 90, 30))[:-30],
    "no_tilt": "IESNA91\n1 1000 1 2 1 1 1 0 0 0\n1 1 60\n0 90\n0\n10 20\n",
    "bad_type": lamp("type 4", 4, r(0, 90, 45), r(0, 90, 45)),
    "words": lamp("words", 1, r(0, 90, 45), r(0, 90, 45)).replace("1000", "many"),
}
folder = os.path.join(DATA, "ies")
os.makedirs(folder, exist_ok=True)
for name, text in files.items():
    with open(os.path.join(folder, name + ".ies"), "w", newline="") as f:
        f.write(text)

n = 220
v = rng.normal(size=(n, 3))
v[:14] = [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 0), (1, 1, 0), (-1, -1, -1), (0, 1e-4, -1),
          (0, -1e-4, 1), (1e5, -2e5, 3e4), (1e-6, 1e-6, -1e-6), (-1e-7, -1, 0)]
strength = np.where(np.arange(n) % 5 == 0, rng.uniform(-2, 50, n), 1.0)


def build(b):
    out = []
    for name in sorted(files):
        node = b.node("ShaderNodeTexIES", {"mode": "EXTERNAL", "filepath": os.path.join(folder, name + ".ies")}, {"Vector": "v", "Strength": "s"})
        out.append(node.outputs[0])
    return out


save("ies", *evaluate({"v": v, "s": strength}, build))
