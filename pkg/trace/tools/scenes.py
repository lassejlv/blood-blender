# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the fixtures: blender --background --python pkg/trace/tools/scenes.py -- FOLDER [NAME ...]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import export as x  # noqa: E402

SCENES = {}


def scene(f):
    SCENES[f.__name__] = f
    return f


def room(samples=16, **size):
    s = x.reset(samples=samples, **size)
    x.add_camera((4.5, -5.0, 3.2), (0, 0, 0.6))
    x.add("plane", x.diffuse((0.7, 0.6, 0.5)), size=12)
    x.add("cube", x.diffuse((0.2, 0.5, 0.8)), at=(-0.9, 0.4, 0.75), turn=(0, 0, 0.5), size=1.5)
    x.add("uv_sphere", x.diffuse((0.8, 0.3, 0.2)), at=(1.0, -0.4, 0.7), radius=0.7, segments=16, ring_count=9, smooth=True)
    return s


def small_map(size=256):
    """The world's importance map, small enough to build in a test. `world_beam` keeps the automatic size."""
    w = bpy.context.scene.world.cycles
    w.sampling_method = "MANUAL"
    w.sample_map_resolution = size


def cycles():
    return bpy.context.scene.cycles


@scene
def world_grey():
    room()
    bpy.context.scene.world = x.world((0.6, 0.7, 0.9))


@scene
def world_beam():
    room()
    bpy.context.scene.world = x.beam_world((1.0, 0.8, 0.5), (0.5, -0.4, 0.7), 40.0, 30.0)


@scene
def world_beam_small():
    world_beam()
    small_map()


@scene
def point_light():
    room()
    x.add_light("POINT", 400, at=(2, -2, 4), shadow_soft_size=0.3)


@scene
def sphere_light():
    room()
    x.add_light("POINT", 400, at=(2, -2, 3), shadow_soft_size=0.8, use_soft_falloff=False)


@scene
def spot_light():
    room()
    x.add_light("SPOT", 900, at=(2, -2, 4), to=(0, 0, 0), shadow_soft_size=0.4, spot_size=0.9, spot_blend=0.3)


@scene
def spot_sphere():
    room()
    x.add_light("SPOT", 900, at=(2, -2, 4), to=(0, 0, 0), shadow_soft_size=0.4, spot_size=0.9, spot_blend=0.3, use_soft_falloff=False)


@scene
def area_light():
    room()
    x.add_light("AREA", 200, at=(2, -2, 3), to=(0, 0, 0), shape="RECTANGLE", size=2.0, size_y=0.7)


@scene
def area_disk():
    room()
    x.add_light("AREA", 200, at=(2, -2, 3), to=(0, 0, 0), shape="ELLIPSE", size=2.0, size_y=0.7, spread=1.2)


@scene
def sun_light():
    room()
    x.add_light("SUN", 3, turn=(0.6, 0.3, 0), angle=0.2)


@scene
def many_lights():
    room()
    import random
    r = random.Random(3)
    for i in range(24):
        at = (r.uniform(-4, 4), r.uniform(-4, 4), r.uniform(1.5, 4))
        kind = ("POINT", "SPOT", "AREA", "POINT", "SUN")[i % 5]
        c = (r.random(), r.random(), r.random())
        if kind == "SUN":
            x.add_light(kind, 0.2, turn=(r.uniform(-1, 1), r.uniform(-1, 1), 0), color=c, angle=0.1)
        elif kind == "AREA":
            x.add_light(kind, 40, at=at, to=(0, 0, 0), color=c, size=0.6)
        else:
            x.add_light(kind, 60, at=at, to=(0, 0, 0), color=c, shadow_soft_size=0.2)
    bpy.context.scene.world = x.world((0.05, 0.05, 0.08))


@scene
def many_lights_flat():
    many_lights()
    cycles().use_light_tree = False


@scene
def glowing_mesh():
    room()
    x.add("torus", x.emission((1.0, 0.6, 0.3), 8.0), at=(0.2, -1.6, 0.4), turn=(0.4, 0.2, 0), major_radius=0.4, minor_radius=0.12, major_segments=16, minor_segments=8)
    x.add("ico_sphere", x.emission((0.3, 0.5, 1.0), 5.0), at=(0.6, 1.2, 2.4), radius=0.3, subdivisions=1)


@scene
def glowing_mesh_flat():
    glowing_mesh()
    cycles().use_light_tree = False


@scene
def glowing_instances():
    room()
    m = x.emission((1.0, 0.8, 0.5), 6.0)
    ob = x.add("ico_sphere", m, at=(-2, -1, 0.5), radius=0.2, subdivisions=1)
    for i in range(6):
        o = bpy.data.objects.new("copy", ob.data)
        o.location = (-1.5 + i * 0.8, -2 + 0.3 * i, 0.4 + 0.3 * i)
        o.rotation_euler = (i, 2 * i, 0)
        o.scale = (1 + 0.2 * i,) * 3
        bpy.context.scene.collection.objects.link(o)


@scene
def mirror_ball():
    room()
    x.add("uv_sphere", x.mirror((0.9, 0.8, 0.6)), at=(0.4, -1.8, 0.5), radius=0.5, segments=20, ring_count=10, smooth=True)
    x.add("plane", x.diffuse_mirror((0.2, 0.2, 0.2), (0.9, 0.9, 0.9), 0.4), at=(0, 2.4, 1.5), turn=(1.4, 0, 0), size=4)
    x.add_light("AREA", 200, at=(2, -2, 4), to=(0, 0, 0), size=1.5)
    bpy.context.scene.world = x.world((0.2, 0.25, 0.3))


@scene
def see_through():
    room()
    x.add("plane", x.cutout((0.2, 0.7, 0.3), 0.5), at=(0.8, -1.0, 2.0), size=1.5)
    x.add("plane", x.transparent((0.9, 0.4, 0.2)), at=(0.2, -1.4, 2.4), size=1.5)
    x.add_light("POINT", 400, at=(1.2, -2.2, 4), shadow_soft_size=0.2)
    x.add_light("SUN", 1, turn=(0.6, 0.3, 0), angle=0.05)


@scene
def instances():
    x.reset()
    x.add_camera((6, -7, 5), (0, 0, 0))
    x.add("plane", x.diffuse((0.7, 0.7, 0.7)), size=20)
    ob = x.add("monkey", x.diffuse((0.8, 0.5, 0.2)), at=(-3, 0, 0.6), smooth=True, size=1.2)
    for i in range(12):
        o = bpy.data.objects.new("copy", ob.data)
        o.location = (-2 + (i % 4) * 1.6, -2 + (i // 4) * 2, 0.7)
        o.rotation_euler = (0.2 * i, 0.1 * i, i)
        o.scale = (1, 1 - 0.03 * i, 0.6 + 0.05 * i)
        bpy.context.scene.collection.objects.link(o)
    x.add_light("SUN", 3, turn=(0.6, 0.3, 0), angle=0.1)
    bpy.context.scene.world = x.world((0.3, 0.4, 0.5))


@scene
def depth_of_field():
    room()
    c = bpy.context.scene.camera.data
    c.dof.use_dof = True
    c.dof.focus_distance = 5.5
    c.dof.aperture_fstop = 0.1
    c.dof.aperture_blades = 5
    c.dof.aperture_rotation = 0.3
    c.dof.aperture_ratio = 1.5
    bpy.context.scene.world = x.world((0.6, 0.7, 0.9))


@scene
def orthographic():
    room(width=24, height=32)
    c = bpy.context.scene.camera.data
    c.type = "ORTHO"
    c.ortho_scale = 6
    c.shift_x = 0.1
    c.dof.use_dof = True
    c.dof.focus_distance = 6
    c.dof.aperture_fstop = 4
    bpy.context.scene.world = x.world((0.6, 0.7, 0.9))


def panorama(kind, **props):
    room()
    ob = bpy.context.scene.camera
    ob.location = (0.2, -2.0, 1.2)
    c = ob.data
    c.type = "PANO"
    c.panorama_type = kind
    for k, v in props.items():
        setattr(c, k, v)
    bpy.context.scene.world = x.beam_world((1.0, 0.8, 0.5), (0.5, -0.4, 0.7), 4.0, 2.0)
    small_map()


@scene
def equirectangular():
    panorama("EQUIRECTANGULAR", latitude_min=-1.2, longitude_max=2.5)


@scene
def fisheye_equidistant():
    panorama("FISHEYE_EQUIDISTANT", fisheye_fov=3.0)


@scene
def fisheye_equisolid():
    panorama("FISHEYE_EQUISOLID", fisheye_fov=3.0, fisheye_lens=10.5)


@scene
def fisheye_polynomial():
    panorama("FISHEYE_LENS_POLYNOMIAL", fisheye_fov=3.0)


@scene
def mirror_ball_camera():
    panorama("MIRRORBALL")


@scene
def cubemap_face():
    panorama("EQUIANGULAR_CUBEMAP_FACE")


@scene
def cylindrical():
    panorama("CENTRAL_CYLINDRICAL")


@scene
def patterns_sobol_burley():
    many_lights()
    bpy.context.preferences.view.show_developer_ui = True
    bpy.context.preferences.experimental.use_cycles_debug = True
    cycles().sampling_pattern = "SOBOL_BURLEY"


@scene
def patterns_blue_noise():
    many_lights()
    cycles().sampling_pattern = "BLUE_NOISE"


@scene
def patterns_blue_noise_first():
    many_lights()
    bpy.context.preferences.view.show_developer_ui = True
    bpy.context.preferences.experimental.use_cycles_debug = True
    cycles().sampling_pattern = "BLUE_NOISE_FIRST"


@scene
def patterns_blue_noise_round():
    many_lights()
    bpy.context.preferences.view.show_developer_ui = True
    bpy.context.preferences.experimental.use_cycles_debug = True
    cycles().samples = 12
    cycles().sampling_pattern = "BLUE_NOISE_ROUND"


@scene
def scrambled():
    many_lights()
    cycles().scrambling_distance = 0.3


@scene
def filter_box():
    point_light()
    cycles().pixel_filter_type = "BOX"


@scene
def filter_gaussian():
    point_light()
    cycles().pixel_filter_type = "GAUSSIAN"
    cycles().filter_width = 3.0
    cycles().film_exposure = 1.7
    cycles().seed = 5


@scene
def portal():
    room()
    x.add_light("AREA", 1, at=(2, -2, 3), to=(0, 0, 0), size=3.0, portal=True)
    bpy.context.scene.world = x.beam_world((1.0, 0.8, 0.5), (0.5, -0.4, 0.7), 4.0, 2.0)
    small_map()


@scene
def no_mis():
    room()
    x.add_light("AREA", 200, at=(2, -2, 3), to=(0, 0, 0), size=2.0, mis=False)
    x.add_light("POINT", 100, at=(-2, -2, 2), shadow_soft_size=0.4, use_shadow=False)


@scene
def visible_lights():
    room()
    for ob in (x.add_light("POINT", 100, at=(1.5, 1.5, 1.6), shadow_soft_size=0.4), x.add_light("AREA", 100, at=(-2, -2, 2), to=(4.5, -5, 3.2), size=1.0)):
        ob.visible_camera = True
    x.add("plane", x.mirror((0.9, 0.9, 0.9)), at=(0, 2.4, 1.5), turn=(1.4, 0, 0), size=4)


@scene
def hidden_from_rays():
    many_lights()
    x.add("plane", x.mirror((0.9, 0.9, 0.9)), at=(0, 2.4, 1.5), turn=(1.4, 0, 0), size=4)
    kinds = ["visible_diffuse", "visible_glossy", "visible_shadow", "visible_camera"]
    for i, ob in enumerate(o for o in bpy.data.objects if o.type in {"LIGHT", "MESH"}):
        if i:
            setattr(ob, kinds[i % 4], False)


@scene
def transparent_film():
    see_through()
    bpy.context.scene.render.film_transparent = True
    x.add("cube", x.holdout(), at=(1.6, 1.2, 0.5), size=1)
    bpy.data.objects["Cube"].is_holdout = True


@scene
def short_paths():
    mirror_ball()
    c = cycles()
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 3, 1, 2
    c.min_light_bounces = 2
    c.sample_clamp_direct, c.sample_clamp_indirect = 0.8, 0.3


@scene
def fast_gi():
    room()
    c = cycles()
    c.use_fast_gi = True
    c.ao_bounces_render = 1
    bpy.context.scene.world = x.world((0.6, 0.7, 0.9))
    bpy.context.scene.world.light_settings.ao_factor = 0.8
    bpy.context.scene.world.light_settings.distance = 2.0


@scene
def terminator():
    room()
    ob = x.add("uv_sphere", x.diffuse((0.8, 0.8, 0.8)), at=(0.4, -1.8, 0.6), radius=0.6, segments=10, ring_count=6, smooth=True)
    ob.shadow_terminator_geometry_offset = 0.6
    ob.shadow_terminator_shading_offset = 0.5
    x.add_light("POINT", 300, at=(2.5, -0.5, 1.5), shadow_soft_size=0.05)


@scene
def corner_normals():
    room()
    ob = x.add("cylinder", x.diffuse((0.7, 0.7, 0.8)), at=(0.4, -1.8, 0.6), radius=0.5, depth=1.2, vertices=16, smooth=True)
    for e in ob.data.edges:
        a, b = (ob.data.vertices[i].co for i in e.vertices)
        e.use_edge_sharp = abs(a.z - b.z) < 0.01
    ob.scale = (-1.0, 1.0, 0.8)
    copy = bpy.data.objects.new("copy", ob.data)
    copy.location = (-1.6, -1.6, 0.6)
    copy.scale = (0.6, -1.2, 1.0)
    bpy.context.scene.collection.objects.link(copy)
    x.add_light("POINT", 300, at=(2.5, -2.5, 2.5), shadow_soft_size=0.3)


@scene
def shadow_catcher():
    room()
    bpy.data.objects["Plane"].is_shadow_catcher = True
    x.add_light("AREA", 200, at=(2, -2, 3), to=(0, 0, 0), size=1.0)
    bpy.context.scene.world = x.world((0.3, 0.35, 0.4))


@scene
def shadow_catcher_transparent():
    shadow_catcher()
    bpy.context.scene.render.film_transparent = True


@scene
def shadow_catcher_pass():
    shadow_catcher()
    bpy.context.scene.view_layers[0].cycles.use_pass_shadow_catcher = True


@scene
def adaptive():
    many_lights()
    c = cycles()
    c.samples = 256
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.05
    bpy.context.scene.view_layers[0].cycles.pass_debug_sample_count = True


@scene
def passes():
    see_through()
    x.add("uv_sphere", x.mirror((0.9, 0.8, 0.6)), at=(0.4, -1.8, 0.5), radius=0.5, segments=20, ring_count=10, smooth=True)
    x.add("ico_sphere", x.emission((0.3, 0.5, 1.0), 5.0), at=(0.6, 1.2, 2.4), radius=0.3, subdivisions=1)
    bpy.context.scene.world = x.world((0.3, 0.35, 0.4))
    v = bpy.context.scene.view_layers[0]
    for n in ("z", "position", "normal", "uv", "object_index", "material_index", "mist", "emit", "environment", "ambient_occlusion",
              "diffuse_direct", "diffuse_indirect", "diffuse_color", "glossy_direct", "glossy_indirect", "glossy_color",
              "transmission_direct", "transmission_indirect", "transmission_color"):
        setattr(v, "use_pass_" + n, True)
    bpy.context.scene.world.mist_settings.start = 3
    bpy.context.scene.world.mist_settings.depth = 9
    for i, ob in enumerate(bpy.data.objects):
        ob.pass_index = i + 1


def curls(shape):
    import math
    room()
    bpy.context.scene.cycles_curves.shape = shape
    data = bpy.data.hair_curves.new("curls")
    n, k = 40, 7
    data.add_curves([k] * n)
    for c in range(n):
        for i in range(k):
            t = i / (k - 1)
            a = c * 0.9
            p = data.curves[c].points[i]
            p.position = (1.3 * math.cos(a) * (0.3 + t * 0.5) + 0.1 * math.sin(6 * t + c), -1.6 + 0.9 * math.sin(a) * (0.3 + t * 0.5), 0.05 + 1.6 * t - 0.5 * t * t)
            p.radius = 0.05 * (1.05 - t)
    data.materials.append(x.diffuse((0.8, 0.5, 0.2)))
    ob = bpy.data.objects.new("curls", data)
    bpy.context.scene.collection.objects.link(ob)
    x.add_light("AREA", 200, at=(2, -2, 4), to=(0, 0, 0), size=1.0)
    bpy.context.scene.world = x.world((0.3, 0.35, 0.4))
    return ob


@scene
def curves_ribbon():
    curls("RIBBONS")


@scene
def curves_thick():
    curls("THICK")


@scene
def curves_linear():
    curls("THICK_LINEAR")


@scene
def curves_inside():
    """Looks into the open end of a thick strand."""
    x.reset()
    x.add_camera((0, -3, 0.8), (0, 0, 0), lens=30)
    cycles_curves = bpy.context.scene.cycles_curves
    cycles_curves.shape = "THICK"
    data = bpy.data.hair_curves.new("tube")
    data.add_curves([4])
    for i in range(4):
        data.curves[0].points[i].position = (0.0, -1.0 + i * 0.8, 0.0)
        data.curves[0].points[i].radius = 0.8
    data.materials.append(x.diffuse((1.0, 0.5, 0.2)))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("tube", data))
    bpy.context.scene.world = x.world((0.6, 0.7, 0.9))


def balls():
    room()
    import random
    r = random.Random(5)
    data = bpy.data.pointclouds.new("balls")
    data.resize(60)
    if "radius" not in data.attributes:
        data.attributes.new("radius", "FLOAT", "POINT")
    for i in range(60):
        data.attributes["position"].data[i].vector = (r.uniform(-1.5, 2), r.uniform(-2.5, -1), r.uniform(0, 1.5))
        data.attributes["radius"].data[i].value = r.uniform(0.03, 0.15)
    data.materials.append(x.diffuse((0.3, 0.8, 0.4)))
    ob = bpy.data.objects.new("balls", data)
    bpy.context.scene.collection.objects.link(ob)
    x.add_light("AREA", 200, at=(2, -2, 4), to=(0, 0, 0), size=1.0)
    return ob


@scene
def points():
    balls()


@scene
def points_scaled():
    balls().scale = (1.0, 1.0, 1.0)
    bpy.data.objects["balls"].rotation_euler = (0.1, 0.2, 0.3)
    bpy.data.objects["balls"].scale = (1.3, 1.3, 1.3)


def blur():
    s = bpy.context.scene
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = 0.8
    s.frame_set(2)


def move(ob, **ends):
    for prop, (a, b) in ends.items():
        for f, v in ((1, a), (3, b)):
            setattr(ob, prop, v)
            ob.keyframe_insert(prop, frame=f)
    action = ob.animation_data.action
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for c in bag.fcurves:
                    for k in c.keyframe_points:
                        k.interpolation = "LINEAR"


@scene
def motion_objects():
    point_light()
    move(bpy.data.objects["Cube"], location=((-1.6, 0.4, 0.75), (-0.2, 0.4, 1.0)), rotation_euler=((0, 0, 0), (0.3, 0.2, 1.2)))
    move(bpy.data.objects["Sphere"], scale=((1, 1, 1), (1.4, 0.8, 1.2)))
    blur()


@scene
def motion_camera():
    point_light()
    move(bpy.context.scene.camera, location=((4.0, -5.0, 3.0), (5.0, -5.0, 3.4)))
    blur()


@scene
def rolling_shutter():
    motion_camera()
    cycles().rolling_shutter_type = "TOP"
    cycles().rolling_shutter_duration = 0.2


@scene
def motion_deform():
    point_light()
    ob = bpy.data.objects["Sphere"]
    ob.shape_key_add(name="base")
    k = ob.shape_key_add(name="wave")
    for i, v in enumerate(ob.data.vertices):
        k.data[i].co = v.co * (1.3 + 0.2 * (i % 3)) if v.co.z > 0 else v.co
    k.value = 0.0
    k.keyframe_insert("value", frame=1)
    k.value = 1.0
    k.keyframe_insert("value", frame=3)
    blur()


@scene
def light_linking():
    room()
    a = x.add_light("AREA", 150, at=(2, -2, 3), to=(0, 0, 0), size=1.0, color=(1, 0.5, 0.3))
    b = x.add_light("POINT", 150, at=(-2, -2, 3), shadow_soft_size=0.4, color=(0.3, 0.5, 1))
    c = x.add("ico_sphere", x.emission((0.4, 1.0, 0.5), 10.0), at=(1.6, 1.0, 2.2), radius=0.3, subdivisions=1)

    def group(name, *obs):
        g = bpy.data.collections.new(name)
        for o in obs:
            g.objects.link(o)
        return g
    cube, ball, floor = (bpy.data.objects[n] for n in ("Cube", "Sphere", "Plane"))
    a.light_linking.receiver_collection = group("on cube and floor", cube, floor)
    b.light_linking.blocker_collection = group("only ball blocks", ball)
    c.light_linking.blocker_collection = group("only cube blocks", cube)
    bpy.context.scene.world = x.world((0.05, 0.05, 0.05))


@scene
def absorption():
    point_light()
    x.add("cube", x.fog(0, 0.45), at=(0, 0, 1.4), size=3.4)


@scene
def absorption_inside():
    point_light()
    x.add("cube", x.fog(0, 0.35), at=(4.5, -5.0, 3.2), size=3)


def mist(method, biased, samples=64):
    s = x.reset(width=24, height=16, samples=samples)
    x.add_camera((4.5, -5.0, 3.2), (0, 0, 0.6))
    x.add("plane", x.diffuse((0.7, 0.6, 0.5)), size=12)
    x.add("cube", x.fog(0.4, 0.1, 0.25, sampling=method), at=(0, 0, 1.55), size=2.8)
    x.add_light("POINT", 180, at=(2, -2, 3), shadow_soft_size=0.2)
    s.world = x.world((0.1, 0.15, 0.2))
    s.cycles.volume_biased = biased
    s.cycles.volume_bounces = 2
    s.view_layers[0].cycles.use_pass_volume_direct = True
    s.view_layers[0].cycles.use_pass_volume_indirect = True


@scene
def fog_distance():
    mist("DISTANCE", True)


@scene
def fog_angular():
    mist("EQUIANGULAR", True)


@scene
def fog_mis():
    mist("MULTIPLE_IMPORTANCE", True)


@scene
def fog_analytic():
    mist("MULTIPLE_IMPORTANCE", False, 1024)


@scene
def fog_emission():
    s = x.reset()
    x.add_camera((0, -5, 0), (0, 0, 0))
    x.add("cube", x.fog(0, 0.4, glow=(0.3, 0.2, 0.1)), size=2)
    x.add("cube", x.fog(0, 0.2, glow=(0.1, 0.3, 0.6)), at=(0.6, 0.8, 0), size=1.8)
    s.view_layers[0].use_pass_emit = True


@scene
def fog_height():
    mist("MULTIPLE_IMPORTANCE", True)
    m = bpy.data.objects["Cube"].data.materials[0]
    t = m.node_tree
    pos = t.nodes.new("ShaderNodeNewGeometry")
    xyz = t.nodes.new("ShaderNodeSeparateXYZ")
    density = t.nodes.new("ShaderNodeMath")
    density.operation = "MULTIPLY"
    density.inputs[1].default_value = 0.3
    t.links.new(pos.outputs["Position"], xyz.inputs[0])
    t.links.new(xyz.outputs["Z"], density.inputs[0])
    scatter = next(n for n in t.nodes if n.type == "VOLUME_SCATTER")
    scatter.inputs["Anisotropy"].default_value = 0
    t.links.new(density.outputs[0], scatter.inputs["Density"])
    x.materials[m] = "height_fog 0.3 0.1"
    cycles().volume_step_rate = 0.5


DEMOS = {}


def demo(f):
    """A large scene to look at and to time; not a fixture. Made only when it is named."""
    DEMOS[f.__name__] = f
    return f


@demo
def garden():
    import math
    import random
    r = random.Random(2)
    x.reset(width=640, height=360, samples=32)
    x.add_camera((7.5, -9.0, 4.2), (0.3, 0.2, 1.0), lens=48)
    cam = bpy.context.scene.camera.data
    cam.dof.use_dof = True
    cam.dof.focus_distance = 11.0
    cam.dof.aperture_fstop = 0.8
    x.add("plane", x.diffuse((0.42, 0.45, 0.4)), size=60)
    monkey = x.add("monkey", x.diffuse((0.85, 0.42, 0.16)), at=(-1.2, 0.2, 1.25), turn=(-0.35, 0, 0.7), smooth=True, size=2.6)
    sub = monkey.modifiers.new("smooth", "SUBSURF")
    sub.render_levels = sub.levels = 3
    x.add("uv_sphere", x.mirror((0.95, 0.93, 0.88)), at=(2.0, 0.4, 1.0), radius=1.0, segments=96, ring_count=48, smooth=True)
    x.add("torus", x.emission((1.0, 0.45, 0.12), 9.0), at=(2.7, -2.2, 0.35), turn=(0.5, 0.3, 0), major_radius=0.5, minor_radius=0.1, major_segments=48, minor_segments=16, smooth=True)
    small = x.add("ico_sphere", x.diffuse_mirror((0.15, 0.4, 0.6), (0.9, 0.9, 0.9), 0.15), at=(-3, 2, 0.3), radius=0.3, subdivisions=4, smooth=True)
    for i in range(90):
        o = bpy.data.objects.new("pebble", small.data)
        a, d = r.uniform(0, 2 * math.pi), r.uniform(3.2, 9)
        s = r.uniform(0.3, 1.1)
        o.location, o.scale = (d * math.cos(a), d * math.sin(a), 0.3 * s), (s, s, s)
        bpy.context.scene.collection.objects.link(o)
    n, k = 4500, 6
    data = bpy.data.hair_curves.new("grass")
    data.add_curves([k] * n)
    at, rad = [], []
    for c in range(n):
        a, d = r.uniform(0, 2 * math.pi), 9 * math.sqrt(r.random())
        px, py, h, lean, w = d * math.cos(a), d * math.sin(a), r.uniform(0.15, 0.5), r.uniform(0, 0.3), r.uniform(0, 2 * math.pi)
        for i in range(k):
            t = i / (k - 1)
            at += [px + lean * t * t * math.cos(w), py + lean * t * t * math.sin(w), h * t]
            rad.append(0.012 * (1.02 - t))
    data.attributes["position"].data.foreach_set("vector", at)
    if "radius" not in data.attributes:
        data.attributes.new("radius", "FLOAT", "POINT")
    data.attributes["radius"].data.foreach_set("value", rad)
    data.materials.append(x.diffuse((0.2, 0.42, 0.1)))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("grass", data))
    for i in range(7):
        x.add_light("POINT", 90, at=(r.uniform(-5, 5), r.uniform(-3, 5), r.uniform(2, 4)), color=(1, r.uniform(0.5, 0.9), r.uniform(0.2, 0.6)), shadow_soft_size=0.15)
    x.add_light("SUN", 1.6, turn=(0.7, 0.35, 0.4), color=(1.0, 0.86, 0.7), angle=0.03)
    bpy.context.scene.world = x.world((0.16, 0.24, 0.42))


@demo
def triangles():
    """Nothing but triangles and one sun, for timing rays."""
    x.reset(width=640, height=360, samples=32)
    x.add_camera((3.4, -4.4, 2.2), (0, 0, 0.2))
    x.add("plane", x.diffuse((0.6, 0.6, 0.6)), at=(0, 0, -1), size=30)
    m = x.add("monkey", x.diffuse((0.8, 0.5, 0.3)), smooth=True, size=2.6)
    sub = m.modifiers.new("smooth", "SUBSURF")
    sub.render_levels = sub.levels = 3
    x.add_light("SUN", 3, turn=(0.6, 0.3, 0), angle=0.05)
    bpy.context.scene.world = x.world((0.4, 0.5, 0.6))


@demo
def primary():
    """Exactly one camera ray per sample; neither lights nor secondary bounces."""
    s = x.reset(width=640, height=360, samples=64)
    s.cycles.sampling_pattern = "BLUE_NOISE"
    x.add_camera((3.4, -4.4, 2.2), (0, 0, 0.2))
    m = x.add("monkey", x.emission((0.8, 0.5, 0.3), sampling="NONE"), size=2.6)
    sub = m.modifiers.new("smooth", "SUBSURF")
    sub.render_levels = sub.levels = 3
    s.world = x.world((0.4, 0.5, 0.6))


if __name__ == "__main__":
    names = sys.argv[sys.argv.index("--") + 1:]
    folder, names = names[0], names[1:]
    for n in names or SCENES:
        (SCENES | DEMOS)[n]()
        x.finish(folder, n)
