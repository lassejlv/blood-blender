# SPDX-License-Identifier: GPL-3.0-or-later
"""The Sky Texture node: sky_params.tab has one row per setting, sky_nishita.tab and
sky_analytic.tab the colours seen: setting, direction, colour."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_ref import bpy, evaluate, np, ortho_camera, render_layers, reset, save
from mathutils import Vector

rng = np.random.default_rng(5)
SINGLE, MULTIPLE, PREETHAM, HOSEK = "SINGLE_SCATTERING", "MULTIPLE_SCATTERING", "PREETHAM", "HOSEK_WILKIE"
KINDS = [SINGLE, MULTIPLE, PREETHAM, HOSEK]
FIELDS = ("sun_disc sun_size sun_intensity sun_elevation sun_rotation altitude air_density aerosol_density "
          "ozone_density sun_direction turbidity ground_albedo").split()
rad = np.radians
DEFAULTS = {"sky_type": MULTIPLE, "sun_disc": True, "sun_size": rad(0.545), "sun_intensity": 1.0, "sun_elevation": rad(15),
            "sun_rotation": 0.0, "altitude": 100.0, "air_density": 1.0, "aerosol_density": 1.0, "ozone_density": 1.0,
            "sun_direction": (0, 0, 1), "turbidity": 2.2, "ground_albedo": 0.3}


def scattering():
    for kind in (SINGLE, MULTIPLE):
        yield {"sky_type": kind}
        for deg in (-95, -20, -3, -0.2, 0, 0.1, 3, 40, 89.9, 90, 135, 400):
            yield {"sky_type": kind, "sun_elevation": rad(deg), "sun_rotation": rad(deg * 7.3)}
        for alt in (0, 2000, 20000, 60000, 100000):
            yield {"sky_type": kind, "altitude": alt, "sun_elevation": rad(alt / 5000), "sun_rotation": 1.0}
        for air, dust, ozone in ((0, 0, 0), (10, 1, 1), (1, 10, 1), (1, 1, 10), (10, 10, 10), (0, 1, 1), (1, 0, 0), (0.3, 3, 2)):
            yield {"sky_type": kind, "air_density": air, "aerosol_density": dust, "ozone_density": ozone,
                   "sun_elevation": rad(25), "sun_size": rad(3), "sun_rotation": -2.0}
        for size, strength, deg in ((0, 1, 20), (0.05, 1000, 30), (30, 0.2, 10), (90, 0, 60), (90, 2, 5)):
            yield {"sky_type": kind, "sun_size": rad(size), "sun_intensity": strength, "sun_elevation": rad(deg)}
        yield {"sky_type": kind, "sun_disc": False, "sun_elevation": rad(12), "sun_rotation": 4.0}


def analytic():
    for kind in (PREETHAM, HOSEK):
        for turbidity, albedo, d in ((2.2, 0.3, (0, 0, 1)), (1, 0, (1, 0, 0.3)), (10, 1, (-0.4, 0.7, 0.2)), (5.5, 0.6, (0.1, -1, 0)),
                                     (3, 0.1, (0.5, 0.5, 0.02)), (9.99, 0.9, (0.3, 0.2, 1)), (4, 0.5, (0.2, -0.3, -0.4)), (1.7, 0.3, (0, 0, -1))):
            yield {"sky_type": kind, "turbidity": turbidity, "ground_albedo": albedo, "sun_direction": d}


def fixed():
    v = rng.normal(size=(48, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    v[:8] = [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 0), (0.3, 0.4, 0)]
    v[8:16, 2] *= 0.02
    return v


def values(p):
    node = bpy.context.scene.world.node_tree.nodes["sky"]
    for k, v in DEFAULTS.items():
        setattr(node, k, p.get(k, v))
    return [KINDS.index(node.sky_type)] + [x for f in FIELDS for x in np.ravel(getattr(node, f)).tolist()]


def world():
    """With the sun disc on, a scattering sky has no Vector socket and ignores a link to it
    (node_shader_update_sky), so these are looked at as the world: one pass has the direction Cycles
    traced, the other what the node gave for it."""
    s = reset()
    nt = s.world.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.name = "sky"
    coord = nt.nodes.new("ShaderNodeTexCoord")
    for name, socket in (("dir", coord.outputs["Generated"]), ("sky", sky.outputs["Color"])):
        o = nt.nodes.new("ShaderNodeOutputAOV")
        o.aov_name = name
        nt.links.new(socket, o.inputs["Color"])
        a = bpy.context.view_layer.aovs.add()
        a.name = name
        a.type = "COLOR"
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], nt.nodes.new("ShaderNodeOutputWorld").inputs["Surface"])
    ortho_camera(s, 1)
    s.camera.data.sensor_width = 1
    s.camera.data.clip_start = 1e-3
    return s


def look(s, direction, width, height, angle=None):
    c = s.camera.data
    if angle is None:
        c.type = "PANO"
        c.panorama_type = "EQUIRECTANGULAR"
        s.camera.rotation_euler = rng.uniform(-3, 3, 3)
    else:
        c.type = "PERSP"
        c.lens = 0.5 / np.tan(angle / 2)
        s.camera.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    s.render.resolution_x, s.render.resolution_y = width, height
    out = render_layers(s)
    return np.concatenate([out["dir"].reshape(-1, out["dir"].shape[-1])[:, :3], out["sky"].reshape(-1, out["sky"].shape[-1])[:, :3]], 1)


params = []
rows = []
scene = world()
for i, p in enumerate(scattering()):
    params.append(values(p))
    e, r = p.get("sun_elevation", rad(15)), np.pi / 2 - p.get("sun_rotation", 0.0)
    sun = (np.cos(e) * np.cos(r), np.cos(e) * np.sin(r), np.sin(e))
    size = max(p.get("sun_size", rad(0.545)), 0.0005)
    seen = [look(scene, None, 7, 4)]
    if p.get("sun_disc", True):
        seen.append(look(scene, sun, 5, 4, size))
    else:
        seen.append(look(scene, None, 5, 4))
    v = np.concatenate(seen)
    rows.append(np.concatenate([np.full((len(v), 1), i), v], 1))
save("sky_nishita", np.concatenate(rows))

first = len(params)
settings = list(analytic())
for p in settings:
    params.append(values(p))
save("sky_params", np.array(params))


def build(b):
    return [b.node("ShaderNodeTexSky", p, {"Vector": "v"}).outputs["Color"] for p in settings]


ins, outs = evaluate({"v": fixed()}, build)
save("sky_analytic", np.concatenate([np.concatenate([np.full((len(ins), 1), first + i), ins, outs[:, i * 3 : i * 3 + 3]], 1) for i in range(len(settings))]))
