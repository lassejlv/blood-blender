# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds scenes, renders each with Blender's EEVEE, and writes what `eevee` needs to draw the same.

    ~/blender/blender --background --gpu-backend vulkan --python pkg/eevee/tools/scene.py -- OUT [NAME ..]

OUT/NAME.json is the scene, OUT/NAME.ref.f32 Blender's picture: linear RGBA from the top left. With
the one name `fixtures`, writes the small files that renderer_tests.blood reads into OUT instead, and with
`parity` the scenes of parity.json.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).parents[2] / "shade/tests/ref"))
from dump_graph import dump  # noqa: E402

PRINCIPLED = {
    "plain": {},
    "gold": {"Base Color": (1.0, 0.62, 0.2, 1), "Metallic": 1.0, "Roughness": 0.25},
    "mirror": {"Base Color": (0.9, 0.9, 0.95, 1), "Metallic": 1.0, "Roughness": 0.02},
    "gloss": {"Base Color": (0.05, 0.2, 0.7, 1), "Roughness": 0.1},
    "coat": {"Base Color": (0.6, 0.02, 0.03, 1), "Roughness": 0.6, "Coat Weight": 1.0, "Coat Roughness": 0.05, "Coat Tint": (1, 0.8, 0.6, 1)},
    "sheen": {"Base Color": (0.1, 0.25, 0.1, 1), "Roughness": 0.9, "Sheen Weight": 1.0, "Sheen Tint": (0.8, 1, 0.7, 1)},
    "glow": {"Base Color": (0.1, 0.1, 0.1, 1), "Emission Color": (0.2, 0.9, 1, 1), "Emission Strength": 1.5},
    "clay": {"Base Color": (0.7, 0.4, 0.25, 1), "Roughness": 1.0, "Specular IOR Level": 0.1},
}


def reset(world=(0.05, 0.05, 0.05), strength=1.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x, s.render.resolution_y = 480, 270
    s.eevee.taa_render_samples = 32
    s.eevee.use_shadows = False
    s.eevee.use_raytracing = False
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("World")
    s.world.use_nodes = True
    back = next(n for n in s.world.node_tree.nodes if n.bl_idname == "ShaderNodeBackground")
    back.inputs[0].default_value = (*world, 1)
    back.inputs[1].default_value = strength
    return s


def material(name, values):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    node = next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    for k, v in values.items():
        node.inputs[k].default_value = v
    return m


def lamp(kind, energy, at, to=(0, 0, 0), color=(1, 1, 1), **more):
    data = bpy.data.lights.new(kind, kind)
    data.energy, data.color = energy, color
    for k, v in more.items():
        setattr(data, k, v)
    o = bpy.data.objects.new(kind, data)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


def camera(at, to, lens=50):
    data = bpy.data.cameras.new("Camera")
    data.lens = lens
    o = bpy.data.objects.new("Camera", data)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o


def small(lit):
    """A few balls that share one mesh, for the tests."""
    s = reset((0.05, 0.06, 0.08) if lit else (0.35, 0.5, 0.8))
    s.render.resolution_x, s.render.resolution_y = 160, 90
    s.eevee.taa_render_samples = 16
    bpy.ops.mesh.primitive_plane_add(size=40)
    bpy.context.object.data.materials.append(material("floor", {"Base Color": (0.3, 0.3, 0.32, 1), "Roughness": 0.5}))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.6, location=(-1.95, 0, 0.6))
    bpy.ops.object.shade_smooth()
    first = bpy.context.object
    first.data.materials.append(None)
    for i, name in enumerate(["gold", "gloss", "coat", "sheen"]):
        o = first if i == 0 else first.copy()
        if i:
            bpy.context.collection.objects.link(o)
        o.location.x = -1.95 + 1.3 * i
        o.material_slots[0].link = "OBJECT"
        o.material_slots[0].material = material(name, PRINCIPLED[name])
    camera((0, -5, 2.2), (0, 0, 0.5))
    if lit:
        lamp("SUN", 1, (3, -2, 5), angle=0.1)
        lamp("POINT", 80, (-2, -2.5, 2.5), shadow_soft_size=0.3, color=(1, 0.8, 0.6))
        lamp("SPOT", 200, (3, -3, 4), (0.5, 0, 0), shadow_soft_size=0.1, spot_size=0.7, spot_blend=0.4, color=(0.6, 0.8, 1))
        lamp("AREA", 60, (-1, -3, 3), (0, 0.5, 0.5), shape="RECTANGLE", size=2, size_y=0.6)


def some_nodes():
    """A few of the tiles below, small, for the tests."""
    tiles([
        node("ShaderNodeTexNoise", out=1, Distortion=0.4, Detail=2.5), node("ShaderNodeTexNoise", {"noise_type": "RIDGED_MULTIFRACTAL", "noise_dimensions": "4D"}, W=1.3),
        node("ShaderNodeTexWhiteNoise", {}, [], out=1, Vector=(0.3, 0.6, 0.2)), node("ShaderNodeTexBrick", Scale=3), node("ShaderNodeTexMagic", {"turbulence_depth": 5}),
        node("ShaderNodeTexWave", Distortion=2), node("ShaderNodeMath", {"operation": "PINGPONG"}, ["Value"], Value_001=0.3),
        node("ShaderNodeVectorMath", {"operation": "CROSS_PRODUCT"}, ["Vector"], Vector_001=(0.4, 0.7, 0.3)),
        node("ShaderNodeMix", {"data_type": "RGBA", "blend_type": "HUE"}, ["A_Color"], Factor_Float=0.7, B_Color=(0.3, 0.6, 0.8, 1)),
        node("ShaderNodeMapping", {}, ["Vector"], Rotation=(0.3, 0.5, 0.7), Scale=(1, 1.5, 0.7)), ramp("LINEAR"), curves])()
    s = bpy.context.scene
    s.render.resolution_x = s.render.resolution_y = 160
    s.eevee.taa_render_samples = 8


def fixture(out, name, step=5):
    if name == "nodes":
        some_nodes()
    elif name == "veil":
        veil()
        s = bpy.context.scene
        s.render.resolution_x, s.render.resolution_y = 160, 90
        s.eevee.taa_render_samples = 64
    elif name in ("images", "relief", "cells"):
        {"images": images, "relief": relief, "cells": cells}[name](True)
        s = bpy.context.scene
        s.render.resolution_x = s.render.resolution_y = 160
        s.eevee.taa_render_samples = 8
    else:
        small(name != "world")
        bpy.context.scene.eevee.use_shadows = name == "shadows"
    bpy.context.view_layer.update()
    export(out / f"{name}.json")
    render(out / name)
    s = bpy.context.scene
    w, h = s.render.resolution_x, s.render.resolution_y
    raw = out / f"{name}.ref.f32"
    px = np.fromfile(raw, "<f4").reshape(h, w, 4)[::step, ::step, :3]
    raw.unlink()
    path = out / f"{name}.json"
    short = [float(f"{x:.5g}") for x in px.ravel().tolist()]
    path.write_text(json.dumps({"scene": path.read_text(), "width": w, "height": h, "step": step, "linear": short}, separators=(",", ":")) + "\n")


def balls(names):
    bpy.ops.mesh.primitive_plane_add(size=40)
    bpy.context.object.data.materials.append(material("floor", {"Base Color": (0.3, 0.3, 0.32, 1), "Roughness": 0.5}))
    for i, name in enumerate(names):
        x, y = (i % 4 - 1.5) * 1.3, (i // 4) * 1.5
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.55, location=(x, y, 0.55))
        bpy.ops.object.shade_smooth()
        bpy.context.object.data.materials.append(material(name, PRINCIPLED[name]))


def shelf(kind, shadows=False):
    def build():
        s = reset((0.05, 0.06, 0.08))
        s.eevee.use_shadows = shadows
        balls(list(PRINCIPLED))
        camera((0, -6.5, 3.2), (0, 0.5, 0.4))
        if kind in ("sun", "all"):
            lamp("SUN", 2, (3, -2, 5), angle=0.1)
        if kind in ("point", "all"):
            lamp("POINT", 120, (-2, -2.5, 2.5), shadow_soft_size=0.3, color=(1, 0.8, 0.6))
        if kind in ("spot", "all"):
            lamp("SPOT", 300, (3, -3, 4), (0.5, 0, 0), shadow_soft_size=0.1, spot_size=0.7, spot_blend=0.4, color=(0.6, 0.8, 1))
        if kind in ("area", "all"):
            lamp("AREA", 100, (-1, -3, 3), (0, 0.5, 0.5), shape="RECTANGLE", size=2, size_y=0.6)
        if kind == "disk":
            lamp("AREA", 100, (1, -3, 3), (0, 0.5, 0.5), shape="ELLIPSE", size=1.6, size_y=0.8)
    return build


def ortho():
    """The sun has other maps when the camera is orthographic."""
    shelf("sun", True)()
    c = bpy.context.scene.camera.data
    c.type, c.ortho_scale = "ORTHO", 7


def veil():
    """See-through things: one half there, one tinted, one with holes, one solid."""
    s = reset((0.05, 0.06, 0.08))
    s.eevee.use_shadows = True
    bpy.ops.mesh.primitive_plane_add(size=40)
    bpy.context.object.data.materials.append(material("floor", {"Base Color": (0.5, 0.5, 0.5, 1)}))
    for i in range(4):
        m = material(f"veil {i}", {"Base Color": (0.8, 0.3, 0.1, 1), "Alpha": 0.4 if i == 0 else 1})
        t = m.node_tree
        if i in (1, 2):
            clear, mix = t.nodes.new("ShaderNodeBsdfTransparent"), t.nodes.new("ShaderNodeMixShader")
            clear.inputs[0].default_value = (0.3, 0.6, 0.9, 1) if i == 1 else (1, 1, 1, 1)
            p = next(n for n in t.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
            t.links.new(p.outputs[0], mix.inputs[1])
            t.links.new(clear.outputs[0], mix.inputs[2])
            t.links.new(mix.outputs[0], next(n for n in t.nodes if n.bl_idname == "ShaderNodeOutputMaterial").inputs[0])
            if i == 2:
                t.links.new(node("ShaderNodeTexChecker", out=1, Scale=5)(t), mix.inputs[0])
        bpy.ops.mesh.primitive_cube_add(size=0.9, location=(1.5 * i - 2.25, 0, 0.8), rotation=(0, 0, 0.4))
        bpy.context.object.data.materials.append(m)
    camera((0, -6.5, 3.2), (0, 0.5, 0.4))
    lamp("SUN", 2, (3, -2, 5), angle=0.1)
    lamp("POINT", 120, (-2, -2.5, 2.5), shadow_soft_size=0.3, color=(1, 0.8, 0.6))


def street():
    """Things near and far, and a wide spot, which needs five maps."""
    s = reset((0.05, 0.06, 0.08))
    s.eevee.use_shadows = True
    grey = material("grey", {"Base Color": (0.5, 0.5, 0.5, 1)})
    bpy.ops.mesh.primitive_plane_add(size=300)
    bpy.context.object.data.materials.append(grey)
    for i in range(12):
        for x in (-3, 3):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, i * 8, 1.5), scale=(0.4, 0.4, 3), rotation=(0, 0, 0.3 * i))
            bpy.context.object.data.materials.append(grey)
    camera((0.5, -5, 1.7), (0, 12, 1.2), 30)
    lamp("SUN", 2, (4, -2, 3), angle=0.02)
    lamp("SPOT", 300, (0, 2, 3.5), (0, 3, 0), shadow_soft_size=0.05, spot_size=2.4, color=(1, 0.7, 0.4))


def world():
    reset((0.35, 0.5, 0.8), 1.0)
    balls(list(PRINCIPLED))
    camera((0, -6.5, 3.2), (0, 0.5, 0.4))


def tiles(kinds, segments=48):
    """One lit tile for each kind of node, so that a wrong one is easy to find."""
    def build():
        s = reset((0, 0, 0))
        s.render.resolution_x = s.render.resolution_y = 400
        s.eevee.taa_render_samples = 16
        side = math.ceil(math.sqrt(len(kinds)))
        for i, make in enumerate(kinds):
            m = bpy.data.materials.new(f"tile {i}")
            m.use_nodes = True
            t = m.node_tree
            t.nodes.clear()
            out, light = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeEmission")
            t.links.new(light.outputs[0], out.inputs[0])
            t.links.new(make(t), light.inputs[0])
            bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=segments // 2, radius=0.47, location=(i % side - side / 2 + 0.5, 0, side / 2 - 0.5 - i // side), rotation=(0.3, 0.2, 0.5))
            bpy.ops.object.shade_smooth()
            bpy.context.object.data.materials.append(m)
        camera((0, -20, 0), (0, 0, 0))
        s.camera.data.type = "ORTHO"
        s.camera.data.ortho_scale = side
    return build


def node(kind, options=(), into=None, out=0, **values):
    """A node that reads generated coordinates; `into` makes that a colour or number input instead."""
    def make(t):
        n = t.nodes.new(kind)
        for k, v in dict(options).items():
            setattr(n, k, v)
        for s in n.inputs:
            k = s.identifier.replace(" ", "_")
            if k in values:
                s.default_value = values[k]
        co = t.nodes.new("ShaderNodeTexCoord")
        sep = t.nodes.new("ShaderNodeSeparateXYZ")
        t.links.new(co.outputs["Generated"], sep.inputs[0])
        for k in into or []:
            s = next(x for x in n.inputs if x.identifier == k)
            t.links.new(sep.outputs[into.index(k) % 3] if s.type == "VALUE" else co.outputs["Generated"], s)
        return next(x for x in n.outputs if x.enabled) if out == 0 else n.outputs[out]
    return make


def ramp(mode):
    def make(t):
        n = t.nodes.new("ShaderNodeValToRGB")
        n.color_ramp.interpolation = mode
        n.color_ramp.elements.new(0.4).color = (1, 0.2, 0.1, 1)
        g = t.nodes.new("ShaderNodeTexGradient")
        t.links.new(g.outputs[1], n.inputs[0])
        return n.outputs[0]
    return make


def curves(t):
    n = t.nodes.new("ShaderNodeRGBCurve")
    n.mapping.curves[0].points.new(0.3, 0.7)
    n.mapping.curves[3].points.new(0.6, 0.3)
    n.mapping.update()
    t.links.new(t.nodes.new("ShaderNodeTexCoord").outputs["Generated"], n.inputs[1])
    return n.outputs[0]


def items(kind, prop):
    n = bpy.data.materials.new("x")
    n.use_nodes = True
    return [i.identifier for i in n.node_tree.nodes.new(kind).bl_rna.properties[prop].enum_items]


NOISE = [("FBM", 1), ("FBM", 2), ("FBM", 3), ("FBM", 4), ("MULTIFRACTAL", 3), ("RIDGED_MULTIFRACTAL", 3), ("HYBRID_MULTIFRACTAL", 3), ("HETERO_TERRAIN", 3), ("HETERO_TERRAIN", 2)]


def textures():
    made = [node("ShaderNodeTexNoise", {"noise_type": k, "noise_dimensions": f"{d}D"}, out=1, W=1.3, Distortion=0.4, Detail=2.5, Gain=1.4) for k, d in NOISE]
    made.append(node("ShaderNodeTexNoise", {"normalize": False}, Detail=4))
    made += [node("ShaderNodeTexWhiteNoise", {"noise_dimensions": f"{d}D"}, [], out=1, Vector=(0.3, 0.6, 0.2), W=0.7) for d in (1, 2, 3, 4)]
    made += [node("ShaderNodeTexGradient", {"gradient_type": k}) for k in items("ShaderNodeTexGradient", "gradient_type")]
    made += [node("ShaderNodeTexChecker", Scale=6), node("ShaderNodeTexMagic", {"turbulence_depth": 5}), node("ShaderNodeTexMagic", {"turbulence_depth": 10}, Distortion=1.7)]
    made += [node("ShaderNodeTexWave", {"wave_type": a, "wave_profile": c, ("rings" if a == "RINGS" else "bands") + "_direction": b}, Scale=1.5, Distortion=2)
             for a, b, c in (("BANDS", "X", "SIN"), ("BANDS", "DIAGONAL", "SAW"), ("RINGS", "Z", "TRI"), ("RINGS", "SPHERICAL", "SIN"))]
    made += [node("ShaderNodeTexBrick", Scale=3), node("ShaderNodeTexBrick", {"offset": 0.3, "offset_frequency": 3, "squash": 1.5}, Scale=3, Mortar_Smooth=0.4, Bias=0.2)]
    made += [ramp(k) for k in ("LINEAR", "CONSTANT", "EASE")] + [curves]
    tiles(made)()


def maths():
    made = [node("ShaderNodeMath", {"operation": k, "use_clamp": i % 7 == 3}, ["Value", "Value_001"], Value_002=0.4) for i, k in enumerate(items("ShaderNodeMath", "operation"))]
    made += [node("ShaderNodeVectorMath", {"operation": k}, ["Vector"], Vector_001=(0.4, 0.7, 0.3), Vector_002=(0.1, 0.2, 0.3), Scale=0.8) for k in items("ShaderNodeVectorMath", "operation")]
    tiles(made)()


def colors():
    made = [node("ShaderNodeMix", {"data_type": "RGBA", "blend_type": k}, ["A_Color"], Factor_Float=0.7, B_Color=(0.3, 0.6, 0.8, 1)) for k in items("ShaderNodeMix", "blend_type")]
    made += [node("ShaderNodeMix", {"data_type": k}, ["A_Float" if k == "FLOAT" else "A_Vector"], Factor_Float=0.3, B_Float=0.9, B_Vector=(0.9, 0.1, 0.5)) for k in ("FLOAT", "VECTOR")]
    made += [node("ShaderNodeMapRange", {"interpolation_type": k}, ["Value"], From_Min=0.2, From_Max=0.8, To_Min=0.1, To_Max=1, Steps=4) for k in items("ShaderNodeMapRange", "interpolation_type")]
    made += [node("ShaderNodeSeparateColor", {"mode": k}, ["Color"], out=1) for k in ("RGB", "HSV", "HSL")]
    made += [node("ShaderNodeCombineColor", {"mode": k}, ["Red", "Green", "Blue"]) for k in ("RGB", "HSV", "HSL")]
    made += [node("ShaderNodeHueSaturation", {}, ["Color"], Hue=0.7, Saturation=1.4), node("ShaderNodeInvert", {}, ["Color"], Fac=0.8), node("ShaderNodeGamma", {}, ["Color"], Gamma=2.2)]
    made += [node("ShaderNodeBrightContrast", {}, ["Color"], Bright=0.1, Contrast=0.5), node("ShaderNodeRGBToBW", {}, ["Color"]), node("ShaderNodeClamp", {}, ["Value"], Min=0.3, Max=0.6)]
    made += [node("ShaderNodeMapping", {"vector_type": k}, ["Vector"], Location=(0.1, 0.2, 0), Rotation=(0.3, 0.5, 0.7), Scale=(1, 1.5, 0.7)) for k in items("ShaderNodeMapping", "vector_type")]
    made += [node("ShaderNodeTexCoord", out=i) for i in (1, 3, 4, 5, 6)]
    made += [node("ShaderNodeFresnel", {}, IOR=1.3), node("ShaderNodeLayerWeight", out=1, Blend=0.3), node("ShaderNodeCameraData", out=0)]
    tiles(made)()


SCENES = {"textures": textures, "maths": maths, "colors": colors, "sun": shelf("sun"), "point": shelf("point"), "spot": shelf("spot"), "area": shelf("area"), "disk": shelf("disk"), "world": world, "all": shelf("all")}
SCENES.update({f"{k}_shadows": shelf(k, True) for k in ("sun", "point", "spot", "area", "disk", "all")}, ortho_shadows=ortho, street_shadows=street, veil_shadows=veil)


def picture(name, w, h, alpha=False, floats=False):
    """Coloured squares with a gradient over them, so that every way of reading it shows."""
    y, x = np.mgrid[0:h, 0:w]
    px = np.ones((h, w, 4), np.float32)
    px[..., 0] = x / (w - 1)
    px[..., 1] = y / (h - 1)
    px[..., 2] = ((x * 8 // w + y * 8 // h) % 2) * 0.8 + 0.1
    if alpha:
        px[..., 3] = np.clip(1.4 - 2.4 * np.hypot(x / w - 0.5, y / h - 0.5), 0, 1)
    if floats:
        px[..., :3] *= 1.5
    im = bpy.data.images.new(name, w, h, alpha=True, float_buffer=floats)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def image(im, co="UV", out=0, kind="ShaderNodeTexImage", scale=1.0, **options):
    def make(t):
        n = t.nodes.new(kind)
        n.image = im()
        for k, v in options.items():
            setattr(n, k, v)
        if co:
            m = t.nodes.new("ShaderNodeMapping")
            m.inputs["Scale"].default_value = (scale,) * 3
            t.links.new(t.nodes.new("ShaderNodeTexCoord").outputs[co], m.inputs[0])
            t.links.new(m.outputs[0], n.inputs[0])
        return n.outputs[out]
    return make


def named(kind, prop, name, out=0):
    def make(t):
        n = t.nodes.new(kind)
        setattr(n, prop, name)
        return n.outputs[out]
    return make


def named_layers():
    """A second UV map and a colour attribute on every mesh."""
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            m = o.data
            uv = m.uv_layers.new(name="Second")
            uv.data.foreach_set("uv", [x for c in m.loops for x in (m.vertices[c.vertex_index].co.z + 0.5, m.vertices[c.vertex_index].co.x + 0.5)])
            paint = m.color_attributes.new("Paint", "FLOAT_COLOR", "CORNER")
            paint.data.foreach_set("color", [x for c in m.loops for x in (*(0.5 + v for v in m.vertices[c.vertex_index].co), 1)])


def images(small=False):
    def get(name, *how, **more):
        return lambda: bpy.data.images.get(name) or picture(name, *how, **more)
    plain, clear, bright, large = get("plain", 32, 32), get("clear", 40, 24, alpha=True), get("bright", 16, 16, floats=True), get("large", 64 if small else 512, 32 if small else 256)
    made = [image(plain, co=None), image(plain, scale=3, extension="EXTEND"), image(plain, scale=3, extension="CLIP"), image(plain, scale=3, extension="MIRROR")]
    made += [image(plain, interpolation=k) for k in ("Closest", "Cubic", "Smart")] + [image(plain, scale=2, extension="CLIP", interpolation="Closest")]
    made += [image(clear), image(clear, out=1), image(bright), image(large, scale=6)]
    made += [image(plain, "Generated", projection="BOX", projection_blend=b) for b in (0, 0.4)] + [image(plain, "Generated", projection=p) for p in ("SPHERE", "TUBE")]
    made += [image(large, "Generated", kind="ShaderNodeTexEnvironment", projection=p) for p in ("EQUIRECTANGULAR", "MIRROR_BALL")]
    made += [named("ShaderNodeUVMap", "uv_map", "Second"), named("ShaderNodeAttribute", "attribute_name", "Paint"), named("ShaderNodeAttribute", "attribute_name", "Paint", 2)]

    if small:
        made = [made[i] for i in (0, 2, 3, 4, 5, 8, 9, 10, 13, 14, 15, 16, 17, 18, 19)]

    def build():
        tiles(made, 12 if small else 48)()
        named_layers()
    build()


def relief(small=False):
    """Bump, normal maps and tangents, on Principled under a sun so that a wrong direction shows."""
    def data():
        im = bpy.data.images.get("bumps") or picture("bumps", 32, 32)
        im.colorspace_settings.name = "Non-Color"
        return im

    def bump(height, invert=False, **values):
        def make(t):
            n = t.nodes.new("ShaderNodeBump")
            n.invert = invert
            for k, v in values.items():
                n.inputs[k].default_value = v
            t.links.new(height(t), n.inputs["Height"])
            return n.outputs[0]
        return make

    def normals(space="TANGENT", strength=1.0, **options):
        def make(t):
            n = t.nodes.new("ShaderNodeNormalMap")
            n.space = space
            n.inputs["Strength"].default_value = strength
            for k, v in options.items():
                setattr(n, k, v)
            t.links.new(image(data, co=None)(t), n.inputs["Color"])
            return n.outputs[0]
        return make

    noise = node("ShaderNodeTexNoise", Scale=5, Detail=2)
    made = [bump(noise, Distance=0.3), bump(noise, True, Distance=0.3, Strength=0.4), bump(image(data, co=None), Distance=0.1), bump(node("ShaderNodeTexWave", Scale=3), Distance=0.05)]
    made += [normals(), normals(strength=0.4), normals(convention="DIRECTX"), normals(uv_map="Second"), normals("OBJECT", 0.5), normals("WORLD", 0.5), normals("BLENDER_OBJECT", 0.5)]
    made += [node("ShaderNodeTangent", {"direction_type": "RADIAL", "axis": a}, []) for a in "XYZ"] + [node("ShaderNodeTangent", {"direction_type": "UV_MAP"}, [])]
    made += [named("ShaderNodeVertexColor", "layer_name", "Paint")]
    tiles(made, 16 if small else 48)()
    lamp("SUN", 3, (3, -4, 5), angle=0.1)
    for i in range(11):
        t = bpy.data.materials[f"tile {i}"].node_tree
        out, light = (next(n for n in t.nodes if n.bl_idname == k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeEmission"))
        p = t.nodes.new("ShaderNodeBsdfPrincipled")
        p.inputs["Roughness"].default_value = 0.4
        t.links.new(light.inputs[0].links[0].from_socket, p.inputs["Normal"])
        t.links.new(p.outputs[0], out.inputs[0])
        t.nodes.remove(light)
    named_layers()


def cells(small=False):
    """Voronoi in all its ways, turned and moved vectors, and colours of heat and light."""
    v = lambda options=(), out=0, into=None, **more: node("ShaderNodeTexVoronoi", options, into, out=out, **{"Scale": 4, "W": 1.3, **more})
    made = [v({"voronoi_dimensions": f"{d}D", "feature": f}, 4 if f == "N_SPHERE_RADIUS" else 0, ["W"] if d == 1 else None) for d in (1, 2, 3, 4) for f in items("ShaderNodeTexVoronoi", "feature")]
    made += [v({"voronoi_dimensions": f"{d}D"}, 1) for d in (2, 3, 4)] + [v({"feature": f}, 2) for f in ("F1", "F2", "SMOOTH_F1")] + [v({"voronoi_dimensions": "4D"}, 3)]
    made += [v({"distance": m, "feature": f}, Exponent=0.7) for m in ("MANHATTAN", "CHEBYCHEV", "MINKOWSKI") for f in ("F1", "F2")]
    made += [v({"feature": f, "normalize": n}, Detail=2.4, Roughness=0.6, Lacunarity=2.2, Randomness=0.8) for f in ("F1", "SMOOTH_F1", "DISTANCE_TO_EDGE") for n in (False, True)]
    made += [node("ShaderNodeVectorRotate", {"rotation_type": k, "invert": k == "Z_AXIS"}, ["Vector"], Center=(0.5, 0.4, 0.3), Axis=(1, 2, 0.5), Angle=0.8, Rotation=(0.3, 0.6, 0.9)) for k in items("ShaderNodeVectorRotate", "rotation_type")]
    made += [node("ShaderNodeVectorTransform", {"vector_type": k, "convert_from": a, "convert_to": b}, ["Vector"]) for k in ("POINT", "VECTOR", "NORMAL") for a, b in (("WORLD", "OBJECT"), ("OBJECT", "CAMERA"), ("CAMERA", "WORLD"))]

    def scaled(kind, low, high):
        def make(t):
            m, g, n = t.nodes.new("ShaderNodeMapRange"), t.nodes.new("ShaderNodeTexGradient"), t.nodes.new(kind)
            m.inputs["To Min"].default_value, m.inputs["To Max"].default_value = low, high
            t.links.new(g.outputs[1], m.inputs[0])
            t.links.new(m.outputs[0], n.inputs[0])
            return n.outputs[0]
        return make

    made += [scaled("ShaderNodeBlackbody", 700, 12500), scaled("ShaderNodeWavelength", 370, 790), node("ShaderNodeLightPath", {}, []), node("ShaderNodeLightPath", {}, [], out=1)]
    if small:
        made = [made[i] for i in (0, 2, 3, 6, 8, 9, 10, 13, 14, 17, 20, 26, 28, 32, 34, 35, 38, 42, 45, 48, 49, 50)]
    tiles(made, 16 if small else 48)()


def paths():
    """A world that is one colour for the camera, another for diffuse light and a third for reflections."""
    s = reset()
    balls(["plain", "gold", "mirror", "gloss"])
    camera((0, -5, 2.2), (0, 0, 0.5))
    t = s.world.node_tree
    ray, one, two = t.nodes.new("ShaderNodeLightPath"), t.nodes.new("ShaderNodeMix"), t.nodes.new("ShaderNodeMix")
    for n in (one, two):
        n.data_type = "RGBA"
    socket = lambda n, k: next(x for x in n.inputs if x.identifier == k)
    socket(one, "A_Color").default_value, socket(one, "B_Color").default_value = (0.1, 0.5, 1, 1), (1, 0.4, 0.1, 1)
    socket(two, "B_Color").default_value = (0.2, 0.8, 0.2, 1)
    t.links.new(ray.outputs["Is Glossy Ray"], socket(one, "Factor_Float"))
    t.links.new(ray.outputs["Is Camera Ray"], socket(two, "Factor_Float"))
    t.links.new(next(x for x in one.outputs if x.enabled), socket(two, "A_Color"))
    t.links.new(next(x for x in two.outputs if x.enabled), next(x for x in t.nodes if x.bl_idname == "ShaderNodeBackground").inputs[0])


def sky():
    """Light from a picture around everything."""
    s = reset()
    balls(["plain", "gold", "mirror", "gloss"])
    camera((0, -5, 2.2), (0, 0, 0.5))
    t = s.world.node_tree
    n = t.nodes.new("ShaderNodeTexEnvironment")
    n.image = picture("sky", 256, 128, floats=True)
    t.links.new(n.outputs[0], next(x for x in t.nodes if x.bl_idname == "ShaderNodeBackground").inputs[0])


SCENES.update(images=images, sky=sky, relief=relief, cells=cells, paths=paths)


def rows(m):
    return [x for r in Matrix(m) for x in r]


def graph_of(tree):
    """`dump` leaves out what a node points to."""
    text = dump(tree)
    return text.rstrip("\n") + "\n" + "".join(f"option\t{n.name}\timage\t{n.image.name}\n" for n in tree.nodes if getattr(n, "image", None))


def export_image(im):
    px = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(px)
    space = im.colorspace_settings.name
    out = {"name": im.name, "width": im.size[0], "height": im.size[1], "srgb": space == "sRGB", "data": space == "Non-Color", "alpha": im.alpha_mode}
    if im.is_float:
        return {**out, "floats": [float(f"{x:.6g}") for x in px.tolist()]}
    return {**out, "bytes": np.rint(px * 255).astype(int).tolist()}


def export(path):
    s = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    materials, places, meshes, objects, lamps = {}, {}, [], [], []
    for o in s.objects:
        if o.type == "MESH":
            m = o.evaluated_get(graph).data
            for slot in o.material_slots:
                materials.setdefault(slot.material.name, (len(materials), graph_of(slot.material.node_tree)))
            if o.data.name not in places:
                places[o.data.name] = len(meshes)
                meshes.append({
                    "positions": [float(f"{x:.7g}") for v in m.vertices for x in v.co], "face_offsets": [p.loop_start for p in m.polygons] + [len(m.loops)],
                    "corner_verts": [c.vertex_index for c in m.loops], "smooth": [p.use_smooth for p in m.polygons], "materials": [p.material_index for p in m.polygons],
                    "layers": [{"name": l.name, "values": [float(f"{x:.6g}") for d in l.data for x in (*d.uv, 0, 1)]} for l in m.uv_layers]
                    + [{"name": l.name, "values": [float(f"{x:.6g}") for d in l.data for x in d.color]} for l in m.color_attributes if l.domain == "CORNER"],
                    "uv": next((l.name for l in m.uv_layers if l.active_render), "")})
            objects.append({"mesh": places[o.data.name], "matrix": rows(o.matrix_world), "color": list(o.color), "index": o.pass_index,
                            "materials": [materials[x.material.name][0] for x in o.material_slots]})
        elif o.type == "LIGHT":
            d = o.data
            area = d.type == "AREA"
            square = area and d.shape in ("SQUARE", "DISK")
            lamps.append({
                "shape": d.shape if area else d.type, "matrix": rows(o.matrix_world), "color": list(d.color), "power": d.energy * 2 ** d.exposure,
                "radius": 0 if area or d.type == "SUN" else d.shadow_soft_size, "soft_falloff": getattr(d, "use_soft_falloff", False), "angle": getattr(d, "angle", 0),
                "size": [d.size, d.size if square else d.size_y] if area else [0, 0], "spot_size": getattr(d, "spot_size", 0), "spot_blend": getattr(d, "spot_blend", 0),
                "factors": [d.diffuse_factor, d.specular_factor, d.transmission_factor, d.volume_factor],
                "reach": d.cutoff_distance if d.use_custom_distance else 0, "unnormalized": not d.normalize, "shadow": d.use_shadow, "shadow_filter": d.shadow_filter_radius})
    c = s.camera
    path.write_text(json.dumps({
        "width": s.render.resolution_x, "height": s.render.resolution_y, "samples": s.eevee.taa_render_samples, "filter": s.render.filter_size,
        "transparent": s.render.film_transparent, "clamp_indirect": s.eevee.clamp_surface_indirect, "light_threshold": s.eevee.light_threshold,
        "camera": {"matrix": rows(c.matrix_world), "lens": c.data.lens, "sensor": c.data.sensor_width, "ortho": c.data.type == "ORTHO", "ortho_scale": c.data.ortho_scale,
                   "near": c.data.clip_start, "far": c.data.clip_end},
        "meshes": meshes, "objects": objects, "lamps": lamps, "materials": [t for _, t in materials.values()], "names": list(materials), "world": graph_of(s.world.node_tree),
        "sun_threshold": s.world.sun_threshold,
        "images": [export_image(i) for i in bpy.data.images if i.users and i.type == "IMAGE"], "shadows": s.eevee.use_shadows, "shadow_rays": s.eevee.shadow_ray_count, "shadow_steps": s.eevee.shadow_step_count,
        **({"lens": lens_of(c.data)} if c.data.dof.use_dof else {})}))


def lens_of(camera):
    d, e = camera.dof, bpy.context.scene.eevee
    return {"fstop": d.aperture_fstop, "focus": d.focus_distance, "blades": d.aperture_blades, "rotation": d.aperture_rotation, "ratio": d.aperture_ratio,
            "jittered": e.use_bokeh_jittered, "overblur": e.bokeh_overblur / 100, "blur": e.bokeh_max_size}


def render(path):
    s = bpy.context.scene
    s.render.image_settings.file_format = "OPEN_EXR"
    s.render.image_settings.color_depth = "32"
    s.render.filepath = str(path.with_suffix(".exr"))
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(s.render.filepath)
    px = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(px)
    px.reshape(s.render.resolution_y, -1)[::-1].astype("<f4").tofile(path.with_suffix(".ref.f32"))
    path.with_suffix(".exr").unlink()


def lit():
    """What the checks of settings look at: four balls, all kinds of lamps, and shadows."""
    small(True)
    s = bpy.context.scene
    s.eevee.use_shadows = True
    s.eevee.taa_render_samples = 64


def lens(jittered=False):
    """The same with the camera's focus on the nearest ball. Blender's blur of the finished picture is off."""
    lit()
    s = bpy.context.scene
    d = s.camera.data.dof
    d.use_dof, d.aperture_fstop, d.focus_distance = True, 0.05, 6.0
    d.aperture_blades, d.aperture_rotation, d.aperture_ratio = 5, 0.4, 1.5
    s.eevee.bokeh_max_size, s.eevee.bokeh_overblur, s.eevee.use_bokeh_jittered = 0.0, 0.0, jittered


def lens_moved():
    lens(True)


PARITY = {"lit": lit, "lens": lens, "lens_moved": lens_moved}


if __name__ == "__main__":
    out, *names = sys.argv[sys.argv.index("--") + 1:]
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if names == ["fixtures"]:
        fixture(out, "lamps")
        fixture(out, "world")
        fixture(out, "nodes")
        fixture(out, "shadows")
        fixture(out, "veil")
        fixture(out, "images")
        fixture(out, "relief")
        fixture(out, "cells")
        names = [None]
    if names == ["parity"]:
        for name, build in PARITY.items():
            build()
            bpy.context.view_layer.update()
            export(out / f"{name}.json")
        names = [None]
    for name in names or SCENES:
        if not name:
            continue
        SCENES[name]()
        bpy.context.view_layer.update()
        export(out / f"{name}.json")
        bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))
        render(out / name)
