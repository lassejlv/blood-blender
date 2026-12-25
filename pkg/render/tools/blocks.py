# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare node tree identifiers, connections, defaults and material clipboard contents."""
import bpy


def describe(owner, writer):
    import items
    t = owner.node_tree
    out = {}
    if isinstance(owner, bpy.types.Material):
        out[owner.name] = items.values([*owner.diffuse_color, *owner.specular_color, owner.roughness,
                                        owner.specular_intensity, owner.metallic, owner.pass_index, owner.use_backface_culling], writer)
    else:
        out[owner.name] = items.values(list(owner.color), writer)
    for n in t.nodes:
        out[f"{n.name}/{n.bl_idname}"] = items.values([*n.location, n.width, len(n.inputs), len(n.outputs)], writer)
        for i, s in enumerate(n.inputs):
            fields = [i, s.is_linked]
            if s.type in {"VALUE", "INT", "BOOLEAN"}:
                fields.append(float(s.default_value))
            if s.type in {"RGBA", "VECTOR"}:
                fields.extend(s.default_value[:3])
            out[f"{n.name}/{s.identifier}"] = items.values(fields, writer)
    for link in t.links:
        out[f"{link.from_node.name}.{link.from_socket.identifier}>{link.to_node.name}.{link.to_socket.identifier}"] = items.values([1], writer)
    return out


def check(case, writer):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add()
    key = case["feature"]
    if key == "op.world.new":
        bpy.ops.world.new()
        return {"changed": len(bpy.data.worlds) == 1, "out": describe(bpy.data.worlds[0], writer)}
    bpy.ops.material.new()
    a = bpy.data.materials[0]
    if key == "op.material.new":
        return {"changed": len(bpy.data.materials) == 1, "out": describe(a, writer)}
    b = bpy.data.materials.new("Receiver")
    ob = bpy.context.object
    ob.data.materials.append(a)
    ob.data.materials.append(b)
    a.roughness = 0.18
    a.metallic = 0.6
    a.pass_index = 7
    a.node_tree.nodes[0].inputs["Roughness"].default_value = 0.22
    with bpy.context.temp_override(material=a):
        bpy.ops.material.copy()
    a.roughness = 0.9
    a.node_tree.nodes[0].inputs["Roughness"].default_value = 0.77
    ob.active_material_index = 1
    before = b.roughness
    with bpy.context.temp_override(material=b):
        bpy.ops.material.paste()
    return {"changed": b.roughness != before, "out": describe(b, writer)}
