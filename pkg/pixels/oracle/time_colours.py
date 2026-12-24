# SPDX-License-Identifier: GPL-3.0-or-later
"""How long Blender takes for a colour node on 1920x1080 on the CPU, beside time_colours.blood: a render
with ten of them in a row, less one without any, over ten."""
import os
import sys
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comp
from colours import Colours

W, H = 1920, 1080
scene = bpy.context.scene
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = W, H, 100
pixels = comp.noise(W, H, 1)


def bend(out):
    m = out.node.mapping
    m.curves[3].points.new(0.4, 0.55)
    m.update()


def ramp(out):
    out.node.color_ramp.interpolation = "CARDINAL"


MIX = {"data_type": "RGBA", "blend_type": "OVERLAY"}
NODES = {
    "exposure": ("CompositorNodeExposure", {}, "Image", dict(Exposure=0.5), None),
    "gamma": ("ShaderNodeGamma", {}, "Color", dict(Gamma=0.9), None),
    "hue_saturation_value": ("CompositorNodeHueSat", {}, "Image", dict(Hue=0.4, Saturation=1.1, Value=0.9), None),
    "mix_overlay": ("ShaderNodeMix", MIX, "A_Color", dict(B_Color=(0.4, 0.5, 0.6, 1), Factor_Float=0.5), None),
    "alpha_over": ("CompositorNodeAlphaOver", {}, "Background", dict(Foreground=(0.4, 0.5, 0.6, 0.5), Fac=0.5), None),
    "rgb_curves": ("CompositorNodeCurveRGB", {}, "Image", {}, bend),
    "hue_correct": ("CompositorNodeHueCorrect", {}, "Image", {}, None),
    "color_balance": ("CompositorNodeColorBalance", {}, "Image", dict(Base_Gamma=1.1), None),
    "white_point": ("CompositorNodeColorBalance", {}, "Image", dict(Type="White Point", Input_Temperature=5000), None),
    "color_correction": ("CompositorNodeColorCorrection", {}, "Image", dict(Master_Gamma=1.1), None),
    "color_ramp": ("ShaderNodeValToRGB", {}, "Fac", {}, ramp),
}


def run(name, count):
    c = Colours()
    c.tree.nodes.remove(c.file)
    c.tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    out = c.image(pixels)
    for _ in range(count):
        kind, props, socket, values, change = NODES[name]
        out = c.make(kind, props, **{socket: out}, **values)
        if change:
            change(out)
    c.tree.links.new(out, c.tree.nodes.new("NodeGroupOutput").inputs[0])
    best = 1e9
    for _ in range(6):
        t = time.perf_counter()
        bpy.ops.render.render()
        best = min(best, time.perf_counter() - t)
    return best * 1000


none = run("exposure", 0)
print("TIMES nothing %.1f ms" % none)
for name in NODES:
    print("TIMES %s %.1f ms" % (name, (run(name, 10) - none) / 10))
