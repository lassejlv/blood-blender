# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 oracle for source/blender/editors/object/object_modifier.cc.

Rebuild the input with blender -b --factory-startup -P pkg/modifiers/stack_oracle.py.
The operators copy f32 settings and attributes; the ARRAY cases use integer offsets
on exactly representable coordinates. All comparisons (including UVs) are exact.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/parity/oracle"))
    sys.dont_write_bytecode = True

import drivers
import items


def snapshot(objects, writer):
    out = {}
    for ob in objects:
        names, numbers = [ob.data.name], []
        for m in ob.modifiers:
            names.append(m.name)
            names.append(m.type)
            names.append("active" if m.is_active else "inactive")
            # These panel and mode flags have no representation yet in core.Modifier.
            # Refuse any change to them rather than comparing only a projection.
            assert not m.show_on_cage and m.show_expanded
            assert not m.use_pin_to_last and not m.use_apply_on_spline and not m.is_override_data
            for p in sorted(m.bl_rna.properties, key=lambda p: p.identifier):
                key = p.identifier
                if p.is_readonly or key in {"name", "is_active", "show_on_cage", "show_expanded",
                                             "use_pin_to_last", "use_apply_on_spline"}:
                    continue
                value = getattr(m, key)
                if p.type == "POINTER" and value is None:
                    continue
                names.append(key)
                if p.type == "POINTER":
                    names.append(value.name)
                elif p.type in {"STRING", "ENUM"}:
                    names.append(value)
                elif p.is_array:
                    numbers.extend(value)
                else:
                    numbers.append(value)
        out[ob.name + " stack"] = items.text(names)
        out[ob.name + " settings"] = items.values(numbers, writer)
        out[ob.name + " mesh"] = items.mesh(ob.data, writer, set(ob.data.attributes.keys()))
    return out


def stack_mesh(path, name):
    spec = items.read(path)
    attributes = spec.pop("attributes")
    mesh = items.make_mesh(spec, name)
    for key, attr in attributes.items():
        if key in mesh.attributes:
            mesh.attributes[key].data.foreach_set("value", numpy.asarray(attr["data"], dtype=bool))
        else:
            items.add_attribute(mesh, key, attr)
    return mesh


def stack(case, writer):
    objects = []
    stacks = case["stacks"]
    if isinstance(stacks, str):
        stacks = items.read(stacks)
    for spec in stacks:
        name = spec["object"]
        data = objects[0].data if spec.get("linked") else stack_mesh(case["mesh"], name)
        ob = drivers.add_object(name, data)
        objects.append(ob)
        ob.select_set(spec.get("selected", True))
        for source in spec.get("modifiers", []):
            md = ob.modifiers.new(source["name"], source["type"])
            items.set_props(md, source.get("props"))
        if "active" in spec:
            ob.modifiers.active = ob.modifiers.get(spec["active"])
    bpy.context.view_layer.objects.active = objects[0]
    bpy.context.view_layer.update()
    before = snapshot(objects, writer)
    op = getattr(bpy.ops.object, case["feature"].split(".")[-1])
    status = op(**case.get("props", {}))
    after = snapshot(objects, writer)
    return {"out": {**after, "status": items.text(sorted(status))}, "changed": before != after}


if __name__ == "__main__":
    me = bpy.data.meshes.new("Stack")
    me.from_pydata([(0, 0, 0), (2, 0, 0), (1, 1, 0), (0, 1, 1)], [], [(0, 1, 2), (0, 2, 3)],
                   shade_flat=False)
    me.update()
    me.vertices[1].select = False
    me.edges[2].select = False
    me.polygons[0].select = False
    for key, domain, data in [("weight", "point", [0, .25, .5, 1]),
                              ("crease", "edge", [.5, 1, 2, 3, 4]), ("region", "face", [-1, 2])]:
        items.add_attribute(me, key, {"domain": domain, "data": data})
    items.add_attribute(me, "UVMap", {"domain": "corner", "size": 2,
                                     "data": [.5, .25, 1, 0, 1, 1, .5000001, .25, 1, .99, 0, 1]})
    fixture = items.mesh(me, items.Writer(".", "stack"), set(me.attributes.keys()))
    Path(__file__).with_name("stack_mesh.json").write_text(json.dumps(fixture, separators=(",", ":")) + "\n")
    ob = drivers.add_object("Sequence", me)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    trace = []
    for op, props in [
        ("modifier_add", {"type": "MIRROR"}),
        ("modifier_add", {"type": "BUILD"}),
        ("modifier_copy", {"modifier": "Mirror"}),
        ("modifier_move_to_index", {"modifier": "Mirror.001", "index": 2}),
        ("modifier_set_active", {"modifier": "Build"}),
        ("modifier_remove", {"modifier": "Build"}),
        ("modifier_copy", {"modifier": "Mirror.001"}),
        ("modifier_remove", {"modifier": "Mirror.002"}),
        ("modifier_remove", {"modifier": "missing"}),
        ("modifier_set_active", {}),
        ("modifiers_clear", {}),
    ]:
        status = getattr(bpy.ops.object, op)(**props)
        trace.append({"op": "object." + op, "props": props, "status": next(iter(status)),
                      "stack": [m.name for m in ob.modifiers],
                      "active": ob.modifiers.active.name if ob.modifiers.active else ""})
    Path(__file__).with_name("stack_trace.json").write_text(json.dumps(trace, indent=2) + "\n")
