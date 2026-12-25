# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the cases of this folder: python3 pkg/image_editor/fixtures/make.py [NAME ..]

box.json is the one of pkg/uv_edit/fixtures.
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
r = lambda x: round(x, 6)


def editor(rng):
    s = {"zoom": rng.choice((1.0, 0.25, 3.0, r(rng.uniform(0.05, 9)))), "offset": [r(rng.uniform(-400, 400)), r(rng.uniform(-400, 400))],
         "cursor": [r(rng.uniform(-1, 2)), r(rng.uniform(-1, 2))], "tiles": rng.choice(([1, 1], [3, 2]))}
    if rng.random() < 0.6:
        s["image"] = [*rng.choice(((512, 512), (4096, 1000), (64, 2000), (9000, 7000))), *rng.choice(((1, 1), (1, 1), (1, 2), (4, 3)))]
    return s


def box(rng, case):
    x, y = rng.uniform(-1, 0.5), rng.uniform(-1, 0.5)
    size = rng.uniform(0.3, 2)
    case["space"]["view"] = [r(x), r(x + size), r(y), r(y + size * 0.6)]
    a, b = sorted(rng.sample(range(1500), 2)), sorted(rng.sample(range(900), 2))
    return {"xmin": a[0], "xmax": a[1] + 5, "ymin": b[0], "ymax": b[1] + 5, "wait_for_input": False, "zoom_out": rng.random() < 0.4}


def to(rng, case):
    case["space"]["to_mouse"] = rng.random() < 0.7
    return {"location": [r(rng.uniform(-0.5, 1.5)), r(rng.uniform(-0.5, 1.5))]}


def selected(rng, case):
    case["mesh"] = rng.choice(("fixture:suzanne_uv", "./fixtures/box.json"))
    return {}


SETS = {
    "view_all": lambda rng, case: {"fit_view": rng.random() < 0.5},
    "view_cursor_center": lambda rng, case: {**selected(rng, case), "fit_view": rng.random() < 0.5},
    "view_center_cursor": selected,
    "view_selected": selected,
    "view_pan": lambda rng, case: {"offset": [r(rng.uniform(-90, 90)), r(rng.uniform(-90, 90))]},
    "view_zoom": lambda rng, case: {"factor": rng.choice((0.5, 1.1, 40.0, 0.001, 2000.0))},
    "view_zoom_in": to,
    "view_zoom_out": to,
    "view_zoom_ratio": lambda rng, case: {"ratio": rng.choice((0.125, 1.0, 8.0, 0.0001, 100000.0))},
    "view_zoom_border": box,
    "change_frame": lambda rng, case: {"frame": rng.randrange(-20, 400)},
}

if __name__ == "__main__":
    for name in sys.argv[1:] or SETS:
        rng = random.Random(name)
        lines = []
        for _ in range(30):
            case = {"space": editor(rng)}
            case["props"] = SETS[name](rng, case)
            lines.append(json.dumps(case, separators=(",", ":")))
        with open(os.path.join(HERE, name + ".jsonl"), "w") as f:
            f.write("\n".join(lines) + "\n")
