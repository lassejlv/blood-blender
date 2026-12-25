# SPDX-License-Identifier: GPL-3.0-or-later
"""Scenes the fixtures are made from. Everything is built from numbers here, so the fixtures can be
made again."""
import math
import os

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))


def link(name, data, collection=None):
    o = bpy.data.objects.new(name, data)
    (collection or bpy.context.scene.collection).objects.link(o)
    return o


def mesh(name, verts, faces, edges=()):
    m = bpy.data.meshes.new(name)
    m.from_pydata(verts, edges, faces)
    m.update(calc_edges=True)
    return m


CUBE = [(x, y, z) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
CUBE_FACES = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]


def cube(name="Cube", size=1.0):
    return mesh(name, [tuple(c * size for c in v) for v in CUBE], CUBE_FACES)


def uvs(m, name="UVMap", scale=1.0):
    layer = m.uv_layers.new(name=name)
    for p in m.polygons:
        n = len(p.loop_indices)
        for k, li in enumerate(p.loop_indices):
            a = 2 * math.pi * k / n
            layer.data[li].uv = (0.5 + 0.5 * math.cos(a) * scale + 0.125 * p.index, 0.5 + 0.5 * math.sin(a) * scale)
    return layer


def ball(name="Ball", rings=6, segments=8, radius=1.0):
    verts = [(0, 0, radius)]
    for i in range(1, rings):
        t = math.pi * i / rings
        for j in range(segments):
            p = 2 * math.pi * j / segments
            verts.append((radius * math.sin(t) * math.cos(p), radius * math.sin(t) * math.sin(p), radius * math.cos(t)))
    verts.append((0, 0, -radius))
    faces = [(0, 1 + j, 1 + (j + 1) % segments) for j in range(segments)]
    for i in range(rings - 2):
        for j in range(segments):
            a, b = 1 + i * segments, 1 + (i + 1) * segments
            faces.append((a + j, b + j, b + (j + 1) % segments, a + (j + 1) % segments))
    last = len(verts) - 1
    a = 1 + (rings - 2) * segments
    faces += [(last, a + (j + 1) % segments, a + j) for j in range(segments)]
    return mesh(name, verts, faces)


def image(name, color, size=4):
    """A small PNG in testdata/images, made once."""
    path = os.path.join(HERE, "images", name + ".png")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        i = bpy.data.images.new(name + "_made", size, size, alpha=True)
        px = []
        for y in range(size):
            for x in range(size):
                k = 1.0 if (x + y) % 2 else 0.5
                px += [color[0] * k, color[1] * k, color[2] * k, color[3] if len(color) > 3 else 1.0]
        i.pixels = px
        i.filepath_raw = path
        i.file_format = "PNG"
        i.save()
        bpy.data.images.remove(i)
    got = bpy.data.images.load(path, check_existing=True)
    got.name = name + ".png"
    return got


def material(name, **inputs):
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    out = m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    bsdf = m.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    m.node_tree.links.new(bsdf.outputs[0], out.inputs[0])
    for k, v in inputs.items():
        s = bsdf.inputs[k.replace("_", " ")]
        s.default_value = (*v, 1.0) if hasattr(v, "__len__") and len(v) == 3 and s.type == "RGBA" else v
    return m


def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def texture(m, socket, img, mapping=None, extension="REPEAT", raw=False, output="Color"):
    nodes, links = m.node_tree.nodes, m.node_tree.links
    t = nodes.new("ShaderNodeTexImage")
    t.image = img
    t.extension = extension
    if raw:
        img.colorspace_settings.name = "Non-Color"
    if mapping:
        c = nodes.new("ShaderNodeTexCoord")
        p = nodes.new("ShaderNodeMapping")
        p.inputs["Location"].default_value = mapping[0]
        p.inputs["Scale"].default_value = mapping[1]
        links.new(c.outputs["UV"], p.inputs["Vector"])
        links.new(p.outputs["Vector"], t.inputs["Vector"])
    if socket == "Normal":
        n = nodes.new("ShaderNodeNormalMap")
        n.inputs["Strength"].default_value = 0.75
        links.new(t.outputs["Color"], n.inputs["Color"])
        links.new(n.outputs["Normal"], bsdf(m).inputs["Normal"])
    else:
        links.new(t.outputs[output], bsdf(m).inputs[socket])
    return t


def static():
    """Meshes of every kind with materials: what OBJ, STL and PLY can hold, and more."""
    red = material("Red plastic", Base_Color=(0.8, 0.1, 0.05), Roughness=0.25, Specular_IOR_Level=0.6)
    metal = material("Metal", Base_Color=(0.7, 0.7, 0.75), Metallic=1.0, Roughness=0.4, IOR=2.5)
    glass = material("Glass", Base_Color=(0.9, 0.95, 1.0), Alpha=0.3, Roughness=0.0, IOR=1.45, Transmission_Weight=0.9)
    glow = material("Glow", Emission_Color=(1.0, 0.5, 0.1), Emission_Strength=3.5, Specular_IOR_Level=0.0)
    fancy = material("Fancy", Coat_Weight=0.5, Coat_Roughness=0.1, Sheen_Weight=0.4, Anisotropic=0.3,
                     Anisotropic_Rotation=0.2)
    painted = material("Painted")
    texture(painted, "Base Color", image("color", (0.9, 0.3, 0.2)), ((0.1, 0.2, 0.0), (2.0, 3.0, 1.0)))
    texture(painted, "Roughness", image("rough", (0.6, 0.6, 0.6)), raw=True)
    texture(painted, "Metallic", image("metal", (0.2, 0.2, 0.2)), raw=True)
    texture(painted, "Normal", image("normal", (0.5, 0.5, 1.0)), raw=True)

    box = cube("Box mesh")
    uvs(box)
    for m in (red, metal, glass):
        box.materials.append(m)
    for p in box.polygons:
        p.material_index = (p.index * 2) % 3
    a = link("Box", box)
    a.location = (1.5, -2.25, 0.5)
    a.rotation_euler = (0.3, 0.2, 1.1)
    a.scale = (1.0, 2.0, 0.5)
    a.vertex_groups.new(name="Left side")
    a.vertex_groups.new(name="Right")
    for v in box.vertices:
        a.vertex_groups[1 if v.co.x > 0 else 0].add([v.index], 0.75, "REPLACE")

    round_ = ball("Ball mesh")
    uvs(round_, scale=0.5)
    round_.materials.append(painted)
    round_.materials.append(None)
    round_.materials.append(fancy)
    for p in round_.polygons:
        p.use_smooth = p.index % 7 != 0
        p.material_index = 2 if p.index > 30 else 0
    for e in round_.edges:
        e.use_edge_sharp = e.index % 11 == 0
    b = link("Smooth ball", round_)
    b.location = (-3.0, 0.0, 1.0)
    b.scale = (-1.0, 1.0, 1.0)

    plate = mesh("Plate", [(0, 0, 0), (4, 0, 0), (4, 3, 0), (3, 3, 0), (3, 1, 0), (1, 1, 0), (1, 3, 0), (0, 3, 0),
                           (5, 0, 1), (5, 3, 1), (7, 0, 0), (7, 1, 0), (8, 2, 2)],
                 [(0, 1, 2, 3, 4, 5, 6, 7), (1, 8, 9, 2)], [(10, 11), (11, 12)])
    plate.materials.append(glow)
    colour = plate.color_attributes.new("Paint", "FLOAT_COLOR", "POINT")
    for i, d in enumerate(colour.data):
        d.color = (i / 12, 1 - i / 12, 0.25, 1.0)
    weight = plate.attributes.new("heat", "FLOAT", "POINT")
    for i, d in enumerate(weight.data):
        d.value = i * 0.37 - 1
    c = link("Plate", plate)
    c.location = (0, 5, 0)
    c.rotation_euler = (math.pi / 2, 0, 0)

    bent = ball("Bent mesh", 4, 5)
    for p in bent.polygons:
        p.use_smooth = True
    bent.normals_split_custom_set([(Vector(bent.vertices[l.vertex_index].co) + Vector((0.4, 0, 0))).normalized()
                                   for l in bent.loops])
    group = bpy.data.collections.new("Extras")
    bpy.context.scene.collection.children.link(group)
    d = link("Bent", bent, group)
    d.parent = a
    d.matrix_parent_inverse = Matrix.Translation((0.5, 0.5, 0.5)) @ Matrix.Scale(1.5, 4)
    d.location = (0, 0, 3)
    return [a, b, c, d]


def splines():
    """Curves with each kind of knots."""
    out = []
    for name, kind, order, cyclic, end, bez, count in (
        ("Open", "NURBS", 4, False, False, False, 7), ("Clamped", "NURBS", 3, False, True, False, 6),
        ("Loop", "NURBS", 4, True, False, False, 8), ("Segments", "NURBS", 4, False, True, True, 7),
        ("Poly", "POLY", 4, False, False, False, 5), ("Ring", "NURBS", 3, True, True, True, 8),
    ):
        c = bpy.data.curves.new(name + " curve", "CURVE")
        c.dimensions = "3D"
        s = c.splines.new(kind)
        s.points.add(count - 1)
        for i, p in enumerate(s.points):
            a = 2 * math.pi * i / count
            p.co = (2 * math.cos(a), 1.5 * math.sin(a), 0.1 * i, 1.0)
        s.order_u = order
        s.use_cyclic_u = cyclic
        s.use_endpoint_u = end
        s.use_bezier_u = bez
        s.order_u = order
        o = link(name, c)
        o.location.x = 5 * len(out)
        out.append(o)
    return out


def tubes():
    """Curves that are more than a line: with a bevel, and Bezier ones."""
    out = []
    for name, depth, cyclic in (("Tube", 0.2, False), ("Wire", 0.0, False), ("Hoop", 0.0, True)):
        c = bpy.data.curves.new(name + " curve", "CURVE")
        c.dimensions = "3D"
        c.bevel_depth = depth
        c.bevel_resolution = 4
        s = c.splines.new("BEZIER")
        s.bezier_points.add(3)
        for i, p in enumerate(s.bezier_points):
            p.co = (i * 1.5, math.sin(i * 2), 0.3 * i * i)
            p.handle_left_type = p.handle_right_type = "AUTO"
            p.radius = 1 + 0.25 * i
        s.use_cyclic_u = cyclic
        o = link(name, c)
        o.location.y = 4 * len(out)
        out.append(o)
    bpy.context.view_layer.update()
    return out
