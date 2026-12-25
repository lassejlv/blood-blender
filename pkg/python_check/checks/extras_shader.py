# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
STORY = True
SETUP = on("""
from bpy_extras import node_shader_utils as M
def material(name="Mat", empty=False):
    x = D.materials.new(name); x.use_nodes = True
    if empty: x.node_tree.nodes.clear()
    return x
def tree(x): return [(n.bl_idname, n.name, n.label, near(n.location), round(n.width, 3)) for n in x.node_tree.nodes], sorted((l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier) for l in x.node_tree.links)
def values(w): return [near(v) if hasattr(v, "__len__") else round(v, 5) for v in (getattr(w, n) for n in ("base_color", "specular", "specular_tint", "roughness", "metallic", "ior", "transmission", "alpha", "emission_color", "emission_strength", "normalmap_strength"))]
TEXTURES = "base_color specular specular_tint roughness metallic ior transmission alpha emission_color emission_strength".split()
class Fake:
    is_readonly = True
""")
CASES = {
    "Color": "M.Color is Color",
    "Vector": "M.Vector is Vector",
    "rgb_to_rgba": """
M.rgb_to_rgba((.1, .2, .3)), M.rgb_to_rgba(Color((.5, .25, 1)))
""",
    "rgba_to_rgb": """
M.rgba_to_rgb((.5, .25, 1, .3))
M.rgba_to_rgb((.5, .25))
""",
    "values_clamp": """
M.values_clamp(3, 0, 1), M.values_clamp((-1, .5, 3), 0, 1), M.values_clamp(Vector((2, 3, 4)), 2.5, 3.5)
""",
    "_set_check": """
f = M._set_check(lambda s, v: v * 2); x = Fake(); f(x, 3)
x.is_readonly = False; f(x, 3), f.__name__
""",
    "node_input_value_get": """
b = material().node_tree.nodes[0]; [n.name for n in b.id_data.nodes]
M.node_input_value_get(b, "Roughness", 4), M.node_input_value_get(b, "nope", 4), M.node_input_value_get(None, "x"), M.node_input_value_get(None, "x", 7)
""",
    "node_input_value_set": """
b = [n for n in material().node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]; M.node_input_value_set(b, "Roughness", .25); M.node_input_value_set(b, "Base Color", (1, 0, .5, 1)); M.node_input_value_set(b, "nope", 1); M.node_input_value_set(None, "x", 1); b.inputs["Roughness"].default_value, b.inputs["Base Color"].default_value[:]
M.node_input_value_set(b, "Roughness", "x")
""",
    "ShaderWrapper": """
x = material(); w = M.ShaderWrapper(x); w.is_readonly, w.material == x, w.node_out, w._textures, w._grid_locations, w.NODES_LIST, M.ShaderWrapper.__slots__
w._grid_to_location(0, 0), w._grid_to_location(0, 0), w._grid_to_location(0, 0), w._grid_to_location(0, 0), sorted(w._grid_locations)
n = x.node_tree.nodes[0]; w._grid_to_location(1, 2, dst_node=n, ref_node=x.node_tree.nodes[1]), near(n.location), n.width
""",
    "PrincipledBSDFWrapper": """
x = material(); w = M.PrincipledBSDFWrapper(x); w.node_out.name, w.node_principled_bsdf.name, w.node_normalmap, w.node_texcoords, values(w), sorted(w._grid_locations)
w.roughness = .5
w = M.PrincipledBSDFWrapper(x, is_readonly=False); w.base_color = (2, .5, -1); w.specular = .3; w.specular_tint = (.1, .2, .3); w.roughness = .7; w.metallic = 3; w.ior = 1.2; w.transmission = .4; w.alpha = .6; w.emission_color = (4, 5, 6); w.emission_strength = 9; w.normalmap_strength = 20; values(w), tree(x)
near(x.diffuse_color), round(x.roughness, 5), round(x.metallic, 5), round(x.specular_intensity, 5)
y = material("E", True); v = M.PrincipledBSDFWrapper(y); v.node_out, v.node_principled_bsdf, near(v.base_color), values(v)[1:], v.base_color_texture, v.normalmap_texture, tree(y)
v = M.PrincipledBSDFWrapper(y, is_readonly=False); values(v), tree(y), v.node_texcoords.label, tree(y)
""",
    "ShaderImageTextureWrapper": """
x = material(); w = M.PrincipledBSDFWrapper(x); t = w.base_color_texture; t is w.base_color_texture, t.image, t.projection, t.texcoords, t.extension, near(t.translation), near(t.rotation), near(t.scale), t.node_image, t.has_mapping_node(), t.node_mapping
i = D.images.new("Img", 4, 4); w = M.PrincipledBSDFWrapper(x, is_readonly=False); t = w.base_color_texture; t.image = i; t.projection = "BOX"; t.extension = "CLIP"; t.image.name, t.projection, t.extension, t.texcoords, tree(x)
t.translation = (1, 2, 3); t.rotation = (.1, .2, .3); t.scale = (2, 2, 2); t.texcoords = "Generated"; near(t.translation), near(t.rotation), near(t.scale), t.texcoords, t.has_mapping_node(), tree(x)
r = w.roughness_texture; r.image = i; r.image.name, r.image.colorspace_settings.name, i.colorspace_settings.name, len(D.images), tree(x)
a = w.alpha_texture; a.image = i; a.image.name, x.surface_render_method, x.use_transparency_overlap, tree(x)[1]
n = w.normalmap_texture; n.image = i; n.image.name, n.image.colorspace_settings.is_data, w.node_normalmap.name, tree(x)
m = w.metallic_texture; m.copy_from(t); m.image.name, m.projection, m.texcoords, near(m.scale), tree(x)
[(k, getattr(w, k + "_texture").node_image.name, near(getattr(w, k + "_texture").node_image.location)) for k in TEXTURES], tree(x)[1]
v = M.PrincipledBSDFWrapper(x); [(k, getattr(v, k + "_texture").image and getattr(v, k + "_texture").image.name, getattr(v, k + "_texture").texcoords) for k in TEXTURES], values(v)
""",
}
