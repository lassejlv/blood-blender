# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the Blender material slot operators on three separate triangular faces."""
import bpy


def subject(name, materials, indices, selected):
    m = bpy.data.meshes.new(name)
    verts = [(2 * i + x, y, 0) for i in range(3) for x, y in ((0, 0), (1, 0), (0, 1))]
    m.from_pydata(verts, [], [(0, 1, 2), (3, 4, 5), (6, 7, 8)])
    for material in materials:
        m.materials.append(material)
    for i, face in enumerate(m.polygons):
        face.material_index = indices[i]
        face.select = selected[i]
    for v in m.vertices:
        v.select = selected[v.index // 3]
    for e in m.edges:
        e.select = selected[e.vertices[0] // 3]
    ob = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(ob)
    ob.select_set(True)
    return ob


def letter(material):
    return ord(material.name) if material else 0


def state(ob):
    mesh = ob.data
    values = [ob.active_material_index, len(ob.material_slots)]
    for i, slot in enumerate(ob.material_slots):
        values += [letter(mesh.materials[i]), slot.link == "OBJECT", letter(slot.material)]
    for f in mesh.polygons:
        values += [f.material_index, f.select]
        values += [mesh.vertices[v].select for v in f.vertices]
        values += [mesh.edges[mesh.loops[i].edge_index].select for i in f.loop_indices]
    return values


def check(case, writer):
    import items
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name = case["feature"].split(".")[-1]
    edit = name.endswith(("_assign", "_select", "_deselect"))
    mats = [bpy.data.materials.new(m) for m in "ABCD"]
    indices = [0, 2, 2] if name.endswith("unused") else [0, 1, 2]
    selected = [True, name.endswith("_deselect"), False]
    source = subject("Source", mats[:3], indices, selected)
    source.active_material_index = 1
    if not edit:
        source.material_slots[2].link = "OBJECT"
        source.material_slots[2].material = mats[3]
    objects = [source]
    if name.endswith("_copy"):
        objects.append(subject("Receiver", mats[3:], [0] * 3, [False] * 3))
    bpy.context.view_layer.objects.active = source
    before = [state(o) for o in objects]
    if edit:
        bpy.context.tool_settings.mesh_select_mode = (False, False, True)
        bpy.ops.object.mode_set(mode="EDIT")
    result = getattr(bpy.ops.object, name)(**case.get("props", {}))
    if edit:
        bpy.ops.object.mode_set(mode="OBJECT")
    if "FINISHED" not in result:
        raise RuntimeError(f"{name}: {result}")
    after = [state(o) for o in objects]
    return {"changed": before != after, "out": {o.name: items.values(v, writer) for o, v in zip(objects, after)}}
