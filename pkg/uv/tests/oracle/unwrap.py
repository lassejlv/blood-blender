# SPDX-License-Identifier: GPL-3.0-or-later
"""Angle based and conformal unwraps, with and without pins, holes and aspect; then "Minimize
Stretch" and "Average Islands Scale" on the result."""
import os
import random
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np

import fix

out = {}


def attr(me, name, domain, values):
    a = me.attributes.get(name) or me.attributes.new(name, "BOOLEAN", domain)
    a.data.foreach_set("value", np.asarray(values, bool))


def with_image(ob, w, h):
    """Give the object a material whose active image is not square."""
    image = bpy.data.images.new("wide", w, h)
    mat = bpy.data.materials.new("wide")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    mat.node_tree.nodes.active = node
    ob.data.materials.append(mat)


def unwrap(ob, uv_context=False, **kw):
    fix.edit(ob)
    kw = dict(margin=0.0, margin_method="FRACTION") | kw
    if uv_context:
        with fix.uv_editor():
            assert bpy.ops.uv.unwrap(**kw) == {"FINISHED"}
    else:
        assert bpy.ops.uv.unwrap(**kw) == {"FINISHED"}
    fix.done(ob)


for name, make in fix.MESHES.items():
    ob = fix.add(name, make())
    if name == "sphere":
        with_image(ob, 512, 256)
    out |= fix.mesh(name, ob.data)
    for method in ("ANGLE_BASED", "CONFORMAL"):
        for fill in (True, False) if name in ("holes", "monkey") else (False,):
            unwrap(ob, method=method, fill_holes=fill)
            out[f"{name}.{method}.{int(fill)}"] = fix.uvs(ob.data)
    flat = fix.uvs(ob.data).copy()

    # Original bounds: nothing is packed, so the UVs are the solver's own. Start from another map.
    # (The operator stitches islands together first, which changes the maps of the other meshes.)
    if name in ("cube_cut", "sphere", "torus", "hills", "holes", "star"):
        unwrap(ob, method="ANGLE_BASED", fill_holes=True, use_original_bounds=True)
        out[f"{name}.bounds"] = fix.uvs(ob.data)

    # Pins: some in the first island stay where they are; packing leaves such islands alone.
    ob.data.uv_layers.active.uv.foreach_set("vector", flat)
    rng = random.Random(3)
    co = flat.reshape(-1, 2)
    keys = [(int(v), round(float(x), 5), round(float(y), 5)) for v, (x, y) in zip(fix.get(ob.data.loops, "vertex_index", 1, np.int32), co)]
    for count in (1, 5):
        chosen = set(rng.sample(sorted(set(keys)), count))
        pins = [k in chosen for k in keys]
        attr(ob.data, ".pn." + ob.data.uv_layers.active.name, "CORNER", pins)
        for method in ("ANGLE_BASED", "CONFORMAL")[count == 5 and name == "monkey":]:
            ob.data.uv_layers.active.uv.foreach_set("vector", flat)
            unwrap(ob, method=method, fill_holes=True)
            out[f"{name}.pins{count}.{method}"] = fix.uvs(ob.data)
        out[f"{name}.pins{count}"] = np.array(pins)
    ob.data.attributes.remove(ob.data.attributes[".pn." + ob.data.uv_layers.active.name])

    # The two operators that start from a map.
    for iterations in (1, 8):
        ob.data.uv_layers.active.uv.foreach_set("vector", flat)
        fix.edit(ob)
        with fix.uv_editor():
            bpy.ops.uv.minimize_stretch(iterations=iterations, blend=0.0 if iterations == 1 else 0.25)
        fix.done(ob)
        out[f"{name}.stretch{iterations}"] = fix.uvs(ob.data)
    for scale_uv, shear in ((False, False), (True, False), (True, True)):
        lean = flat.reshape(-1, 2) @ np.array([[1.0, 0.0], [0.3, 0.6]], np.float32)
        ob.data.uv_layers.active.uv.foreach_set("vector", lean.ravel())
        out[f"{name}.lean"] = fix.uvs(ob.data)
        fix.edit(ob)
        with fix.uv_editor():
            bpy.ops.uv.average_islands_scale(scale_uv=scale_uv, shear=shear)
        fix.done(ob)
        out[f"{name}.average{int(scale_uv)}{int(shear)}"] = fix.uvs(ob.data)

# The angle based solver jumps about on this mesh before it settles, and where it lands hangs on
# the last bits. Moving the vertices by less than a millionth shows how far Blender's own results
# are apart.
for k in range(4):
    ob = fix.add("monkey", fix.monkey())
    co = fix.get(ob.data.vertices, "co", 3, np.float32)
    ob.data.vertices.foreach_set("co", co * np.float32(1 + k * 1.5e-7))
    unwrap(ob, method="ANGLE_BASED", fill_holes=True)
    out[f"monkey.again{k}"] = fix.uvs(ob.data)
fix.write("unwrap", out)
