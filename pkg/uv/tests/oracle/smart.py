# SPDX-License-Identifier: GPL-3.0-or-later
"""Smart UV project; the unwrap operator with its packing; and the UV Unwrap geometry node."""
import math
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np

import fix

out = {}
SMART = {
    "default": {},
    "tight": {"angle_limit": math.radians(30), "island_margin": 0.02},
    "wide": {"angle_limit": math.radians(89), "rotate_method": "AXIS_ALIGNED_X", "margin_method": "ADD", "island_margin": 0.01},
    "weight": {"area_weight": 1.0, "rotate_method": "AXIS_ALIGNED", "margin_method": "FRACTION", "island_margin": 0.02},
    "half": {"area_weight": 0.4, "scale_to_bounds": True},
}


def zero(ob):
    ob.data.uv_layers.active.uv.foreach_set("vector", np.zeros(len(ob.data.loops) * 2, np.float32))


def node_unwrap(me, method, fill, margin):
    """The UVs that the UV Unwrap node gives, through a modifier."""
    group = bpy.data.node_groups.new("n", "GeometryNodeTree")
    group.interface.new_socket("G", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    new = group.nodes.new
    start, end = new("NodeGroupInput"), new("NodeGroupOutput")
    store, unwrap, seam = new("GeometryNodeStoreNamedAttribute"), new("GeometryNodeUVUnwrap"), new("GeometryNodeInputNamedAttribute")
    store.data_type, store.domain = "FLOAT2", "CORNER"
    store.inputs["Name"].default_value = "node_uv"
    seam.data_type = "BOOLEAN"
    seam.inputs["Name"].default_value = "uv_seam"
    unwrap.inputs["Method"].default_value = method
    unwrap.inputs["Fill Holes"].default_value = fill
    unwrap.inputs["Margin"].default_value = margin
    link = group.links.new
    link(start.outputs[0], store.inputs["Geometry"])
    link(seam.outputs["Attribute"], unwrap.inputs["Seam"])
    link(unwrap.outputs["UV"], store.inputs["Value"])
    link(store.outputs[0], end.inputs[0])
    ob = bpy.data.objects.new("node", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.modifiers.new("n", "NODES").node_group = group
    done = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    uvs = fix.get(done.attributes["node_uv"].data, "vector", 2, np.float32)
    bpy.data.objects.remove(ob)
    return uvs


for name in ("torus", "monkey", "star", "cylinder", "hills", "cube_cut"):
    ob = fix.add(name, fix.torus(12, 8) if name == "torus" else fix.MESHES[name]())
    if not any(e.use_seam for e in ob.data.edges):
        ob.data.edges[0].use_seam = True
    out |= fix.mesh(name, ob.data)
    for key, options in SMART.items():
        zero(ob)
        fix.edit(ob)
        assert bpy.ops.uv.smart_project(**options) == {"FINISHED"}
        fix.done(ob)
        out[f"{name}.smart.{key}"] = fix.uvs(ob.data)
    zero(ob)
    fix.edit(ob)
    assert bpy.ops.uv.unwrap(method="CONFORMAL", fill_holes=True, margin=0.01) == {"FINISHED"}
    fix.done(ob)
    out[f"{name}.unwrap"] = fix.uvs(ob.data)
    out[f"{name}.node"] = node_unwrap(ob.data, "Conformal", True, 0.01)
fix.write("smart", out)
