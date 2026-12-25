# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup -P app/fixtures/files.py

files.blend: a cube whose nodes put it 3 higher, by a Position that nothing is linked to, and add the points of points.csv."""
import os

import bpy

here = os.path.dirname(os.path.abspath(__file__))
tree = bpy.data.node_groups.new("Lift", "GeometryNodeTree")
for side in ("INPUT", "OUTPUT"):
    tree.interface.new_socket("Geometry", in_out=side, socket_type="NodeSocketGeometry")
new = tree.nodes.new
start, end, lift, points, shape, both = [new(t) for t in (
    "NodeGroupInput", "NodeGroupOutput", "GeometryNodeSetPosition", "GeometryNodeImportCSV", "GeometryNodePointsToVertices", "GeometryNodeJoinGeometry")]
lift.inputs["Offset"].default_value = 0, 0, 3
points.inputs["Path"].default_value = "//points.csv"
for a, b in ((start.outputs[0], lift.inputs["Geometry"]), (points.outputs[0], shape.inputs["Points"]), (shape.outputs[0], both.inputs[0]),
             (lift.outputs[0], both.inputs[0]), (both.outputs[0], end.inputs[0])):
    tree.links.new(a, b)
bpy.data.objects["Cube"].modifiers.new("Nodes", "NODES").node_group = tree
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(here, "files.blend"), compress=True)
bpy.ops.wm.open_mainfile(filepath=os.path.join(here, "files.blend"))  # "//" is known only now.
cube = bpy.data.objects["Cube"].evaluated_get(bpy.context.evaluated_depsgraph_get()).data
print(len(cube.vertices), "vertices, up to", max(v.co.z for v in cube.vertices), "high")
