# SPDX-License-Identifier: GPL-3.0-or-later
"""Live Cycles checks. Run with blender -b -P pkg/trace/tools/oracle.py to export only the scene inputs."""
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scenes
import export as x


def setup(name):
    if name == "studio":
        s = x.reset(24, 16, 16)
        x.add_camera((4.5, -5.0, 3.2), (0, 0, 0.6))
        x.add("plane", x.diffuse((0.7, 0.6, 0.5)), size=8)
        x.add("cube", x.diffuse((0.2, 0.5, 0.8)), at=(-0.9, 0.4, 0.75), turn=(0, 0, 0.5), size=1.5)
        x.add("ico_sphere", x.mirror((0.9, 0.8, 0.6)), at=(1, -0.4, 0.7), radius=0.7, subdivisions=1)
        x.add("plane", x.transparent((0.9, 0.6, 0.4)), at=(0, -1, 1.8), size=1.8)
        x.add_light("POINT", 250, at=(2, -2, 4), shadow_soft_size=0.35)
        x.add_light("AREA", 90, at=(-2, 0.5, 3.5), size=1.8)
        s.world = x.world((0.2, 0.25, 0.3))
    elif name == "adaptive":
        setup("studio")
        c = scenes.cycles()
        c.samples = 128
        c.use_adaptive_sampling = True
        c.adaptive_threshold = 0.05
        c.adaptive_min_samples = 16
        bpy.context.scene.view_layers[0].cycles.pass_debug_sample_count = True
    elif name == "motion":
        setup("studio")
        scenes.move(bpy.context.scene.camera, location=((4.0, -5.0, 3.0), (5.0, -5.0, 3.4)))
        scenes.blur()
        scenes.cycles().rolling_shutter_type = "TOP"
        scenes.cycles().rolling_shutter_duration = 0.4
    elif name == "fog":
        scenes.fog_mis()
    elif name == "height":
        scenes.fog_height()
    else:
        raise ValueError(name)
    bpy.context.view_layer.update()


def render(case, writer):
    import items
    name = Path(case["scene"]).stem
    setup(name)
    s = bpy.context.scene
    bpy.context.preferences.view.show_developer_ui = True
    bpy.context.preferences.experimental.use_cycles_debug = True
    target = s.render if case["feature"].startswith("setting.render.") else s.cycles
    key = case["feature"].split(".")[-1]
    before, _ = x.render()
    setattr(target, key, case["props"][key])
    after, _ = x.render()
    changed = any(not np.array_equal(before.get(n), a) for n, a in after.items())
    return {"changed": changed, "out": {
        n: items.image(a.ravel().tolist(), a.shape[1], a.shape[0], a.shape[2], writer)
        for n, a in after.items()
    }}


if __name__ == "__main__":
    folder = HERE.parent / "inputs"
    folder.mkdir(exist_ok=True)
    for name in ("studio", "adaptive", "motion", "fog", "height"):
        setup(name)
        (folder / (name + ".scene")).write_text(x.scene_text())
