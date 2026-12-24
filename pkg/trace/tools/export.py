# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes a Blender scene as the plain numbers pkg/trace takes, and renders it with the real Cycles.

The numbers are worked out the way Blender hands a scene to Cycles: intern/cycles/blender/camera.cpp,
light.cpp, mesh.cpp, object.cpp and sync.cpp of Blender 5.3.1.
"""
import math
import os
import struct
import sys
import tempfile
import time
import zlib

import bpy
import numpy as np

F = np.float32
PASSES = {
    "Combined": 0, "Depth": 1, "Position": 2, "Normal": 3, "UV": 5, "Object Index": 6, "Material Index": 7, "Mist": 8,
    "Emission": 9, "Environment": 10, "Ambient Occlusion": 11, "Diffuse Color": 12, "Glossy Color": 13,
    "Transmission Color": 14, "Diffuse Direct": 15, "Diffuse Indirect": 16, "Glossy Direct": 17, "Glossy Indirect": 18,
    "Transmission Direct": 19, "Transmission Indirect": 20, "Volume Direct": 21, "Volume Indirect": 22, "Shadow Catcher": 23,
    "Debug Sample Count": 25,
}
PATTERNS = {"SOBOL_BURLEY": 0, "TABULATED_SOBOL": 1, "BLUE_NOISE": 2, "BLUE_NOISE_FIRST": 3, "BLUE_NOISE_ROUND": 4, "AUTOMATIC": 2}
FILTERS = {"BOX": 0, "GAUSSIAN": 1, "BLACKMAN_HARRIS": 2}
materials = {}


def num(x):
    if isinstance(x, (bool, np.bool_)):
        return "1" if x else "0"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    return "%.9g" % F(x)


def nums(xs):
    return " ".join(num(x) for x in xs)


def flat(m):
    """The first three rows of a matrix."""
    return [m[r][c] for r in range(3) for c in range(4)]


# Materials: each one is made in Blender and noted for pkg/trace at the same time.

def new_material(name, basic, build, kind="material"):
    if kind == "world":
        owner = bpy.data.worlds.new(name)
    else:
        owner = bpy.data.materials.new(name)
    owner.use_nodes = True
    tree = owner.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputWorld" if kind == "world" else "ShaderNodeOutputMaterial")
    build(tree, out)
    materials[owner] = basic
    return owner


def node(tree, kind, **inputs):
    n = tree.nodes.new(kind)
    for name, value in inputs.items():
        n.inputs[name].default_value = value
    return n


def rgba(c):
    return (c[0], c[1], c[2], 1.0)


def diffuse(c):
    return new_material("diffuse", "diffuse " + nums(c), lambda t, o: t.links.new(node(t, "ShaderNodeBsdfDiffuse", Color=rgba(c), Roughness=0.0).outputs[0], o.inputs["Surface"]))


def mirror_node(t, c):
    n = node(t, "ShaderNodeBsdfAnisotropic", Color=rgba(c), Roughness=0.0)
    n.distribution = "GGX"
    return n


def mirror(c):
    return new_material("mirror", "mirror " + nums(c), lambda t, o: t.links.new(mirror_node(t, c).outputs[0], o.inputs["Surface"]))


def emission(c, strength=1.0, sampling="AUTO"):
    m = new_material("emission", "emission %s %s" % (nums([F(x) * F(strength) for x in c]), {"AUTO": 4, "NONE": 0, "FRONT": 1, "BACK": 2, "FRONT_BACK": 3}[sampling]),
                     lambda t, o: t.links.new(node(t, "ShaderNodeEmission", Color=rgba(c), Strength=strength).outputs[0], o.inputs["Surface"]))
    m.cycles.emission_sampling = sampling
    return m


def transparent(c):
    return new_material("transparent", "transparent " + nums(c), lambda t, o: t.links.new(node(t, "ShaderNodeBsdfTransparent", Color=rgba(c)).outputs[0], o.inputs["Surface"]))


def holdout():
    return new_material("holdout", "holdout", lambda t, o: t.links.new(node(t, "ShaderNodeHoldout").outputs[0], o.inputs["Surface"]))


def mix(t, a, b, fac):
    n = t.nodes.new("ShaderNodeMixShader")
    n.inputs[0].default_value = fac
    t.links.new(a.outputs[0], n.inputs[1])
    t.links.new(b.outputs[0], n.inputs[2])
    return n


def diffuse_mirror(c, m, fac):
    return new_material("diffuse_mirror", "diffuse_mirror %s %s %s" % (nums(c), nums(m), num(fac)),
                        lambda t, o: t.links.new(mix(t, node(t, "ShaderNodeBsdfDiffuse", Color=rgba(c), Roughness=0.0), mirror_node(t, m), fac).outputs[0], o.inputs["Surface"]))


def cutout(c, fac):
    return new_material("cutout", "cutout %s %s" % (nums(c), num(fac)),
                        lambda t, o: t.links.new(mix(t, node(t, "ShaderNodeBsdfTransparent", Color=(1, 1, 1, 1)), node(t, "ShaderNodeBsdfDiffuse", Color=rgba(c), Roughness=0.0), fac).outputs[0], o.inputs["Surface"]))


def fog(scatter, absorb, g=0.0, name="fog", kind="material", sampling="MULTIPLE_IMPORTANCE", glow=(0, 0, 0)):
    """Grey scattering and absorption, so that colour and density are the same number."""
    def build(t, o):
        s = node(t, "ShaderNodeVolumeScatter", Color=(1, 1, 1, 1), Density=scatter, Anisotropy=g)
        a = node(t, "ShaderNodeVolumeAbsorption", Color=(0, 0, 0, 1), Density=absorb)
        n = t.nodes.new("ShaderNodeAddShader")
        t.links.new(s.outputs[0], n.inputs[0])
        t.links.new(a.outputs[0], n.inputs[1])
        if any(glow):
            e = node(t, "ShaderNodeEmission", Color=rgba(glow), Strength=1)
            both = t.nodes.new("ShaderNodeAddShader")
            t.links.new(n.outputs[0], both.inputs[0])
            t.links.new(e.outputs[0], both.inputs[1])
            n = both
        t.links.new(n.outputs[0], o.inputs["Volume"])
    method = {"DISTANCE": 0, "EQUIANGULAR": 1, "MULTIPLE_IMPORTANCE": 2}[sampling]
    basic = "fog %s %s %s %s %d" % (nums([scatter] * 3), nums([absorb] * 3), nums(glow), num(g), method)
    owner = new_material(name, basic, build, kind)
    owner.cycles.volume_sampling = sampling
    return owner


def world(c, strength=1.0):
    return new_material("world", "emission %s 0" % nums([F(x) * F(strength) for x in c]),
                        lambda t, o: t.links.new(node(t, "ShaderNodeBackground", Color=rgba(c), Strength=strength).outputs[0], o.inputs["Surface"]), "world")


def beam_world(c, towards, power, strength=1.0):
    d = np.array(towards, F) / F(np.linalg.norm(np.array(towards, F)))

    def build(t, o):
        at = t.nodes.new("ShaderNodeTexCoord")
        dot = t.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        dot.inputs[1].default_value = [float(x) for x in d]
        t.links.new(at.outputs["Generated"], dot.inputs[0])
        most = t.nodes.new("ShaderNodeMath")
        most.operation = "MAXIMUM"
        most.inputs[1].default_value = 0.0
        t.links.new(dot.outputs["Value"], most.inputs[0])
        p = t.nodes.new("ShaderNodeMath")
        p.operation = "POWER"
        p.inputs[1].default_value = power
        t.links.new(most.outputs[0], p.inputs[0])
        s = t.nodes.new("ShaderNodeMath")
        s.operation = "MULTIPLY"
        s.inputs[1].default_value = strength
        t.links.new(p.outputs[0], s.inputs[0])
        bg = node(t, "ShaderNodeBackground", Color=rgba(c))
        t.links.new(s.outputs[0], bg.inputs["Strength"])
        t.links.new(bg.outputs[0], o.inputs["Surface"])
    return new_material("beam", "beam %s %s %s" % (nums([F(x) * F(strength) for x in c]), nums(d), num(power)), build, "world")


class Writer:
    def __init__(self):
        self.lines = []
        self.shaders = {}
        self.meshes = {}
        self.data = {}

    def line(self, key, *values):
        self.lines.append((key + " " + " ".join(v if isinstance(v, str) else num(v) for v in values)).strip())

    def shader(self, owner):
        if owner not in self.shaders:
            self.shaders[owner] = len(self.shaders)
            self.line("material", materials.get(owner, "diffuse 0.8 0.8 0.8") if owner is not None else "diffuse 0.8 0.8 0.8")
        return self.shaders[owner]


def camera(w, scene):
    r = scene.render
    ob = scene.camera
    cam = ob.data
    width = int(r.resolution_x * r.resolution_percentage / 100)
    height = int(r.resolution_y * r.resolution_percentage / 100)
    xr, yr = F(width) * F(r.pixel_aspect_x), F(height) * F(r.pixel_aspect_y)
    wide = xr > yr if cam.sensor_fit == "AUTO" else cam.sensor_fit == "HORIZONTAL"
    sensor = F(cam.sensor_height if cam.sensor_fit == "VERTICAL" else cam.sensor_width)
    ratio = xr / yr if wide else yr / xr
    aspect = [ratio, F(1)] if wide else [F(1), ratio]
    if cam.type == "ORTHO":
        s = F(cam.ortho_scale) / (ratio * F(2))
        aspect = [a * s for a in aspect]
        ratio = F(cam.ortho_scale) / F(2)
    fov = F(2) * F(math.atan(F(0.5) * sensor * (F(1) / F(cam.lens)) * (F(1) / ratio)))
    shift = [F(cam.shift_x), F(cam.shift_y)]
    if cam.type == "PANO":
        plane = [shift[0], F(1) + shift[0], shift[1], F(1) + shift[1]]
    else:
        d = [F(2) * ratio * s for s in shift]
        plane = [-aspect[0] + d[0], aspect[0] + d[0], -aspect[1] + d[1], aspect[1] + d[1]]
    if cam.type == "PERSP":
        w.line("lens", "perspective", fov)
    elif cam.type == "ORTHO":
        w.line("lens", "orthographic")
    else:
        p = cam.panorama_type
        if p == "EQUIRECTANGULAR":
            w.line("lens", "equirectangular", cam.latitude_min, cam.latitude_max, cam.longitude_min, cam.longitude_max)
        elif p == "FISHEYE_EQUIDISTANT":
            w.line("lens", "fisheye_equidistant", cam.fisheye_fov)
        elif p == "FISHEYE_EQUISOLID":
            w.line("lens", "fisheye_equisolid", cam.fisheye_fov, cam.fisheye_lens)
        elif p == "FISHEYE_LENS_POLYNOMIAL":
            w.line("lens", "fisheye_polynomial", cam.fisheye_fov, *[getattr(cam, "fisheye_polynomial_k%d" % i) for i in range(5)])
        elif p == "MIRRORBALL":
            w.line("lens", "mirror_ball")
        elif p == "EQUIANGULAR_CUBEMAP_FACE":
            w.line("lens", "cubemap_face")
        else:
            rad = F(cam.central_cylindrical_radius)
            w.line("lens", "central_cylindrical", cam.central_cylindrical_range_u_min, cam.central_cylindrical_range_u_max,
                   F(cam.central_cylindrical_range_v_min) / rad, F(cam.central_cylindrical_range_v_max) / rad)
        if xr > yr if cam.sensor_fit == "AUTO" else cam.sensor_fit == "HORIZONTAL":
            w.line("sensor", sensor, sensor * yr / xr)
        else:
            w.line("sensor", sensor * xr / yr, sensor)
    w.line("size", width, height)
    w.line("viewplane", *plane)
    w.line("clip", cam.clip_start, cam.clip_end)
    if cam.dof.use_dof:
        stop = max(cam.dof.aperture_fstop, 1e-5)
        size = F(1) / (F(2) * F(stop)) if cam.type == "ORTHO" else F(cam.lens) * F(1e-3) / (F(2) * F(stop))
        w.line("aperture", size, cam.dof.focus_distance, cam.dof.aperture_blades, cam.dof.aperture_rotation, cam.dof.aperture_ratio)


def camera_matrix(ob):
    m = np.array(ob.matrix_world, F)
    cam = ob.data
    if cam.type == "PANO":
        if cam.panorama_type == "MIRRORBALL":
            t = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], F)
        else:
            t = np.array([[0, -1, 0, 0], [0, 0, 1, 0], [-1, 0, 0, 0], [0, 0, 0, 1]], F)
    else:
        t = np.diag(np.array([1, 1, -1, 1], F))
    m = m @ t
    for c in range(3):
        m[:3, c] /= F(np.linalg.norm(m[:3, c]))
    return m


def write_mesh(w, me):
    me.calc_loop_triangles()
    n = len(me.vertices)
    co = np.empty(n * 3, F)
    me.vertices.foreach_get("co", co)
    tris = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tris)
    w.line("mesh")
    w.line("positions", nums(co))
    w.line("corner_verts", nums(tris))
    mats = np.empty(len(me.loop_triangles), np.int32)
    me.loop_triangles.foreach_get("material_index", mats)
    if mats.any():
        w.line("face_material", nums(mats))
    smooth = [t.use_smooth for t in me.loop_triangles]
    if any(smooth):
        w.line("smooth", nums(smooth))
        if me.normals_domain == "CORNER":
            loops = [l for t in me.loop_triangles for l in t.loops]
            w.line("corner_normals", nums([x for l in loops for x in me.corner_normals[l].vector]))
        else:
            w.line("vertex_normals", nums([x for v in me.vertex_normals for x in v.vector]))
    uv = me.uv_layers.active
    if uv:
        w.line("uv", nums([x for t in me.loop_triangles for l in t.loops for x in uv.uv[l].vector]))


def moved_positions(w, name, scene, at, base):
    """`position_motion` lines when the points themselves move over the shutter time."""
    def read(t):
        ob = bpy.data.objects[name].evaluated_get(at(t))
        co = np.empty(len(ob.data.vertices) * 3, F)
        ob.data.vertices.foreach_get("co", co)
        n = [x for v in ob.data.vertex_normals for x in v.vector]
        return co, n
    ends = [read(-1.0), read(1.0)]
    if any((e[0] != base).any() for e in ends):
        for co, n in ends:
            w.line("position_motion", nums(co))
            w.line("normal_motion", nums(n))
    at(0.0)


def write_curves(w, data, shape):
    pos = data.attributes["position"].data
    rad = data.attributes.get("radius")
    w.line("curves", {"RIBBONS": "ribbon", "THICK": "thick", "THICK_LINEAR": "linear"}[shape])
    w.line("positions", nums([x for p in pos for x in p.vector]))
    w.line("radius", nums([p.value for p in rad.data] if rad else [0.005] * len(pos)))
    w.line("offsets", nums([c.first_point_index for c in data.curves] + [len(pos)]))


def write_points(w, data):
    pos = data.attributes["position"].data
    rad = data.attributes.get("radius")
    w.line("points")
    w.line("positions", nums([x for p in pos for x in p.vector]))
    w.line("radius", nums([p.value for p in rad.data] if rad else [0.01] * len(pos)))


def write_light(w, la):
    kind = la.type
    if kind == "POINT":
        w.line("light", "point", la.shadow_soft_size, la.use_soft_falloff)
    elif kind == "SPOT":
        w.line("light", "spot", la.shadow_soft_size, la.use_soft_falloff, la.spot_size, la.spot_blend)
    elif kind == "SUN":
        w.line("light", "sun", la.angle)
    else:
        v = la.size if la.shape in {"SQUARE", "DISK"} else la.size_y
        w.line("light", "area", la.size, v, la.shape in {"DISK", "ELLIPSE"}, la.spread, la.cycles.is_portal)
    s = F(la.energy) * F(2.0 ** la.exposure)
    w.line("light_color", *[F(c) * s for c in la.color])
    w.line("light_flags", la.use_shadow, la.cycles.use_multiple_importance_sampling, la.normalize, la.cycles.max_bounces)


def visibility(ob):
    f = 0
    for bit, name in ((1, "visible_camera"), (2, "visible_transmission"), (4, "visible_diffuse"), (8, "visible_glossy"), (16, "visible_volume_scatter"), (96, "visible_shadow")):
        if getattr(ob, name):
            f |= bit
    return f


def linking(dg):
    """Light and shadow sets as Blender numbers them: one bit a distinct set of lights, kept in the runtime data that
    Python cannot see, so worked out the same way here (blenkernel light_linking and depsgraph's light_linking.cc)."""
    out = {}
    for kind in ("receiver", "blocker"):
        sets = {}
        for ob in dg.objects:
            c = getattr(ob.original.light_linking, kind + "_collection") if ob.original.light_linking else None
            if c is not None:
                sets.setdefault(c.name, []).append(ob.original.name)
        out[kind] = sets
    return out


def link_sets(w, links, ob):
    if not links["receiver"] and not links["blocker"]:
        return
    row = []
    for kind in ("receiver", "blocker"):
        sets = links[kind]
        # Which collections (by order of appearance) each object is in decides its set number; 0 is "in none".
        combos = {(): 0}
        for name in [o.name for o in bpy.context.scene.objects]:
            combo = tuple(c for c in sets if name in bpy.data.collections[c].objects)
            if combo not in combos:
                combos[combo] = len(combos)
        mine = getattr(ob.light_linking, kind + "_collection") if ob.light_linking else None
        mask = 0xFFFFFFFFFFFFFFFF
        if mine is not None:
            mask = 0
            for combo, i in combos.items():
                if mine.name in combo:
                    mask |= 1 << i
        combo = tuple(c for c in sets if ob.name in bpy.data.collections[c].objects)
        row += [mask >> 32, mask & 0xFFFFFFFF, combos[combo]]
    w.line("light_sets", *row)


def frame_times(scene, steps):
    return [(2.0 * i / (steps - 1) - 1.0) for i in range(steps)]


def settings(w, scene):
    c = scene.cycles
    r = scene.render
    vl = scene.view_layers[0]
    w.line("sampling", c.samples, c.seed, PATTERNS[c.sampling_pattern], c.scrambling_distance)
    w.line("filter", FILTERS[c.pixel_filter_type], 1.0 if c.pixel_filter_type == "BOX" else c.filter_width, c.film_exposure)
    w.line("bounces", c.min_light_bounces, c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.volume_bounces,
           c.min_transparent_bounces, c.transparent_max_bounces)
    w.line("clamp", c.sample_clamp_direct, c.sample_clamp_indirect, c.blur_glossy)
    w.line("lights", c.use_light_tree, c.light_sampling_threshold)
    w.line("adaptive", c.use_adaptive_sampling, c.adaptive_threshold, c.adaptive_min_samples)
    if c.use_fast_gi:
        w.line("fast_gi", c.ao_bounces_render)
    g = scene.world.light_settings
    w.line("ao", g.ao_factor, g.distance, 0.0)
    m = scene.world.mist_settings
    w.line("mist", m.start, m.depth, {"QUADRATIC": 2.0, "LINEAR": 1.0, "INVERSE_QUADRATIC": 0.5}[m.falloff])
    w.line("alpha_threshold", vl.cycles.pass_alpha_threshold if hasattr(vl.cycles, "pass_alpha_threshold") else vl.pass_alpha_threshold)
    w.line("transparent", r.film_transparent)
    if r.film_transparent and c.film_transparent_glass:
        w.line("transparent_glass", c.film_transparent_roughness)
    w.line("volume", c.volume_biased, c.volume_max_steps, c.volume_step_rate)


def scene_text():
    scene = bpy.context.scene
    w = Writer()
    camera(w, scene)
    settings(w, scene)
    blur = scene.render.use_motion_blur
    frame = scene.frame_current
    shutter = scene.render.motion_blur_shutter
    if blur:
        w.line("shutter", shutter)
        if scene.cycles.rolling_shutter_type != "NONE":
            w.line("rolling_shutter", scene.cycles.rolling_shutter_duration)

    def at(t):
        f = frame + t * 0.5 * shutter
        scene.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
        dg = bpy.context.evaluated_depsgraph_get()
        return dg

    dg = at(0.0)
    w.line("camera_transform", nums(np.array(camera_matrix(scene.camera.evaluated_get(dg)))[:3].flatten()))
    worlds = scene.world
    wmat = w.shader(worlds)
    if worlds in materials and materials[worlds].startswith("fog"):
        w.line("world_volume", wmat)
    w.line("world", wmat)
    vis = worlds.cycles_visibility if hasattr(worlds, "cycles_visibility") else None
    if vis is not None:
        f = 96
        for bit, name in ((1, "camera"), (2, "transmission"), (4, "diffuse"), (8, "glossy"), (16, "scatter")):
            if getattr(vis, name):
                f |= bit
        w.line("world_visibility", f)
    deforming = []
    links = linking(dg)
    moving = {}
    if blur:
        steps = 3
        for i, t in enumerate(frame_times(scene, steps)):
            d = at(t)
            for inst in d.object_instances:
                key = (inst.object.original.name, tuple(inst.persistent_id) if inst.is_instance else ())
                moving.setdefault(key, []).append(np.array(inst.matrix_world, F)[:3].flatten())
            moving.setdefault("camera", []).append(np.array(camera_matrix(scene.camera.evaluated_get(d)))[:3].flatten())
        dg = at(0.0)
        if any((m != moving["camera"][0]).any() for m in moving["camera"]):
            w.line("camera_motion", nums(np.concatenate(moving["camera"])))
    white = bpy.data.materials.get("light white")
    if white is None:
        white = emission((1, 1, 1))
        white.name = "light white"
        materials[white] = "emission 1 1 1 0"
    for inst in dg.object_instances:
        if not inst.show_self:
            continue
        ob = inst.object
        if ob.type not in {"MESH", "LIGHT", "CURVES", "POINTCLOUD"} or visibility(ob) == 0:
            continue
        data = ob.data
        key = data.original.name + ob.type if data.original else data.name
        key = (key, data.as_pointer() if ob.type == "MESH" else 0)
        if ob.type == "LIGHT":
            slots = [w.shader(white)]
        else:
            slots = [w.shader(s.material.original if s.material else None) for s in ob.material_slots] or [w.shader(None)]
        if key not in w.data:
            w.data[key] = len(w.data)
            if ob.type == "MESH":
                write_mesh(w, data)
                if blur and ob.original.data.shape_keys:
                    deforming.append((ob.original.name, len(w.lines)))
            elif ob.type == "LIGHT":
                write_light(w, data)
                w.line("light_shader", slots[0])
            elif ob.type == "CURVES":
                write_curves(w, data, scene.cycles_curves.shape)
            else:
                write_points(w, data)
        w.line("object", w.data[key])
        w.line("transform", nums(np.array(inst.matrix_world, F)[:3].flatten()))
        w.line("shaders", *slots)
        orig = ob.original
        w.line("visibility", visibility(orig))
        if orig.is_holdout:
            w.line("is_holdout")
        if orig.is_shadow_catcher:
            w.line("is_shadow_catcher")
        if orig.cycles.shadow_terminator_geometry_offset if hasattr(orig.cycles, "shadow_terminator_geometry_offset") else orig.shadow_terminator_geometry_offset:
            w.line("terminator", orig.shadow_terminator_shading_offset, orig.shadow_terminator_geometry_offset)
        if orig.pass_index:
            w.line("pass_id", orig.pass_index)
        link_sets(w, links, orig)
        k = (orig.name, tuple(inst.persistent_id) if inst.is_instance else ())
        if blur and any((m != moving[k][0]).any() for m in moving[k]):
            w.line("motion", nums(np.concatenate(moving[k])))
    # Reading other times frees the meshes the loop above looks at, so this comes last.
    for name, where in reversed(deforming):
        ob = bpy.data.objects[name].evaluated_get(at(0.0))
        base = np.empty(len(ob.data.vertices) * 3, F)
        ob.data.vertices.foreach_get("co", base)
        keep, w.lines = w.lines, []
        moved_positions(w, name, scene, at, base)
        w.lines = keep[:where] + w.lines + keep[where:]
    c = worlds.cycles
    if c.sampling_method != "NONE":
        w.line("world_light", 0 if c.sampling_method == "AUTOMATIC" else c.sample_map_resolution, c.max_bounces)
    return "\n".join(w.lines) + "\n"


def render():
    """Renders with Cycles on the CPU and returns {pass name: rows from the bottom up}, and the seconds it took."""
    import OpenImageIO as oiio
    scene = bpy.context.scene
    r = scene.render
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = "MULTI_LAYER_IMAGE"
    r.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    r.image_settings.color_depth = "32"
    r.image_settings.exr_codec = "NONE"
    folder = tempfile.TemporaryDirectory()
    tmp = os.path.join(folder.name, "out.exr")
    r.filepath = tmp
    begin = time.time()
    bpy.ops.render.render(write_still=True)
    took = time.time() - begin
    inp = oiio.ImageInput.open(tmp)
    out = {}
    part = 0
    while inp.seek_subimage(part, 0):
        spec = inp.spec()
        px = inp.read_image(part, 0, 0, spec.nchannels, oiio.FLOAT)[::-1]
        groups = {}
        for i, ch in enumerate(spec.channelnames):
            bits = ch.split(".")
            groups.setdefault(bits[-2], {})[bits[-1].upper()] = i
        for name, chans in groups.items():
            order = [c for c in "RGBA" if c in chans] if "R" in chans else [c for c in "XYZWUVA" if c in chans]
            if set(chans) == {"U", "V", "A"}:
                order = ["U", "V", "A"]
            if len(order) != len(chans):
                raise ValueError(f"Unrecognized EXR channels: {name} {chans}")
            out[name] = np.ascontiguousarray(px[:, :, [chans[c] for c in order]], F)
        part += 1
    inp.close()
    folder.cleanup()
    return out, took


def planes(data):
    """The four bytes of each number in four runs, which packs better."""
    raw = np.frombuffer(data, np.uint8).reshape(-1, 4)
    return zlib.compress(raw.T.tobytes(), 9)


def write_fixture(path, text, passes):
    """TRC1, the length of the packed scene, the scene, then the picture: size, passes, and each pass's rows."""
    keep = [(PASSES[n], a) for n, a in passes.items() if n in PASSES]
    keep.sort(key=lambda p: p[0])
    h, w = keep[0][1].shape[:2]
    image = struct.pack("<4I", 0x31435254, w, h, len(keep))
    for id_, a in keep:
        image += struct.pack("<2I", id_, a.shape[2]) + a.astype("<f4").tobytes()
    scene = zlib.compress(text.encode(), 9)
    with open(path, "wb") as f:
        f.write(b"TRC1" + struct.pack("<I", len(scene)) + scene + planes(image))


def reset(width=36, height=24, samples=16):
    """An empty scene with the settings that make Cycles comparable: no denoising, no adaptive sampling."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials.clear()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    c = scene.cycles
    c.device = "CPU"
    c.samples = samples
    c.use_adaptive_sampling = False
    c.use_denoising = False
    c.sampling_pattern = "TABULATED_SOBOL"
    c.blur_glossy = 0.0
    scene.world = world((0, 0, 0))
    return scene


def add_camera(at, to, lens=50.0, **props):
    from mathutils import Vector
    cam = bpy.data.cameras.new("camera")
    cam.lens = lens
    for k, v in props.items():
        setattr(cam, k, v)
    ob = bpy.data.objects.new("camera", cam)
    ob.location = at
    ob.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob


def add(kind, mat, at=(0, 0, 0), turn=(0, 0, 0), scale=(1, 1, 1), smooth=False, name=None, **args):
    getattr(bpy.ops.mesh, "primitive_%s_add" % kind)(**args)
    ob = bpy.context.object
    ob.location, ob.rotation_euler, ob.scale = at, turn, scale
    if mat is not None:
        ob.data.materials.append(mat)
    if smooth:
        for p in ob.data.polygons:
            p.use_smooth = True
    if name:
        ob.name = name
    return ob


def add_light(kind, energy, at=(0, 0, 0), turn=(0, 0, 0), color=(1, 1, 1), to=None, **props):
    from mathutils import Vector
    la = bpy.data.lights.new("light", kind)
    la.energy = energy
    la.color = color
    mis = props.pop("mis", True)
    portal = props.pop("portal", False)
    for k, v in props.items():
        setattr(la, k, v)
    la.cycles.use_multiple_importance_sampling = mis
    if kind == "AREA":
        la.cycles.is_portal = portal
    ob = bpy.data.objects.new("light", la)
    ob.location = at
    ob.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler() if to else turn
    bpy.context.scene.collection.objects.link(ob)
    return ob


def finish(folder, name):
    os.makedirs(folder, exist_ok=True)
    bpy.context.view_layer.update()
    text = scene_text()
    passes, took = render()
    write_fixture(os.path.join(folder, name + ".trace"), text, passes)
    print("%-28s %6.2f s  %s" % (name, took, " ".join(passes)))
    sys.stdout.flush()
