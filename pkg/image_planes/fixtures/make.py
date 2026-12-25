# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the cases of this folder: python3 pkg/image_planes/fixtures/make.py"""
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = "../image_editor/fixtures/files/"
AXES = ("+X", "+Y", "+Z", "-X", "-Y", "-Z")
some = lambda rng, a, b, n=3: [round(rng.uniform(a, b), 4) for _ in range(n)]


def look(rng):
    return {"interpolation": rng.choice(("Linear", "Closest", "Cubic", "Smart")), "extension": rng.choice(("CLIP", "EXTEND", "REPEAT")), "shader": rng.choice(("PRINCIPLED", "SHADELESS", "EMISSION")),
            "emit_strength": rng.choice((1.0, 2.5)), "use_transparency": rng.random() < 0.6, "render_method": rng.choice(("DITHERED", "BLENDED")), "use_backface_culling": rng.random() < 0.3}


def case(rng, files):
    return {"files": ["./" + FILES + f for f in files], "cursor": some(rng, -2, 2), "resolution": rng.choice(([1920, 1080], [600, 900])),
            "camera": {"location": some(rng, -9, 9), "rotation": some(rng, -3, 3), "lens": rng.choice((50, 24.5)), "ortho": rng.random() < 0.3, "ortho_scale": 7.3,
                       "fit": rng.choice(("AUTO", "HORIZONTAL", "VERTICAL"))}}


def planes(rng, i):
    c = case(rng, rng.sample(("clear.png", "photo.jpg", "sky.hdr", "page.bmp"), rng.randint(1, 3)))
    # Every value once at least.
    c["props"] = {**look(rng), "offset": rng.random() < 0.8, "offset_axis": AXES[i % 6], "offset_amount": rng.choice((0.1, 0.5)), "align_axis": (*AXES, "CAM", "CAM_AX")[i % 8], "align_track": rng.random() < 0.4,
                  "size_mode": ("ABSOLUTE", "CAMERA", "CAMERA", "DPI", "DPBU")[i % 5], "fill_mode": rng.choice(("FILL", "FIT")), "height": rng.choice((1.0, 2.5)), "factor": rng.choice((600.0, 10.0))}
    return c


def convert(rng, i):
    c = case(rng, [rng.choice(("clear.png", "photo.jpg"))])
    c["empty"] = {"location": some(rng, -3, 3), "rotation": some(rng, -3, 3), "size": rng.choice((1.0, 5.0)), "offset": some(rng, -1, 1, 2)}
    if i % 4 == 3:
        c["parent"] = {"location": some(rng, -3, 3), "rotation": some(rng, -3, 3), "inverse": some(rng, -1, 1), "turn": some(rng, -1, 1)}
    c["props"] = {**look(rng), "name_from": rng.choice(("OBJECT", "IMAGE")), "delete_ref": rng.random() < 0.6}
    return c


if __name__ == "__main__":
    for name, make in (("import_as_mesh_planes", planes), ("convert_to_mesh_plane", convert)):
        rng = random.Random(name)
        with open(os.path.join(HERE, name + ".jsonl"), "w") as f:
            f.writelines(json.dumps(make(rng, i), separators=(",", ":")) + "\n" for i in range(40))
