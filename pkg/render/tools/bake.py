# SPDX-License-Identifier: GPL-3.0-or-later
"""Bake the active plane into a float image with Blender's Cycles object.bake operator."""
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import document


def bake(kind, samples=1, source=None, settings=None):
    settings = settings or {}
    source = source or kind
    s = document.build()
    cfg = s.render.bake
    cfg.width, cfg.height, cfg.margin = 16, 12, 0
    for name, value in settings.items():
        setattr(cfg, name, value)
    s.cycles.samples = samples
    s.cycles.seed = 0
    floor = s.objects["Plane"]
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = floor
    floor.select_set(True)
    if kind == "NORMAL" and settings:
        for v in floor.data.vertices:
            v.co.z = v.co.x * 0.4 - v.co.y * 0.3
        floor.data.update()
    if source == "EMIT":
        floor.data.materials[0] = document.x.emission((0.4, 0.3, 0.15))
    if source == "GLOSSY":
        floor.data.materials[0] = document.x.mirror((0.85, 0.64, 0.48))
    if source in {"TRANSMISSION", "REFRACTION"}:
        def glass(t, out):
            b = document.x.node(t, "ShaderNodeBsdfRefraction" if source == "REFRACTION" else "ShaderNodeBsdfGlass",
                                Color=(0.91, 0.75, 0.65, 1), Roughness=0.0, IOR=1.45)
            b.distribution = "GGX"
            t.links.new(b.outputs[0], out.inputs["Surface"])
        floor.data.materials[0] = document.x.new_material("Clear", "diffuse 0 0 0", glass)
    t = floor.active_material.node_tree
    if kind == "UV":
        uv = t.nodes.new("ShaderNodeTexCoord")
        diffuse = next(q for q in t.nodes if q.type == "BSDF_DIFFUSE")
        t.links.new(uv.outputs["UV"], diffuse.inputs["Color"])
    target = bpy.data.images.new("Target", width=cfg.width, height=cfg.height, float_buffer=True)
    target.colorspace_settings.name = "Non-Color"
    n = t.nodes.new("ShaderNodeTexImage")
    n.image = target
    t.nodes.active = n
    before = np.asarray(target.pixels[:], dtype="<f4")
    s.cycles.bake_type = kind
    options = {name: getattr(cfg, name) for name in settings if name.startswith("normal_")}
    if any(name.startswith("use_pass_") for name in settings):
        options["pass_filter"] = {name.upper() for name in ("color", "direct", "indirect", "diffuse", "glossy", "transmission", "emit")
                                  if getattr(cfg, "use_pass_" + name)}
    bpy.ops.object.bake(type=s.cycles.bake_type, margin=cfg.margin, **options)
    pixels = np.empty(cfg.width * cfg.height * 4, dtype="<f4")
    target.pixels.foreach_get(pixels)
    return pixels, not np.array_equal(before, pixels)


def check(case, writer):
    import items
    props = case["props"]
    kind = props.get("bake_type", case.get("type", "COMBINED"))
    settings = {} if "bake_type" in props else props
    pixels, changed = bake(kind, case["samples"], case.get("source"), settings)
    if settings:
        base = {"normal_space": "TANGENT"} if kind == "NORMAL" else {}
        if next(iter(settings)).startswith("use_pass_"):
            base = {next(iter(settings)): True}
        original, _ = bake(kind, case["samples"], case.get("source"), base)
        changed = not np.array_equal(pixels, original)
    return {"changed": changed, "out": {"Target": items.image(pixels.tolist(), settings.get("width", 16), settings.get("height", 12), 4, writer)}}


if __name__ == "__main__":
    folder = HERE.parent / "fixtures/document"
    with (folder / "bake.f32").open("wb") as f:
        for kind in ("POSITION", "UV", "NORMAL", "EMIT", "ROUGHNESS"):
            f.write(bake(kind)[0].tobytes())
