# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes pencil.blend, a Grease Pencil in which every property the document knows has an unusual value, and pencil.json
with what Blender says about it.

    ~/blender/blender -b --factory-startup -P pkg/blend_ops/fixtures/pencil.py
"""
import json
import os
import random
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import facts  # noqa: E402

rnd = random.Random(5)
KEEP = {"mode", "type", "exclude", "hide_viewport", "hide_select", "collection", "point_count_u", "point_count_v", "parent_type", "name", "frame_current", "instance_type", "use_transform_data_origin", "use_transform_skip_children"}


def shake(x, table):
    """Sets every property of the table to something it was not."""
    for id in facts.TABLE[table]:
        p = x.bl_rna.properties.get(id)
        if p is None or p.is_readonly or id in KEEP:
            continue
        try:
            if p.type == "BOOLEAN":
                setattr(x, id, [rnd.random() < 0.5 for _ in range(p.array_length)] if p.is_array else not getattr(x, id))
            elif p.type in ("INT", "FLOAT"):
                low, high = max(p.soft_min, -50), min(p.soft_max, 50)
                value = (lambda: rnd.randint(int(low), int(high))) if p.type == "INT" else (lambda: rnd.uniform(low, high))
                setattr(x, id, [value() for _ in range(p.array_length)] if p.is_array and p.array_dimensions[1] == 0 else value())
            elif p.type == "ENUM" and not p.is_enum_flag:
                setattr(x, id, rnd.choice([i.identifier for i in p.enum_items if i.identifier != getattr(x, id)]))
        except (TypeError, AttributeError, ValueError):
            pass


C, D = bpy.context, bpy.data
D.meshes.remove(D.objects["Cube"].data)
cube = D.objects.new("Cube", None)
C.scene.collection.objects.link(cube)
# Grease Pencil: nested groups, an empty one, masks, held frames, frames that share a drawing, weights and curve types.
ink, wash = D.materials.new("Ink"), D.materials.new("Wash")
for m in (ink, wash):
    D.materials.create_gpencil_data(m)
    shake(m.grease_pencil, "GREASE_PENCIL_MATERIAL")
wash.grease_pencil.fill_style = "GRADIENT"
gp = D.grease_pencils.new("Sketch")
drawn = D.objects.new("Drawn", gp)
C.scene.collection.objects.link(drawn)
drawn.location = (0.5, 0, 2)
for m in (ink, None, wash):
    gp.materials.append(m)
shake(gp, "GREASE_PENCIL_DATA")
low = gp.layers.new("Low")
hall = gp.layer_groups.new("Hall")
room = gp.layer_groups.new("Room", parent_group=hall)
empty_room = gp.layer_groups.new("Leer", parent_group=hall)
mid = gp.layers.new("Mitte", layer_group=room)
last = gp.layers.new("Last", layer_group=hall)
top = gp.layers.new("Top")
drawn.vertex_groups.new(name="Arm")
drawn.vertex_groups.new(name="Leg")
for l in gp.layers:
    shake(l, "GREASE_PENCIL_NODE")
    shake(l, "GREASE_PENCIL_DATA_LAYER")
    shake(l, "GREASE_PENCIL_LAYER_FLAGS")
    l.tint_color, l.tint_factor, l.radius_offset, l.pass_index = [rnd.random() for _ in range(3)], rnd.random(), rnd.random(), rnd.randint(0, 9)
for g in gp.layer_groups:
    shake(g, "GREASE_PENCIL_NODE")
    shake(g, "GREASE_PENCIL_GROUP")
low.parent, low.viewlayer_render = D.objects["Cube"], "ViewLayer"
was, C.view_layer.objects.active, gp.layers.active = C.view_layer.objects.active, drawn, top
for l in (low, mid):
    bpy.ops.grease_pencil.layer_mask_add(name=l.name)
C.view_layer.objects.active = was
top.mask_layers[1].invert = top.mask_layers[0].hide = True
for l, numbers in ((low, (1, 5, 12)), (mid, (-3, 4)), (top, (1,))):
    for n in numbers:
        l.frames.new(n)
low.lock = False
low.frames.copy(12, 20, instance_drawing=True)
low.frames[1].keyframe_type, low.frames[2].select = "BREAKDOWN", True
for l in (low, mid, top):
    for f in l.frames:
        d = f.drawing
        if f.frame_number in (5, 20):
            continue
        d.add_strokes([rnd.randint(1, 5) for _ in range(rnd.randint(1, 4))])
        for name, kind, domain in (("radius", "FLOAT", "POINT"), ("opacity", "FLOAT", "POINT"), ("vertex_color", "FLOAT_COLOR", "POINT"), ("cyclic", "BOOLEAN", "CURVE"), ("material_index", "INT", "CURVE"), ("softness", "FLOAT", "CURVE"), ("start_cap", "INT8", "CURVE"), ("fill_color", "FLOAT_COLOR", "CURVE")):
            a = d.attributes.new(name, kind, domain)
            for x in a.data:
                if kind == "FLOAT_COLOR":
                    x.color = [rnd.random() for _ in range(4)]
                else:
                    x.value = {"FLOAT": rnd.random(), "BOOLEAN": rnd.random() < 0.5, "INT": rnd.randint(0, 2), "INT8": rnd.randint(0, 1)}[kind]
        for x in d.attributes["position"].data:
            x.vector = [rnd.uniform(-3, 3) for _ in range(3)]
        d.set_types(type="BEZIER", indices=(0,))
        if l is not mid:
            n = len(d.attributes["position"].data)
            d.vertex_group_assign(vgroup_name="Leg", indices_ptr=range(0, n, 2), weight=0.25)
gp.layers.active = mid
shake(C.scene.tool_settings, "TOOL_SETTINGS")

C.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "pencil.blend"), compress=True)
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "pencil.blend"))
bpy.context.view_layer.update()
said = {k: v for k, v in facts.facts().items() if k in ("GreasePencil/Sketch", "Material/Ink", "Material/Wash", "Object/Drawn", "Scene/Scene")}
# Python cannot read weights back, so these are what the API was told above.
sketch = said["GreasePencil/Sketch"]
for l in sketch["layers"]:
    for f in l["frames"] if l["name"] != "Mitte" else ():
        a = sketch["drawings"][f["drawing"]]["attributes"]
        if len(a["position"][1]):
            a["Leg"] = ["POINT", [0.25 if i % 2 == 0 else 0.0 for i in range(len(a["position"][1]))]]
with open(os.path.join(HERE, "pencil.json"), "w") as out:
    out.write("{" + ",\n".join(json.dumps(k) + ":" + json.dumps(v, separators=(",", ":")) for k, v in said.items()) + "}\n")
print("DONE", len(said))
