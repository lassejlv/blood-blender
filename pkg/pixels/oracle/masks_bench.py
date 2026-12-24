# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1: node_composite_dilate_erode.cc, same input and 12 nodes as masks_bench.blood.

Pin both to a single CPU and use Blender -t 1, Blood --release. Subtract the median time
for a no-filter render to estimate the time spent in each node.
"""
import statistics
import time

import bpy
import numpy as np

w, h = 640, 360
scene = bpy.context.scene
scene.render.resolution_x, scene.render.resolution_y = w, h
scene.render.resolution_percentage = 100
scene.render.compositor_device = "CPU"
scene.render.compositor_precision = "FULL"
tree = bpy.data.node_groups.new("Masks", "CompositorNodeTree")
scene.compositing_node_group = tree
tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
output = tree.nodes.new("NodeGroupOutput")
pixels = np.float32(np.arange(w * h) * 7919 % 1009) / 1009
image = bpy.data.images.new("image", w, h, float_buffer=True, alpha=True)
image.pixels.foreach_set(np.repeat(pixels, 4))
image.update()
source = tree.nodes.new("CompositorNodeImage")
source.image = image
sep = tree.nodes.new("CompositorNodeSeparateColor")
tree.links.new(source.outputs[0], sep.inputs[0])

for kind in (None, "Steps", "Distance", "Feather"):
    previous = sep.outputs[0]
    if kind:
        for i in range(12):
            node = tree.nodes.new("CompositorNodeDilateErode")
            node.inputs["Size"].default_value = 5 if i % 2 == 0 else -5
            node.inputs["Type"].default_value = kind
            tree.links.new(previous, node.inputs[0])
            previous = node.outputs[0]
    tree.links.new(previous, output.inputs[0])
    times = []
    for i in range(6):
        start = time.perf_counter()
        bpy.ops.render.render()
        times.append((time.perf_counter() - start) * 1000)
    median = statistics.median(times[1:])
    if not kind:
        baseline = median
    print(kind, times, (median - baseline) / 12, "ms/node")
