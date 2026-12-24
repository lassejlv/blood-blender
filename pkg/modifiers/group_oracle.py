# SPDX-License-Identifier: GPL-3.0-or-later
"""Add an actual Geometry Nodes group by its Blender session UID."""
import bpy
import drivers
import items


def add_group(case, writer):
    tree = bpy.data.node_groups.new("Raise", "GeometryNodeTree")
    tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    src = tree.nodes.new("NodeGroupInput")
    shift = tree.nodes.new("GeometryNodeSetPosition")
    dst = tree.nodes.new("NodeGroupOutput")
    shift.inputs["Offset"].default_value = (0, 0, 1)
    tree.links.new(src.outputs[0], shift.inputs[0])
    tree.links.new(shift.outputs[0], dst.inputs[0])
    mesh = items.make_mesh(case["mesh"])
    objects = [drivers.add_object(name, mesh) for name in ("a", "b")]
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    for _ in range(case.get("count", 1)):
        bpy.ops.object.modifier_add_node_group(session_uid=tree.session_uid, **case.get("props", {}))
    out = {}
    for ob in objects:
        stack = []
        for md in ob.modifiers:
            flags = [md.is_active, md.show_in_editmode, md.show_viewport, md.show_render]
            stack.append(":".join([md.type, md.name, md.node_group.name, *(str(v).lower() for v in flags)]))
        out[ob.name+" stack"] = items.text(stack)
        out[ob.name+" mesh"] = items.mesh(drivers.evaluated(ob).data, writer)
    return {"out": out, "changed": bool(objects[0].modifiers)}
