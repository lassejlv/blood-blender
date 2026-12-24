# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the document in document_tests.blood with Blender 5.3.1."""
import sys
from pathlib import Path
import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "trace/tools"))
import export as x


def build():
    s = x.reset(width=32, height=24, samples=16)
    s.cycles.sampling_pattern = "BLUE_NOISE"
    s.cycles.seed = 7
    s.cycles.blur_glossy = 1
    s.view_settings.view_transform = "Standard"
    s.render.dither_intensity = 0
    s.world = x.world((0.1, 0.2, 0.4), 0.75)
    cam = x.add_camera((0, 0, 6), (0, 0, 0))
    cam.rotation_euler = (0, 0, 0)
    x.add("plane", x.diffuse((0.48, 0.45, 0.35)), size=3.6)
    parent = bpy.data.objects.new("Parent", None)
    s.collection.objects.link(parent)
    parent.location = (-0.55, 0.25, 0)
    cube = x.add("cube", x.diffuse((0.2, 0.6, 0.9)), at=(0, 0, 0.55), turn=(0, 0, 0.3), size=1.1)
    cube.parent = parent
    other = bpy.data.objects.new("Instance", cube.data)
    other.location = (0.78, -0.26, 0.4)
    other.scale = (0.62, 0.62, 0.62)
    s.collection.objects.link(other)
    x.add_light("POINT", 165, at=(-1.2, -1.6, 3), shadow_soft_size=0.3)
    x.add("plane", x.emission((1, 0, 0)), at=(0, 0, 2), size=6).hide_render = True
    return s


if __name__ == "__main__":
    s = build()
    folder = HERE.parent / "fixtures/document"
    folder.mkdir(exist_ok=True)
    passes, _ = x.render()
    passes["Combined"].astype("<f4").tofile(folder / "cycles.f32")
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_depth = "8"
    bpy.data.images["Render Result"].save_render(str(folder / "cycles.png"))
