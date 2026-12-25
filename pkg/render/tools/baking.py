# SPDX-License-Identifier: GPL-3.0-or-later
"""Bake a mesh given by the case, from itself or from other objects, to a picture or vertex colors."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document


def build(name, spec):
    m = bpy.data.meshes.new(name)
    m.from_pydata(spec["verts"], [], spec["faces"])
    if "uv" in spec:
        m.uv_layers.new(name="UVMap").data.foreach_set("uv", [x for p in spec["uv"] for x in p])
    for i, f in enumerate(m.polygons):
        f.use_smooth = spec.get("smooth", False)
        f.material_index = spec.get("slots", [0] * len(m.polygons))[i]
    for i, color in enumerate(spec["colors"]):
        mat = document.x.diffuse(color)
        mat.name = f"{name}{i}"
        m.materials.append(mat)
    if "paint" in spec:
        kind, domain = spec["paint"]
        m.color_attributes.new("Paint", kind, domain)
        m.color_attributes.active_color = m.color_attributes["Paint"]
    m.update()
    ob = bpy.data.objects.new(name, m)
    ob.location = spec.get("at", (0, 0, 0))
    ob.scale = spec.get("scale", (1, 1, 1))
    ob.rotation_euler = spec.get("turn", (0, 0, 0))
    bpy.context.scene.collection.objects.link(ob)
    return ob


def bake(case, settings, operator=False):
    s = document.build()
    s.objects["Plane"].hide_render = True
    low = build("Low", case["low"])
    bpy.ops.object.select_all(action="DESELECT")
    for name, spec in case.get("others", {}).items():
        ob = build(name, spec)
        ob.select_set(name != "Cage" and settings.get("use_selected_to_active", False))
        ob.hide_render = name == "Cage"
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    if "multires" in case:
        m = low.modifiers.new("Multires", "MULTIRES")
        for mode in case["multires"]["seed"]:
            bpy.ops.object.multires_subdivide(modifier=m.name, mode=mode)
        m.levels = case["multires"]["levels"]
    cfg = s.render.bake
    cfg.width, cfg.height, cfg.margin = case.get("size", (24, 20)) + ([0] if isinstance(case.get("size"), list) else (0,))
    s.cycles.samples = case.get("samples", 1)
    s.cycles.seed = 0
    for key, value in ({} if operator and "multires" not in case else settings).items():
        if key == "cage_object":
            value = s.objects[value]
        setattr(cfg, key, value)
    many = "multires" in case
    kind = "COMBINED" if many else settings.get("type", case.get("type", "COMBINED"))
    if kind == "UV":
        # Blender leaves this pass black unless some material reads the UV map.
        for mat in low.data.materials:
            t = mat.node_tree
            shader = next(q for q in t.nodes if q.type == "BSDF_DIFFUSE")
            t.links.new(t.nodes.new("ShaderNodeUVMap").outputs[0], shader.inputs["Color"])
    target = bpy.data.images.new("Target", width=cfg.width, height=cfg.height, alpha=True, float_buffer=True)
    target.colorspace_settings.name = "Non-Color"
    if "start" in case:
        # The picture baked onto: a pattern both sides can write down.
        target.pixels.foreach_set(np.array([(i * 3 % 11) / 11 for i in range(cfg.width * cfg.height * 4)], dtype="<f4"))
    for mat in low.data.materials:
        n = mat.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = target
        mat.node_tree.nodes.active = n
    if many:
        if operator or cfg.use_multires:
            cfg.use_multires = True
            bpy.ops.object.bake_image()
        pixels = np.empty(cfg.width * cfg.height * 4, dtype="<f4")
        target.pixels.foreach_get(pixels)
        return {"Target": (pixels, cfg.width, cfg.height)}
    s.cycles.bake_type = kind
    # Called from a script the operator has defaults of its own and does not read the scene.
    given = {k: getattr(cfg, k) for k in ("margin", "margin_type", "width", "height", *settings) if k in cfg.bl_rna.properties}
    if "cage_object" in given and not operator:
        given["cage_object"] = given["cage_object"].name
    if operator:
        # Cycles picks its random numbers by the target of the scene, not that of the operator.
        cfg.target = settings.get("target", "IMAGE_TEXTURES")
        given = {**{k: getattr(cfg, k) for k in ("width", "height")}, **settings}
        given["pass_filter"] = set(given["pass_filter"])
    bpy.ops.object.bake(**{"type": kind, "use_clear": True, **given})
    out = {}
    if given.get("target", cfg.target) == "VERTEX_COLORS":
        data = low.data.color_attributes["Paint"].data
        colors = np.empty(len(data) * 4, dtype="<f4")
        data.foreach_get("color_srgb" if case["low"]["paint"][0] == "BYTE_COLOR" else "color", colors)
        out["Paint"] = (colors, len(data), 1)
    else:
        pixels = np.empty(cfg.width * cfg.height * 4, dtype="<f4")
        target.pixels.foreach_get(pixels)
        out["Target"] = (pixels, cfg.width, cfg.height)
    return out


def check(case, writer):
    import items
    if case["feature"].startswith("op.object.bake"):
        after = bake(case, case["props"], True)
        return {"changed": any(a.any() for a, _, _ in after.values()), "out": {k: items.image(a.tolist(), w, h, 4, writer) for k, (a, w, h) in after.items()}}
    base = case.get("bake", {})
    before = bake(case, {k: v for k, v in base.items() if k not in case.get("props", {})})
    after = bake(case, {**base, **case.get("props", {})})
    changed = before.keys() != after.keys() or any(not np.array_equal(before[k][0], after[k][0]) for k in after)
    return {"changed": changed, "out": {k: items.image(a.tolist(), w, h, 4, writer) for k, (a, w, h) in after.items()}}
