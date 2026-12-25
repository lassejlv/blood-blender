# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs image.import_as_mesh_planes or image.convert_to_mesh_plane in the real Blender.

A case has the props of the operator, and also:

    files       paths of images
    camera      location, rotation, lens, ortho, ortho_scale, fit
    resolution  of the render
    cursor      the 3D cursor
    empty       an image empty instead: location, rotation, size, offset
"""
import os

import bpy
import mathutils

import drivers
import items


def tree(name, t, lines, out, w):
    places = []
    for n in t.nodes:
        places += list(n.location)
        lines.append(f"{name} node {n.bl_idname} '{n.name}' '{n.label}'")
        numbers = []
        for s in n.inputs:
            if hasattr(s, "default_value"):
                v = s.default_value
                numbers += [v] if isinstance(v, (int, float)) else list(v)
        out[f"{name} {n.name} inputs"] = items.values(numbers, w)
        keys = {"ShaderNodeTexImage": ("interpolation", "extension"), "ShaderNodeMath": ("operation",)}.get(n.bl_idname, ())
        lines += [f"{name} {n.name} {k} {getattr(n, k)}" for k in keys]
    out[name + " places"] = items.values(places, w, 2)
    lines += [f"{name} link {l.from_node.name}.{l.from_socket.identifier} {l.to_node.name}.{l.to_socket.identifier}" for l in t.links]


def run(case, w):
    scene = bpy.context.scene
    if "camera" in case:
        spec = case["camera"]
        data = bpy.data.cameras.new("eye")
        data.lens = spec["lens"]
        data.type = "ORTHO" if spec["ortho"] else "PERSP"
        data.ortho_scale = spec["ortho_scale"]
        data.sensor_fit = spec["fit"]
        eye = drivers.add_object("eye", data)
        eye.location, eye.rotation_euler = spec["location"], spec["rotation"]
        scene.camera = eye
        eye.select_set(False)
    scene.render.resolution_x, scene.render.resolution_y = case["resolution"]
    scene.cursor.location = case["cursor"]
    props = dict(case["props"])
    if "empty" in case:
        spec = case["empty"]
        ob = drivers.add_object("reference", None)
        ob.location, ob.rotation_euler = spec["location"], spec["rotation"]
        ob.empty_display_type = "IMAGE"
        ob.data = bpy.data.images.load(case["files"][0])
        ob.empty_display_size = spec["size"]
        ob.empty_image_offset = spec["offset"]
        if "parent" in case:
            up = drivers.add_object("up", None)
            up.location, up.rotation_euler = case["parent"]["location"], case["parent"]["rotation"]
            up.select_set(False)
            ob.parent = up
            ob.matrix_parent_inverse = mathutils.Matrix.LocRotScale(case["parent"]["inverse"], mathutils.Euler(case["parent"]["turn"]), None)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
    else:
        props["directory"] = os.path.dirname(case["files"][0]) + "/"
        props["files"] = [{"name": os.path.basename(p)} for p in case["files"]]
    bpy.context.view_layer.update()
    before = set(bpy.data.objects)
    if "empty" in case and props.get("delete_ref", True):
        before.discard(ob)
    name = case["feature"].split(".")[2]
    result = getattr(bpy.ops.image, name)("EXEC_DEFAULT", **props)
    assert result == {"FINISHED"}, result
    out, lines = {}, []
    for ob in bpy.context.view_layer.objects:
        if ob in before or ob.type != "MESH":
            continue
        m = ob.data
        out[ob.name + " corners"] = items.values([x for v in m.vertices for x in v.co], w, 3)
        out[ob.name + " uvs"] = items.values([x for v in m.uv_layers[0].uv for x in v.vector], w, 2)
        out[ob.name + " place"] = items.values([*ob.location, *ob.rotation_euler, *ob.scale], w, 3)
        lines.append("object %s mesh %s faces %d %d %d %d selected %s" % (ob.name, m.name, *m.polygons[0].vertices, str(ob.select_get()).lower()))
        lines.append(f"parent {ob.parent.name if ob.parent else ''}")
        lines += [f"constraint {c.name} {c.type}" for c in ob.constraints] + [f"material {x.name}" for x in m.materials]
    lines += [f"image {im.name} alpha {str(im.alpha_mode == 'NONE').lower()}" for im in bpy.data.images if im.type == "IMAGE"]
    for m in bpy.data.materials:
        lines.append(f"material {m.name} blended {str(m.surface_render_method == 'BLENDED').lower()} culling {str(m.use_backface_culling).lower()}")
        tree(m.name, m.node_tree, lines, out, w)
    if "IAP_SHADELESS" in bpy.data.node_groups:
        tree("IAP_SHADELESS", bpy.data.node_groups["IAP_SHADELESS"], lines, out, w)
    out["about"] = items.text(sorted(lines))
    return {"out": out, "changed": True}
