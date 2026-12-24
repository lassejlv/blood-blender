# SPDX-License-Identifier: GPL-3.0-or-later
"""How long the real Blender takes for the nodes that pkg/pixels/comp/blur_bench.blood times, on the same
1920x1080 pixels: a render with the node less one without it, the best of three. Run with --threads N."""
import os
import sys
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base

scene = bpy.context.scene
scene.render.compositor_device = "CPU"
scene.render.compositor_precision = "FULL"
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
tree = bpy.data.node_groups.new("times", "CompositorNodeTree")
scene.compositing_node_group = tree
tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
out = tree.nodes.new("NodeGroupOutput")


def image(a):
    i = bpy.data.images.new("in", 1920, 1080, float_buffer=True, alpha=True)
    i.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
    i.update()
    n = tree.nodes.new("CompositorNodeImage")
    n.image = i
    return n.outputs[0]


photo = base.photo(1920, 1080)
sizes = np.zeros_like(photo)
sizes[:] = (np.mgrid[0:1080, 0:1920][1] / 1920 * 8)[..., None]
speed = np.zeros_like(photo)
speed[300:700, 400:1200] = (20, 10, 20, 10)
img = {"photo": image(photo), "sizes": image(sizes), "speed": image(speed)}


def seconds(output):
    tree.links.new(output, out.inputs[0])
    best = 1e9
    for _ in range(3):
        t = time.perf_counter()
        bpy.ops.render.render()
        best = min(best, time.perf_counter() - t)
    return best


still = seconds(img["photo"])
print("TIME nothing %.1f ms" % (still * 1000))


def node(name, kind, props=None, **sockets):
    n = tree.nodes.new(kind)
    for k, v in (props or {}).items():
        setattr(n, k, v)
    for k, v in sockets.items():
        s = n.inputs[k.replace("_", " ")]
        if isinstance(v, str) and v in img:
            tree.links.new(img[v], s)
        else:
            s.default_value = v
    print("TIME %s %.1f ms" % (name, (seconds(n.outputs[0]) - still) * 1000), flush=True)


node("gaussian_20", "CompositorNodeBlur", Image="photo", Size=(20, 20))
node("fast_deriche_60", "CompositorNodeBlur", Image="photo", Size=(60, 60), Type="Fast Gaussian")
node("fast_van_vliet_200", "CompositorNodeBlur", Image="photo", Size=(200, 200), Type="Fast Gaussian")
node("round_flat_10", "CompositorNodeBlur", Image="photo", Size=(10, 10), Type="Flat", Separable=False)
node("variable_8", "CompositorNodeBlur", Image="photo", Size="sizes")
shape = tree.nodes.new("CompositorNodeBokehImage")
img["shape"] = shape.outputs[0]
node("bokeh_10", "CompositorNodeBokehBlur", Image="photo", Bokeh="shape", Size=10)
node("bokeh_variable_8", "CompositorNodeBokehBlur", Image="photo", Bokeh="shape", Size="sizes")
node("defocus_8", "CompositorNodeDefocus", {"use_zbuffer": False, "z_scale": 1, "blur_max": 8}, Image="photo", Z="sizes")
node("bilateral_5", "CompositorNodeBilateralblur", Image="photo", Determinator="photo", Size=5, Threshold=0.1)
node("directional_64", "CompositorNodeDBlur", Image="photo", Samples=6, Rotation=0.2, Scale=1.1)
node("vector_32", "CompositorNodeVecBlur", Image="photo", Speed="speed")
node("kuwahara_classic_5", "CompositorNodeKuwahara", Image="photo", Size=5, Type="Classic")
node("kuwahara_table_10", "CompositorNodeKuwahara", Image="photo", Size=10, Type="Classic")
node("kuwahara_anisotropic_6", "CompositorNodeKuwahara", Image="photo", Size=6)
node("despeckle", "CompositorNodeDespeckle", Image="photo", Color_Threshold=0.02, Neighbor_Threshold=0.1)
node("pixelate_16", "CompositorNodePixelate", Color="photo", Size=16)
node("dilate_distance_20", "CompositorNodeDilateErode", Mask="photo", Size=20, Type="Distance")
node("dilate_feather_20", "CompositorNodeDilateErode", Mask="photo", Size=20, Type="Feather")
