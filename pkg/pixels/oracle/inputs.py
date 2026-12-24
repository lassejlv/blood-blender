# SPDX-License-Identifier: GPL-3.0-or-later
"""The input nodes, for pkg/pixels/comp/inputs_tests.blood."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place

c = place.Place()
c.scene.render.resolution_x, c.scene.render.resolution_y = 48, 36
c.scene.frame_set(37)
c.scene.render.fps, c.scene.render.fps_base = 24, 1.001
photo, wild, factor = [c.named(n) for n in ("photo", "wild", "factor")]


def moved(image, x=4.5, y=-2.6, angle=33, scale=1.4):
    return c.node("CompositorNodeTransform", {"X": x, "Y": y, "Angle": math.radians(angle), "Scale": scale}, {"Image": image}).outputs[0]


tilted, turned = moved(photo), moved(wild, -3, 7.25, 160, 0.7)
stretched = c.node("CompositorNodeScale", {"X": 1.9, "Y": 0.45}, {"Image": moved(photo, 0, 0, -20, 1)}).outputs[0]

for name, image in (("photo", photo), ("wild", wild), ("tilted", tilted)):
    n = c.node("CompositorNodeImageCoordinates", links={"Image": image})
    for out in n.outputs:
        s = c.onto(wild, out) if name == "tilted" else out
        c.want("coordinates_%s_%s" % (name, out.name.lower()), s, "RGBA")
for image in (photo, wild, tilted, turned, stretched, moved(photo, 0, 0, 90, 2)):
    for out in c.node("CompositorNodeImageInfo", links={"Image": image}).outputs:
        c.value("info", out)

REFERENCES = ("PER_DIMENSION", "X", "Y", "Greater", "Smaller", "Diagonal")
uv = c.node("CompositorNodeImageCoordinates", links={"Image": photo}).outputs["Uniform"]
for kind in ("FLOAT", "VECTOR"):
    for r in REFERENCES:
        p = {"data_type": kind, "reference_dimension": r}
        given = {"Float Value": 0.37} if kind == "FLOAT" else {"Vector Value": (0.37, -1.2)}


        def node(values=None, links=None):
            n = c.node("CompositorNodeRelativeToPixel", props=p)
            for k, v in (values or {}).items():
                next(s for s in n.inputs if s.identifier == k).default_value = v
            for k, v in (links or {}).items():
                c.tree.links.new(v, next(s for s in n.inputs if s.identifier == k))
            return next(s for s in n.outputs if s.enabled)


        for image in (photo, tilted, None):
            c.value("relative", node(given, {"Image": image} if image else None))
        key = "Float Value" if kind == "FLOAT" else "Vector Value"
        if r in ("PER_DIMENSION", "Diagonal"):
            c.want("relative_%s_%s" % (kind.lower(), r.lower()), node(links={key: factor if kind == "FLOAT" else uv, "Image": tilted}), "RGBA")
c.want("relative_tilted", c.onto(wild, node(links={"Vector Value": tilted, "Image": wild})), "RGBA")

for size, color in (((7, 3), (0.2, 0.5, 3, 0.4)), ((0, -4), (1, 2, 3, 1))):
    c.want("blank_%d" % abs(size[1]), c.node("CompositorNodeBlankImage", {"Size": size, "Color": color}).outputs[0])
for v in ((0, 0, 1), (0.3, -0.2, 0.5), (0, 0, 0), (-1, 1, 1)):
    n = c.node("CompositorNodeNormal")
    n.outputs[0].default_value = v
    c.value("plain", n.outputs[0])
n = c.node("CompositorNodeRGB")
n.outputs[0].default_value = (0.1, 2.5, 0.3, 0.6)
c.value("plain", n.outputs[0])
n = c.node("ShaderNodeValue")
n.outputs[0].default_value = -1.75
c.value("plain", n.outputs[0])
for out in c.node("CompositorNodeSceneTime").outputs:
    c.value("plain", out)
for start, end in ((1, 250), (40, 60), (1, 20), (37, 37), (30, 41), (50, 20)):
    c.value("time", c.node("CompositorNodeTime", {"Start Frame": start, "End Frame": end}).outputs[0])
c.run("inputs")
