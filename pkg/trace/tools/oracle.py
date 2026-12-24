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
    elif name == "worldfog":
        s = x.reset(20, 14, 16)
        x.add_camera((2.0, -4.0, 2.5), (0, 0, 0.5))
        x.add("plane", x.diffuse((0.7, 0.6, 0.5)), size=15)
        x.add_light("POINT", 80, at=(-0.4, -1.3, 2.2), shadow_soft_size=0.3)
        s.world = x.fog(0.07, 0.04, 0.12, kind="world", sampling="EQUIANGULAR")
        s.cycles.volume_biased = True
        s.cycles.volume_bounces = 2
        s.view_layers[0].cycles.use_pass_volume_direct = True
        s.view_layers[0].cycles.use_pass_volume_indirect = True
    elif name == "emitter":
        s = x.reset(20, 14, 16)
        x.add_camera((2.0, -4.0, 2.5), (0, 0, 0.5))
        x.add("plane", x.diffuse((0.7, 0.6, 0.5)), size=15)
        x.add("cube", x.emission((0.8, 0.4, 0.2), 4.0), at=(0.5, 0.2, 1.1), size=1.4)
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
    group = case["feature"].split(".")[1]
    target = s.render if group == "render" else s.cycles
    key = case["feature"].split(".")[-1]
    if group == "cycles_material":
        target = s.objects["Cube"].data.materials[0].cycles
    if group == "cycles_world":
        target = s.world.cycles
    if group == "cycles_layer":
        target = s.view_layers[0].cycles
        setattr(target, key, False)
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
    for name in ("studio", "adaptive", "motion", "fog", "height", "worldfog", "emitter"):
        setup(name)
        (folder / (name + ".scene")).write_text(x.scene_text())
