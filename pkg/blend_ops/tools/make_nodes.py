# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes a file with every node type there is, each setting changed: blender -b --factory-startup -P make_nodes.py -- OUT.blend
With `small` before OUT.blend, only the groups, the material, the world and the compositor: fixtures/trees.blend."""
import os
import random
import re
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from node_facts import TABLE  # noqa: E402

R = random.Random(5)
bpy.data.images.new("Picture", 8, 8).use_fake_user = True


def change(owner, name, how):
    """Another value, if Blender takes one."""
    p = owner.bl_rna.properties[name]
    if p.is_readonly and p.type not in ("POINTER", "COLLECTION"):
        return
    try:
        if how.startswith("choice"):
            setattr(owner, name, R.choice(re.findall(r"(\S+)=-?\d+", how)))
        elif how.startswith("flags"):
            setattr(owner, name, set(R.sample(re.findall(r"(\S+)=-?\d+", how), 2)))
        elif how.startswith(("set", "clear")):
            setattr(owner, name, R.random() < 0.5)
        elif how.startswith("bits"):
            setattr(owner, name, [R.random() < 0.5 for _ in range(p.array_length)])
        elif how == "number":
            low, high = max(p.soft_min, -5), min(p.soft_max, 5)
            one = lambda: R.randint(int(low), int(high)) if p.type == "INT" else R.uniform(low, high)
            setattr(owner, name, [one() for _ in getattr(owner, name)] if p.is_array else one())
        elif how in ("text", "string") and name != "socket_idname":
            setattr(owner, name, "Some text %d" % R.randint(0, 99))
        elif how == "image":
            setattr(owner, name, bpy.data.images["Picture"])
        elif how == "ramp":
            r = getattr(owner, name)
            r.interpolation, r.color_mode = R.choice(["EASE", "CONSTANT", "B_SPLINE", "CARDINAL"]), "HSV"
            r.hue_interpolation = R.choice(["FAR", "CW", "CCW"])
            r.elements.new(0.3).color = (0.1, 0.5, 0.9, 0.4)
        elif how == "curve":
            m = getattr(owner, name)
            for c in m.curves:
                c.points.new(R.uniform(0.2, 0.8), R.uniform(0.2, 0.8)).handle_type = R.choice(["AUTO", "VECTOR", "AUTO_CLAMPED"])
            m.extend, m.use_clip = "HORIZONTAL", False
            m.update()
        elif how.startswith("items"):
            all = getattr(owner, name)
            for k in range(2):
                args = {a.identifier: "FLOAT" if a.type == "ENUM" else "Item %d" % k for a in all.bl_rna.functions["new"].parameters if not a.is_output}
                all.new(**args)
            for item in all:
                for line in how.split(" ")[3].split("~"):
                    k, _, h = line.split("@")
                    if k != "identifier":
                        change(item, k, h.replace("^", " "))
    except (TypeError, AttributeError, ValueError, RuntimeError, KeyError):
        pass


def shake(s):
    """Another value for a socket."""
    p = s.bl_rna.properties.get("default_value")
    if p is None:
        return
    try:
        if s.type in ("VALUE", "INT", "VECTOR", "RGBA", "ROTATION", "INT_VECTOR"):
            one = lambda: R.randint(0, 4) if p.type == "INT" else R.uniform(0, 1)
            s.default_value = [one() for _ in s.default_value] if p.is_array else one()
        elif s.type == "BOOLEAN":
            s.default_value = R.random() < 0.5
        elif s.type == "STRING":
            s.default_value = "Text %d" % R.randint(0, 99)
        elif s.type == "OBJECT":
            s.default_value = bpy.data.objects["Cube"]
        elif s.type == "MATERIAL":
            s.default_value = bpy.data.materials["Material"]
    except (TypeError, ValueError, AttributeError):
        pass


SMALL = "small" in sys.argv
for kind in () if SMALL else ("GeometryNodeTree", "ShaderNodeTree", "CompositorNodeTree", "TextureNodeTree"):
    t = bpy.data.node_groups.new("All " + kind, kind)
    t.use_fake_user = True
    for k, id in enumerate(TABLE):
        if id == "GeometryNodeViewer":
            continue
        try:
            n = t.nodes.new(id)
        except RuntimeError:
            continue
        n.location = 200 * (k % 20), -300 * (k // 20)
        for name, _, how in TABLE[id]:
            if not how.startswith("menu ") and name in n.bl_rna.properties:
                change(n, name, how)
        for s in [*n.inputs, *n.outputs]:
            shake(s)
        n.select, n.mute, n.hide, n.show_options = (R.random() < 0.5 for _ in range(4))
        n.width = R.randint(100, 300)
        if R.random() < 0.3:
            n.use_custom_color, n.color, n.label = True, [R.random() for _ in range(3)], "Label %d" % k
    free = [n for n in t.nodes if n.outputs and n.inputs]
    for _ in range(200):
        a, b = R.choice(free), R.choice(free)
        i, j = R.choice(list(a.outputs)), R.choice(list(b.inputs))
        if a != b and i.enabled and j.enabled and i.type == j.type:
            t.links.new(i, j).is_muted = R.random() < 0.2
    frame = t.nodes.new("NodeFrame")
    for n in free[:3]:
        n.parent = frame

# Groups with panels, menus and zones, used by a modifier.
g = bpy.data.node_groups.new("Tool", "GeometryNodeTree")
face = g.interface
face.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
face.new_socket("Height", in_out="OUTPUT", socket_type="NodeSocketFloat")
face.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
for name, type, v in (("Amount", "NodeSocketFloat", 0.75), ("Count", "NodeSocketInt", 7), ("Flag", "NodeSocketBool", True), ("Offset", "NodeSocketVector", (1, 2, 3)), ("Tint", "NodeSocketColor", (0.1, 0.2, 0.3, 1)), ("Word", "NodeSocketString", "hello"), ("Turn", "NodeSocketRotation", (0.1, 0.2, 0.3)),
                      ("Thing", "NodeSocketObject", None), ("Stuff", "NodeSocketMaterial", None), ("Percent", "NodeSocketFloat", 25)):
    s = face.new_socket(name, in_out="INPUT", socket_type=type)
    if v is not None:
        s.default_value = v
s.subtype, s.description, s.hide_value = "PERCENTAGE", "Part of it", True
panel = face.new_panel("Panel", default_closed=True)
inner = face.new_panel("Inner")
face.move_to_parent(inner, panel, 0)
face.new_socket("Deep", in_out="INPUT", socket_type="NodeSocketFloat", parent=inner)
menu = face.new_socket("Choice", in_out="INPUT", socket_type="NodeSocketMenu", parent=panel)
gi, go, sw, join = (g.nodes.new(id) for id in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeMenuSwitch", "GeometryNodeJoinGeometry"))
sw.data_type = "GEOMETRY"
sw.enum_items.new("Third")
sw.enum_items[0].name = "First one"
g.links.new(gi.outputs["Choice"], sw.inputs[0])
menu.default_value = "Third"
for k, id in enumerate(("GeometryNodeMeshCube", "GeometryNodeMeshGrid", "GeometryNodeMeshCone")):
    n = g.nodes.new(id)
    g.links.new(n.outputs[0], sw.inputs[k + 1])
    g.links.new(n.outputs[0], join.inputs[0])
g.links.new(sw.outputs[0], join.inputs[0])
a, b = g.nodes.new("GeometryNodeRepeatInput"), g.nodes.new("GeometryNodeRepeatOutput")
a.pair_with_output(b)
b.repeat_items.new("FLOAT", "Sum")
g.links.new(join.outputs[0], a.inputs["Geometry"])
g.links.new(a.outputs["Geometry"], b.inputs["Geometry"])
g.links.new(b.outputs["Geometry"], go.inputs[0])
outer = bpy.data.node_groups.new("Outer", "GeometryNodeTree")
outer.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
use, end = outer.nodes.new("GeometryNodeGroup"), outer.nodes.new("NodeGroupOutput")
use.node_tree = g
use.inputs["Choice"].default_value = "First one"
use.inputs["Amount"].default_value = 0.125
outer.links.new(use.outputs[0], end.inputs[0])
cube = bpy.data.objects["Cube"]
for tree in (g, outer):
    m = cube.modifiers.new(tree.name, "NODES")
    m.node_group = tree
p = cube.modifiers["Tool"].properties.inputs
ids = {i.name: i.identifier for i in g.interface.items_tree if i.item_type == "SOCKET" and i.in_out == "INPUT"}
for name, v in (("Amount", 0.5), ("Count", 3), ("Word", "bye"), ("Offset", (4, 5, 6)), ("Choice", "Third"), ("Thing", bpy.data.objects["Light"])):
    getattr(p, ids[name]).value = v
getattr(p, ids["Percent"]).type = "ATTRIBUTE"
getattr(p, ids["Percent"]).attribute_name = "weights"
out = next(i.identifier for i in g.interface.items_tree if i.item_type == "SOCKET" and i.name == "Height")
getattr(cube.modifiers["Tool"].properties.outputs, out).attribute_name = "height"

# A material, the world and a light.
mat = bpy.data.materials["Material"].node_tree
noise, ramp = mat.nodes.new("ShaderNodeTexNoise"), mat.nodes.new("ShaderNodeValToRGB")
change(ramp, "color_ramp", "ramp")
mat.links.new(noise.outputs[0], ramp.inputs[0])
mat.links.new(ramp.outputs[0], next(n for n in mat.nodes if n.type == "BSDF_PRINCIPLED").inputs[0])
sub = bpy.data.node_groups.new("Shade", "ShaderNodeTree")
sub.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor").default_value = (1, 0.5, 0.25, 1)
sub.nodes.new("NodeGroupOutput")
mat.nodes.new("ShaderNodeGroup").node_tree = sub
world = bpy.context.scene.world.node_tree
world.nodes.new("ShaderNodeTexSky")
bpy.data.lights["Light"].node_tree.nodes.new("ShaderNodeBlackbody") if bpy.data.lights["Light"].node_tree else None

# The compositor.
glow = bpy.data.node_groups.new("Glow", "CompositorNodeTree")
glow.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
glow.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
glow.nodes.new("CompositorNodeGlare")
e = bpy.context.scene.compositor_effects.new("Glow it")
e.node_group = glow
e.enable_for_preview = False
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sys.argv[-1]), compress=SMALL)
