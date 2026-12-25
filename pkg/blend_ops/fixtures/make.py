# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes scene.blend, where every property the document knows has an unusual value, and scene.json
with what Blender says about it.

    ~/blender/blender -b --factory-startup -P pkg/blend_ops/fixtures/make.py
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
        except (TypeError, AttributeError, ValueError, IndexError):
            pass


bpy.ops.wm.read_factory_settings()
C, D = bpy.context, bpy.data
scene = C.scene
red, blue = D.materials.new("Red"), D.materials.new("Blaues Glas äöü")
cube = D.objects["Cube"]
cube.data.materials.append(red)
cube.data.materials.append(None)
cube.material_slots[1].link = "OBJECT"
cube.material_slots[1].material = blue
cube.vertex_groups.new(name="Top").add([0, 2, 4], 0.25, "REPLACE")
cube.vertex_groups.new(name="Side").add([1, 2], 1.0, "REPLACE")
for name, kind, domain, value in (("f", "FLOAT", "POINT", "value"), ("i", "INT", "EDGE", "value"), ("b", "BOOLEAN", "FACE", "value"), ("v", "FLOAT_VECTOR", "CORNER", "vector"), ("two", "FLOAT2", "CORNER", "vector"),
                                  ("c", "FLOAT_COLOR", "POINT", "color"), ("bc", "BYTE_COLOR", "CORNER", "color"), ("small", "INT8", "POINT", "value"), ("q", "QUATERNION", "POINT", "value"), ("pair", "INT32_2D", "EDGE", "value")):
    a = cube.data.attributes.new(name, kind, domain)
    for d in a.data:
        now = getattr(d, value)
        setattr(d, value, [type(x)(rnd.randint(0, 1) if kind == "BYTE_COLOR" else rnd.randint(-9, 9)) for x in now] if hasattr(now, "__len__") else type(now)(rnd.randint(-9, 9)))
for type in ("MIRROR", "ARRAY", "SOLIDIFY", "SCREW", "WELD", "TRIANGULATE", "BUILD", "MASK", "BEVEL", "SUBSURF"):
    m = cube.modifiers.new(type.title(), type)
    if "M_" + type in facts.TABLE:
        shake(m, "M_" + type)
    shake(m, "MODIFIER")
bpy.ops.object.empty_add(type="CUBE", location=(1, 2, 3))
empty = C.object
cube.parent = empty
cube.matrix_parent_inverse = empty.matrix_world.inverted()
kids = D.collections.new("Kids")
deep = D.collections.new("Deep")
scene.collection.children.link(kids)
kids.children.link(deep)
deep.objects.link(empty)
bpy.ops.curve.primitive_bezier_curve_add()
curve = C.object
bpy.ops.curve.primitive_nurbs_circle_add()
bpy.ops.surface.primitive_nurbs_surface_torus_add()
bpy.ops.object.text_add()
text = C.object
text.data.body = "Hällo\nWorld"
for type in ("SUN", "SPOT", "AREA"):
    bpy.ops.object.light_add(type=type)
D.cameras[0].dof.focus_object = cube
follower = D.objects.new("Follower", None)
follower.instance_type, follower.instance_collection = "COLLECTION", kids
scene.collection.objects.link(follower)
follower.parent, follower.parent_type, follower.parent_vertices = cube, "VERTEX_3", (1, 2, 5)
for name, table in (("objects", "OBJECT"), ("lights", "LIGHT"), ("cameras", "CAMERA"), ("materials", "MATERIAL"), ("worlds", "WORLD"), ("collections", "COLLECTION"), ("meshes", "MESH"), ("curves", "CURVE")):
    for x in getattr(D, name):
        shake(x, table)
shake(D.cameras[0].dof, "DEPTH_OF_FIELD")
shake(text.data, "TEXT_SETTINGS")
for s in list(curve.data.splines) + list(D.curves["NurbsCircle"].splines if "NurbsCircle" in D.curves else []):
    shake(s, "SPLINE")
shake(scene, "SCENE")
shake(scene.render, "RENDER_SETTINGS")
shake(scene.unit_settings, "UNIT_SETTINGS")
shake(scene.tool_settings, "TOOL_SETTINGS")
shake(scene.cursor, "CURSOR")
for i, m in enumerate(("Start", "End")):
    scene.timeline_markers.new(m, frame=7 * i + 3).camera = D.objects["Camera"] if i else None
shake(C.view_layer, "VIEW_LAYER")
shake(scene.eevee, "SCENE_EEVEE")
shake(scene.eevee.ray_tracing_options, "RAYTRACE_EEVEE")
C.view_layer.layer_collection.children["Kids"].hide_viewport = True
C.view_layer.layer_collection.children["Kids"].children["Deep"].holdout = True
other = scene.view_layers.new("Other")
other.layer_collection.children["Collection"].exclude = True
for o in D.objects:
    o.hide_viewport = o.hide_select = False
D.objects["Sun"].hide_set(True)
for o in D.objects:
    o.select_set(o.name in ("Cube", "Text", "Spot"))
C.view_layer.objects.active = text
second = D.scenes.new("Second")
second.collection.objects.link(D.objects["Spot"])
red.use_fake_user = True
cube["whole"], cube["part"], cube["word"], cube["yes"], cube["list"], cube["numbers"], cube["inside"], cube["friend"] = 3, 0.1, "wört", True, [1, 2, 3], [0.5, 0.25], {"a": 1, "b": {"c": "d"}}, empty
C.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "scene.blend"), compress=True)
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "scene.blend"))
bpy.context.view_layer.update()
with open(os.path.join(HERE, "scene.json"), "w") as out:
    out.write("{" + ",\n".join(json.dumps(k) + ":" + json.dumps(v, separators=(",", ":")) for k, v in facts.facts().items()) + "}\n")
print("DONE", len(facts.facts()))
