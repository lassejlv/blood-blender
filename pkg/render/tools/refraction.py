# SPDX-License-Identifier: GPL-3.0-or-later
"""Record first samples at the triangulation edges in the live refraction cases."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy
import document
import shaders


def first():
    c = bpy.context.scene.cycles
    c.use_sample_subset = True
    c.sample_offset = 0
    c.sample_subset_length = 1
    return shaders.x.render()[0]["Combined"]


with (HERE.parent / "fixtures/document/refraction.f32").open("wb") as out:
    s = document.build()
    document.variant(s, {"feature": "setting.layer.use_pass_transmission_indirect"})
    frame = first()
    for x, y in [(14, 10), (16, 12)]:
        frame[y, x].astype("<f4").tofile(out)
    for kind in ("BsdfGlass", "BsdfRefraction"):
        for mode in ("BECKMANN", "GGX"):
            owner = shaders.setup(kind)
            shaders.configure(owner, kind, {"distribution": mode})
            frame = first()
            for x, y in [(9, 6), (10, 7), (15, 12)]:
                frame[y, x].astype("<f4").tofile(out)
