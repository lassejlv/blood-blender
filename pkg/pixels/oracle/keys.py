# SPDX-License-Identifier: GPL-3.0-or-later
"""Key nodes, alpha nodes, shape masks and Split, for pkg/pixels/comp/keys_tests.blood.

The image of a key node is its input times the matte, so most cases keep the matte alone, which is a
quarter of the size."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import matte

c = matte.Cases()
photo = c.image(base.photo(48, 32))
noise = c.image(comp.noise(40, 30, 1))
wild = c.image(comp.noise(45, 31, 2, -1, 3))
GREEN = (0.05, 0.8, 0.1, 1)


def key(name, kind, image, values=None, links=None, picture=False):
    n = c.node(kind, values, dict({"Image": image} if image else {}, **(links or {})))
    c.want(name, n.outputs["Matte"])
    if picture:
        c.want(name + "_image", n.outputs["Image"])


def spread(output):
    """File Output writes no single values, so lay one over an image."""
    n = c.node("ShaderNodeMix", props={"data_type": "RGBA"})
    f, a, b = [next(s for s in n.inputs if s.name == name and s.type == t) for name, t in
               (("Factor", "VALUE"), ("A", "RGBA"), ("B", "RGBA"))]
    f.default_value = 1
    c.tree.links.new(photo, a)
    c.tree.links.new(output, b)
    return next(s for s in n.outputs if s.type == "RGBA")


def single(r, g, b, a):
    n = c.tree.nodes.new("CompositorNodeRGB")
    n.outputs[0].default_value = (r, g, b, a)
    return n.outputs[0]


K = "CompositorNodeChromaMatte"
key("chroma", K, photo, {"Key Color": GREEN}, picture=True)
key("chroma_wide", K, photo, {"Key Color": GREEN, "Minimum": 0.6, "Maximum": 2.5, "Falloff": 0.3})
key("chroma_wild", K, wild, {"Key Color": (0.9, 0.2, 1.4, 0.5), "Minimum": 1.0, "Maximum": 3.0, "Falloff": 0.7})
key("chroma_noise", K, photo, {"Minimum": 0.4, "Maximum": 2.0}, {"Key Color": noise})
key("chroma_gray", K, photo, {"Key Color": (0.5, 0.5, 0.5, 1), "Maximum": 2.0})
n = c.node(K, {"Key Color": GREEN, "Maximum": 2.0}, {"Image": single(0.1, 0.7, 0.2, 0.9)})
c.want("chroma_single", spread(n.outputs["Image"]))
key("chroma_levels", K, photo, {"Key Color": GREEN}, {"Minimum": noise, "Maximum": wild, "Falloff": photo})

K = "CompositorNodeColorMatte"
key("color", K, photo, {"Key Color": GREEN}, picture=True)
key("color_wide", K, wild, {"Key Color": (1.0, 0.3, 0.35, 1), "Hue": 0.4, "Saturation": 0.6, "Value": 0.9})
key("color_noise", K, noise, {"Hue": 0.5, "Saturation": 0.5, "Value": 0.5}, {"Key Color": photo})

K = "CompositorNodeChannelMatte"
CHANNELS = {"RGB": "RGB", "HSV": "HSV", "YUV": "YUV", "YCC": ("Y", "CB", "CR")}
SOCKET = {"RGB": "RGB", "HSV": "HSV", "YUV": "YUV", "YCC": "YCbCr"}
MENU = {"YCC": "YCbCr"}
for space, channels in CHANNELS.items():
    for i, ch in enumerate(channels):
        label = {"CB": "Cb", "CR": "Cr"}.get(ch, ch)
        s = MENU.get(space, space)
        key("channel_%s_%d_max" % (space.lower(), i), K, noise,
            {"Color Space": s, SOCKET[space] + " Key Channel": label, "Minimum": 0.2, "Maximum": 0.95})
        other = channels[(i + 1) % 3]
        other = {"CB": "Cb", "CR": "Cr"}.get(other, other)
        key("channel_%s_%d_single" % (space.lower(), i), K, wild if i == 1 else noise,
            {"Color Space": s, SOCKET[space] + " Key Channel": label, "Limit Method": "Single",
             SOCKET[space] + " Limit Channel": other, "Minimum": 0.1, "Maximum": 0.8})
key("channel_default", K, photo, picture=True)
key("channel_levels", K, photo, None, {"Minimum": noise, "Maximum": wild})

K = "CompositorNodeDiffMatte"
def difference(name, a, b, values=None, links=None, picture=False):
    key(name, K, None, values, dict({"Image 1": a, "Image 2": b}, **(links or {})), picture)
difference("difference", photo, noise, picture=True)
difference("difference_hard", wild, photo, {"Tolerance": 0.8, "Falloff": 0})
difference("difference_wide", wild, noise, {"Tolerance": 0.3, "Falloff": 0.9}, {"Falloff": photo})

K = "CompositorNodeDistanceMatte"
for space in ("RGB", "YCC"):
    key("distance_" + space.lower(), K, photo, {"Key Color": GREEN, "Color Space": space, "Falloff": 0.5})
    key("distance_wild_" + space.lower(), K, wild, {"Color Space": space, "Tolerance": 0.4, "Falloff": 0.8},
        {"Key Color": noise})
key("distance_hard", K, photo, {"Key Color": GREEN, "Tolerance": 0.5, "Falloff": 0})

K = "CompositorNodeLumaMatte"
key("luminance", K, photo, picture=True)
key("luminance_narrow", K, wild, {"Minimum": 0.3, "Maximum": 0.8})
key("luminance_turned", K, wild, {"Minimum": 0.8, "Maximum": 0.2})
key("luminance_levels", K, noise, None, {"Minimum": photo, "Maximum": wild})

K = "CompositorNodeColorSpill"
def spill(name, image, values=None, links=None):
    c.want(name, c.node(K, values, dict({"Image": image}, **(links or {}))).outputs[0])
spill("spill", photo)
for i, ch in enumerate("RGB"):
    spill("spill_%d_single" % i, noise, {"Spill Channel": ch, "Limit Channel": "RGB"[(i + 2) % 3], "Limit Strength": 0.7})
    spill("spill_%d_average" % i, noise, {"Spill Channel": ch, "Limit Method": "Average", "Factor": 0.8,
          "Use Spill Strength": True, "Strength": (0.3, 0.6, 0.9, 0.2)})
spill("spill_links", wild, {"Use Spill Strength": True}, {"Factor": noise, "Limit Strength": photo, "Strength": noise})

K = "CompositorNodeSetAlpha"
for mode, name in (("Apply Mask", "apply"), ("Replace Alpha", "replace")):
    c.want("set_alpha_" + name, c.node(K, {"Type": mode}, {"Image": wild, "Alpha": noise}).outputs[0])
c.want("set_alpha_value", c.node(K, {"Alpha": 0.25}, {"Image": photo}).outputs[0])
c.want("set_alpha_single", c.node(K, {"Image": (0.2, 0.4, 0.6, 1)}, {"Alpha": noise}).outputs[0])
K = "CompositorNodePremulKey"
for mode, name in (("To Premultiplied", "premultiplied"), ("To Straight", "straight")):
    c.want("convert_" + name, c.node(K, {"Type": mode}, {"Image": wild}).outputs[0])
c.want("convert_photo", c.node(K, {"Type": "To Straight"}, {"Image": photo}).outputs[0])

ys, xs = [], []
SHAPES = {"flat": {"Position": (0.4, 0.55), "Size": (0.5, 0.3)},
          "turned": {"Position": (0.62, 0.3), "Size": (0.7, 0.2), "Rotation": 0.7},
          "over": {"Position": (0.1, 1.1), "Size": (0.9, 0.95), "Rotation": -2.0}}
for kind, shape in (("CompositorNodeBoxMask", "box"), ("CompositorNodeEllipseMask", "ellipse")):
    for op in ("Add", "Subtract", "Multiply", "Not"):
        for k, (name, v) in enumerate(SHAPES.items()):
            image = (noise, photo, wild)[k]
            other = (0.6, wild, noise)[k]
            values, links = dict(v, Operation=op), {"Mask": image}
            if isinstance(other, float):
                values["Value"] = other
            else:
                links["Value"] = other
            c.want("%s_%s_%s" % (shape, op.lower(), name), c.node(kind, values, links).outputs[0])
    c.want(shape + "_empty", c.node(kind, {"Size": (0, 0.5)}, {"Mask": noise}).outputs[0])

c.scene.render.resolution_x, c.scene.render.resolution_y = 37, 26
for kind, shape in (("CompositorNodeBoxMask", "box"), ("CompositorNodeEllipseMask", "ellipse")):
    c.want(shape + "_scene", c.node(kind, {"Mask": 0.25, "Size": (0.5, 0.4), "Rotation": 0.3}).outputs[0])
    c.want(shape + "_scene_value", c.node(kind, {"Mask": 0.25, "Size": (0.8, 0.6)}, {"Value": noise}).outputs[0])

K = "CompositorNodeSplit"
def split(name, a, b, values=None):
    n = c.node(K, values)
    for s, v in ((n.inputs[2], a), (n.inputs[3], b)):
        if isinstance(v, tuple):
            s.default_value = v
        else:
            c.tree.links.new(v, s)
    c.want(name, n.outputs[0])
split("split", photo, noise)
split("split_turned", noise, wild, {"Position": (0.3, 0.8), "Rotation": 2.2})
split("split_single", (0.1, 0.2, 0.3, 0.4), wild, {"Rotation": math.pi / 2})
split("split_singles", (0.1, 0.2, 0.3, 0.4), (0.5, 0.6, 0.7, 0.8))
c.run("keys")
