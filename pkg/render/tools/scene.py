# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a Cycles scene, export its evaluated geometry and shader trees, and render the reference.

blender -b -P pkg/render/tools/scene.py -- FOLDER [WIDTH SAMPLES]
"""
from pathlib import Path
import math
import sys

import bpy
import numpy as np

PKG = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(PKG / "trace/tools"), str(PKG / "shade/tests/ref")]
import export as x
from dump_graph import dump


def surface(name, color, roughness=0.4, metal=0, paint=None):
    def build(t, output):
        b = x.node(t, "ShaderNodeBsdfPrincipled", Roughness=roughness, Metallic=metal)
        b.inputs["Base Color"].default_value = x.rgba(color)
        if paint:
            t.links.new(paint(t), b.inputs["Base Color"])
        t.links.new(b.outputs[0], output.inputs["Surface"])
    return x.new_material(name, "diffuse 0 0 0", build)


def tiles(t):
    tex = x.node(t, "ShaderNodeTexChecker", Scale=18)
    tex.inputs[1].default_value = (0.21, 0.29, 0.36, 1)
    tex.inputs[2].default_value = (0.47, 0.565, 0.63, 1)
    uv = t.nodes.new("ShaderNodeTexCoord")
    t.links.new(uv.outputs["UV"], tex.inputs[0])
    return tex.outputs["Color"]


def glaze(t):
    noise = x.node(t, "ShaderNodeTexNoise", Scale=2.1, Detail=3.0, Roughness=0.6)
    p = t.nodes.new("ShaderNodeNewGeometry")
    t.links.new(p.outputs["Position"], noise.inputs["Vector"])
    mix = t.nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = (0.012, 0.045, 0.11, 1)
    mix.inputs[2].default_value = (0.025, 0.78, 0.62, 1)
    t.links.new(noise.outputs["Fac"], mix.inputs[0])
    return mix.outputs[0]


def sticker(t):
    tex = t.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images["bands.png"]
    tex.interpolation = "Linear"
    uv = t.nodes.new("ShaderNodeTexCoord")
    t.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    return tex.outputs["Color"]


def build(folder, width, samples):
    scene = x.reset(width=width, height=width * 5 // 8, samples=samples)
    scene.view_settings.view_transform = "Standard"
    scene.render.dither_intensity = 0
    scene.world = x.world((0.23, 0.33, 0.5), 0.68)
    cam = x.add_camera((3.8, -8.3, 3.85), (0, 0, 1.06), lens=58)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 9
    cam.data.dof.aperture_fstop = 0.65
    yy, xx = np.indices((32, 64))
    bands = np.where(((xx + np.rint(2 * np.sin(yy * np.pi / 8))) % 16 < 7)[..., None],
                     (0.75, 0.18, 0.025, 1.0), (1.0, 0.83, 0.55, 1.0))
    image = bpy.data.images.new("bands", 64, 32, float_buffer=True)
    image.pixels.foreach_set(bands.astype("f").ravel())
    image.filepath_raw = str(folder / "bands.png")
    image.file_format = "PNG"
    image.save()
    bpy.data.images.load(str(folder / "bands.png"))
    x.add("plane", surface("tiles", (1, 1, 1), 0.33, paint=tiles), size=18)
    segs = 48 if width > 100 else 12
    x.add("uv_sphere", surface("jade", (1, 1, 1), 0.18, paint=glaze),
          at=(-0.82, 0.22, 1.04), radius=1.04, segments=segs, ring_count=segs // 2, smooth=True)
    x.add("uv_sphere", surface("bands", (1, 1, 1), 0.3, paint=sticker),
          at=(0.92, -0.45, 0.69), radius=0.69, segments=segs, ring_count=segs // 2, smooth=True)
    x.add("torus", surface("copper", (0.88, 0.39, 0.14), 0.22, 0.94), at=(0.59, 1.25, 1.34),
          turn=(1.31, 0.17, 0.1), major_radius=1.01, minor_radius=0.32, major_segments=segs, minor_segments=segs // 2, smooth=True)
    x.add_light("AREA", 430, at=(-2.7, -3.3, 5.6), to=(0, 0, 0.9), size=3.3, color=(1, 0.86, 0.72))
    x.add_light("AREA", 280, at=(3, 2, 4.6), to=(0, 0, 0.9), size=2, color=(0.68, 0.81, 1))
    return scene


def export(folder, width, samples):
    folder.mkdir(parents=True, exist_ok=True)
    scene = build(folder, width, samples)
    bpy.context.view_layer.update()
    if width > 100:
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / "still.blend"))
    owners = {}

    class Writer(x.Writer):
        def shader(self, owner):
            index = super().shader(owner)
            owners[index] = owner
            return index

    x.Writer = Writer
    (folder / "frame.scene").write_text(x.scene_text())
    for i, owner in owners.items():
        if not owner or owner.name == "light white":
            continue
        tree = owner.node_tree
        graph = dump(tree)
        for node in tree.nodes:
            if node.bl_idname in {"ShaderNodeTexImage", "ShaderNodeTexEnvironment"}:
                graph += f"option\t{node.name}\timage\t{node.image.name}\n"
        (folder / f"{i}.nodes").write_text(graph)
    (folder / "images.txt").write_text("bands.png\n")
    passes, _ = x.render()
    passes["Combined"].astype("<f4").tofile(folder / "cycles.f32")
    if width > 100:
        scene.render.image_settings.media_type = "IMAGE"
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_depth = "8"
        bpy.data.images["Render Result"].save_render(str(folder / "cycles.png"))


if __name__ == "__main__":
    folder, *args = sys.argv[sys.argv.index("--") + 1:]
    export(Path(folder).resolve(), *(map(int, args) if args else (48, 16)))
