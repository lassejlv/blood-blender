# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the two linear light group passes from the document test scene in Blender."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import document

s = document.build()
layer = s.view_layers[0]
layer.lightgroups.add(name="Lamp")
layer.lightgroups.add(name="Daylight")
s.objects["light"].lightgroup = "Lamp"
s.world.lightgroup = "Daylight"
passes, _ = document.x.render()
with (HERE.parent / "fixtures/document/lightgroups.f32").open("wb") as f:
    for name in ("Combined_Lamp", "Combined_Daylight"):
        f.write(passes[name].astype("<f4").tobytes())
