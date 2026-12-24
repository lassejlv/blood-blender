# SPDX-License-Identifier: GPL-3.0-or-later
"""Alpha Over, Combine and Separate Color, RGB to BW, Brightness/Contrast, Exposure, Gamma, Hue/Saturation/Value,
Invert Color, Posterize and Mix with colours, for pkg/pixels/comp/colour_nodes_tests.blood."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
from colours import Colours, colours

c = Colours()
a, b = c.image(colours(1)), c.image(colours(2))
x, y, z = c.split(b)[:3]
ax, ay, az = c.split(a)[:3]

KIND = "CompositorNodeAlphaOver"
for how in ("Over", "Disjoint Over", "Conjoint Over"):
    for straight in (False, True):
        c.want_in("alpha_over", "%s %d" % (how, straight), c.make(KIND, Background=a, Foreground=b, Type=how, Straight_Alpha=straight))
    c.want_in("alpha_over", "%s images" % how, c.make(KIND, Background=a, Foreground=b, Type=how, Straight_Alpha=z, Fac=x))
    c.want_in("alpha_over", "%s half" % how, c.make(KIND, Background=(0.2, 0.6, 1.5, 0.3), Foreground=b, Type=how, Fac=0.5))

MODES = [("RGB", None), ("HSV", None), ("HSL", None), ("YUV", None), ("YCC", "ITUBT601"), ("YCC", "ITUBT709"), ("YCC", "JFIF")]
for mode, ycc in MODES:
    p = {"mode": mode, **({"ycc_mode": ycc} if ycc else {})}
    name = ycc or mode
    c.want_in("combine", name, c.make("CompositorNodeCombineColor", p, Red=ax, Green=ay, Blue=az, Alpha=x))
    c.want_in("combine", name + " single", c.make("CompositorNodeCombineColor", p, Red=0.3, Green=ay, Blue=0.7))
    for i in range(4):
        c.want_in("separate", "%s %d" % (name, i), c.make("CompositorNodeSeparateColor", p, i, Image=a))
c.want_in("separate", "BW", c.make("CompositorNodeRGBToBW", Image=a))

KIND = "CompositorNodeBrightContrast"
for bright, contrast in ((0, 0), (20, 30), (-40, -60), (10, 100), (5, 150), (30, -150)):
    c.want_in("adjust", "CONTRAST %d %d" % (bright, contrast), c.make(KIND, Image=a, Bright=bright, Contrast=contrast))
percent = c.make("ShaderNodeMath", {"operation": "MULTIPLY_ADD"}, Value=x, Value_001=120, Value_002=-60)
c.want_in("adjust", "CONTRAST images", c.make(KIND, Image=a, Bright=y, Contrast=percent))
KIND = "CompositorNodeExposure"
for stops in (0, 1, -2.3, 0.7):
    c.want_in("adjust", "EXPOSURE %g" % stops, c.make(KIND, Image=a, Exposure=stops))
c.want_in("adjust", "EXPOSURE image", c.make(KIND, Image=a, Exposure=x))
KIND = "ShaderNodeGamma"
for power in (1, 2.2, 0.45, 0.001, 10):
    c.want_in("adjust", "GAMMA %g" % power, c.make(KIND, Color=a, Gamma=power))
c.want_in("adjust", "GAMMA image", c.make(KIND, Color=a, Gamma=x))
KIND = "CompositorNodeHueSat"
c.want_in("adjust", "HSV default", c.make(KIND, Image=a))
c.want_in("adjust", "HSV", c.make(KIND, Image=a, Hue=0.2, Saturation=1.6, Value=0.8, Fac=0.7))
c.want_in("adjust", "HSV grey", c.make(KIND, Image=a, Hue=0.9, Saturation=0))
c.want_in("adjust", "HSV images", c.make(KIND, Image=a, Hue=x, Saturation=y, Value=z, Fac=ax))
KIND = "CompositorNodeInvert"
for rgb in (False, True):
    for alpha in (False, True):
        c.want_in("adjust", "INVERT %d %d" % (rgb, alpha), c.make(KIND, Color=a, Fac=0.8, Invert_Color=rgb, Invert_Alpha=alpha))
c.want_in("adjust", "INVERT images", c.make(KIND, Color=a, Fac=x, Invert_Color=y, Invert_Alpha=b))
KIND = "CompositorNodePosterize"
for steps in (8, 2, 0, 5.5, 2000):
    c.want_in("adjust", "POSTERIZE %g" % steps, c.make(KIND, Image=a, Steps=steps))
c.want_in("adjust", "POSTERIZE image", c.make(KIND, Image=a, Steps=c.make("ShaderNodeMath", {"operation": "MULTIPLY"}, Value=x, Value_001=20)))

KIND = "ShaderNodeMix"
modes = [e.identifier for e in c.tree.nodes.new(KIND).bl_rna.properties["blend_type"].enum_items]
assert len(modes) == 19, modes
for mode in modes:
    for clamp in (False, True):
        p = {"data_type": "RGBA", "blend_type": mode, "clamp_factor": clamp, "clamp_result": clamp}
        c.want_in("mix_color", "%s %d" % (mode, clamp), c.make(KIND, p, Factor_Float=z, A_Color=a, B_Color=b))
    p = {"data_type": "RGBA", "blend_type": mode}
    c.want_in("mix_color", mode + " half", c.make(KIND, p, Factor_Float=0.5, A_Color=a, B_Color=(0.8, 0.3, 0.1, 0.4)))

photo, noise, wild = c.image(base.photo(48, 32)), c.image(comp.noise(40, 30, 1)), c.image(comp.noise(45, 31, 2, -1, 3))
c.want("comp/alpha_over_sizes", c.make("CompositorNodeAlphaOver", Background=photo, Foreground=c.turned(noise, 0.4, 5, 3), Fac=wild))
c.want("comp/alpha_over_front", c.make("CompositorNodeAlphaOver", Background=(0.1, 0.2, 0.3, 1), Foreground=noise, Fac=wild))
c.want("comp/combine_sizes", c.make("CompositorNodeCombineColor", {"mode": "HSV"}, Green=wild, Blue=noise, Red=0.4))
c.want("comp/invert_factor", c.make("CompositorNodeInvert", Color=(0.1, 0.2, 0.3, 0.4), Fac=wild, Invert_Alpha=photo))
c.want("comp/mix_color_factor", c.make(KIND, {"data_type": "RGBA", "blend_type": "SCREEN"}, Factor_Float=photo, A_Color=(0.1, 0.2, 0.3, 1), B_Color=noise))
c.want("comp/exposure_turned", c.make("CompositorNodeExposure", Image=c.turned(wild, -0.7, -3, 1.5), Exposure=noise))
c.save()
