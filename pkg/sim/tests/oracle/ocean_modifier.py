# SPDX-License-Identifier: GPL-3.0-or-later
"""The Ocean modifier of Blender 5.3.1: every spectrum, both geometry modes, foam, spray and a bake."""
import ctypes
import ctypes.util
import os
import sys
import tempfile
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix, positions

f = Fix()
scene = bpy.context.scene

# The C library's functions, as this very process sees them.
libm = ctypes.CDLL(ctypes.util.find_library("m"))
rs = np.random.RandomState(3)
spread = np.concatenate([rs.uniform(-10, 10, 500), rs.uniform(-1e5, 1e5, 200), 10.0 ** rs.uniform(-12, 1.5, 300)]).astype("f4")
f.add("libm.x", "f", spread)
for name in ("sinf", "cosf", "expf", "logf", "tanhf"):
    fn = getattr(libm, name)
    fn.restype, fn.argtypes = ctypes.c_float, [ctypes.c_float]
    f.add("libm." + name, "f", [fn(float(x)) for x in (np.abs(spread) if name == "logf" else spread)])
libm.powf.restype, libm.powf.argtypes = ctypes.c_float, [ctypes.c_float, ctypes.c_float]
expo = rs.uniform(-10, 10, 1000).astype("f4")
f.add("libm.y", "f", expo)
f.add("libm.powf", "f", [libm.powf(abs(float(x)), float(y)) for x, y in zip(spread, expo)])


def ocean(name, **settings):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new(name)
    pts = settings.pop("points", None)
    if pts is not None:
        me.from_pydata(pts.tolist(), [], [(i, i + 1, i + 2) for i in range(0, len(pts) - 2, 3)])
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    md = ob.modifiers.new("Ocean", "OCEAN")
    for k, v in settings.items():
        setattr(md, k, v)
    return ob, md


def colors(ob, layer):
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    a = np.empty(len(me.loops) * 4, "f4")
    me.attributes[layer].data.foreach_get("color_srgb", a)
    ev.to_mesh_clear()
    return np.rint(a * 255).astype("u1").reshape(-1, 4)


def shot(name, ob, step, foam=False, spray=False):
    p = positions(ob, bpy.context.evaluated_depsgraph_get())
    f.add(name + ".co", "f", p[::step])
    if foam:
        f.add(name + ".foam", "b", colors(ob, "foam")[::step, 0])
    if spray:
        f.add(name + ".spray", "b", colors(ob, "spray")[::step][:, [0, 2]])


# Default settings, a time for every frame, set as a person playing the scene would see it.
ob, md = ocean("play")
md.time = 0
md.keyframe_insert("time", frame=1)
md.time = 5
md.keyframe_insert("time", frame=121)
times = []
for frame in range(1, 25):
    scene.frame_set(frame)
    times.append(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).modifiers[0].time)
    shot(f"play.{frame}", ob, 23)
f.add("play.times", "f", times)

CASES = {
    "pierson": dict(spectrum="PIERSON_MOSKOWITZ", viewport_resolution=5, spatial_size=80, wind_velocity=12,
                    wave_alignment=0.4, wave_direction=0.7, damping=0.3, choppiness=1.4, wave_scale=2,
                    use_normals=True, use_foam=True, foam_coverage=0.4, use_spray=True, random_seed=3),
    "jonswap": dict(spectrum="JONSWAP", viewport_resolution=6, spatial_size=35, wind_velocity=20, depth=10,
                    fetch_jonswap=300, sharpen_peak_jonswap=0.4, wave_alignment=0.2, damping=0.9, wave_direction=-2.5,
                    use_foam=True, foam_coverage=0.1, random_seed=11, size=1.7),
    "shallow": dict(spectrum="TEXEL_MARSEN_ARSLOE", viewport_resolution=4, spatial_size=20, depth=3, wind_velocity=8,
                    wave_alignment=0.5, wave_direction=1.2, use_foam=True, foam_coverage=0.6, use_spray=True,
                    invert_spray=True, repeat_x=2, repeat_y=3, size=0.5, random_seed=1),
    "phillips": dict(viewport_resolution=11, spatial_size=200, wind_velocity=45, wave_scale_min=0.8, choppiness=0,
                     wave_alignment=0.3, damping=1, random_seed=100),
    "coarse": dict(viewport_resolution=2, spatial_size=5),
    "point": dict(viewport_resolution=1, spatial_size=5),
}
for name, settings in CASES.items():
    settings = dict(settings)
    if settings.get("use_foam"):
        settings["foam_layer_name"] = "foam"
        settings["spray_layer_name"] = "spray"
    ob, md = ocean(name, **settings)
    for i, t in enumerate((0.0, 1.7, 33.3, 6000.0)):
        md.time = t
        shot(f"{name}.{i}", ob, 61 if name == "phillips" else 7 if name in ("pierson", "jonswap", "shallow") else 1,
             settings.get("use_foam"), settings.get("use_spray"))

pts = rs.uniform(-60, 60, (300, 3)).astype("f4")
f.add("displace.points", "f", pts)
ob, md = ocean("displace", points=pts, geometry_mode="DISPLACE", viewport_resolution=8, spatial_size=40, use_foam=True,
               foam_layer_name="foam", foam_coverage=0.3)
md.time = 2.25
shot("displace", ob, 1, foam=True)

# The generated grid itself.
ob, md = ocean("grid", viewport_resolution=2, repeat_x=2, repeat_y=1, wave_scale=0, choppiness=0)
me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
f.add("grid.corner_verts", "i", [l.vertex_index for l in me.loops])
f.add("grid.uv", "f", [d.uv[:] for d in me.uv_layers[0].data])

# A bake: foam that builds up, through 16-bit image files and back.
with tempfile.TemporaryDirectory() as folder:
    ob, md = ocean("bake", resolution=4, viewport_resolution=4, spatial_size=25, wind_velocity=15, use_foam=True,
                   use_spray=True, use_normals=True, foam_coverage=0.25, bake_foam_fade=0.9, foam_layer_name="foam",
                   spray_layer_name="spray", frame_start=1, frame_end=8, choppiness=1.3, wave_scale=1.5)
    md.filepath = folder
    md.time = 0.5
    md.keyframe_insert("time", frame=1)
    md.time = 3
    md.keyframe_insert("time", frame=25)
    bpy.context.view_layer.objects.active = ob
    scene.frame_set(1)
    bpy.ops.object.ocean_bake(modifier=md.name)
    while len(os.listdir(folder)) < 8 * 5:
        time.sleep(0.1)
    time.sleep(1)
    # The job that bakes sets `OceanModifierData.cached` from a window's timer, and there is no window here.
    # It follows cachepath[1024], foamlayername[68] and spraylayername[68].
    raw = ctypes.string_at(md.as_pointer(), 2048)
    ctypes.memset(md.as_pointer() + raw.index(folder.encode()) + 1024 + 68 + 68, 1, 1)
    assert md.is_cached
    ob.update_tag()
    times = []
    for frame in range(1, 9):
        scene.frame_set(frame)
        times.append(md.time)
        shot(f"bake.{frame}", ob, 3, True, True)
        for kind in ("disp", "foam", "normal", "spray", "spray_inverse"):
            im = bpy.data.images.load(os.path.join(folder, f"{kind}_{frame:04d}.exr"))
            px = np.empty(len(im.pixels), "f4")
            im.pixels.foreach_get(px)
            f.add(f"bake.{frame}.{kind}", "f", px.reshape(-1, 4)[::7, : 1 if kind == "foam" else 3])
            bpy.data.images.remove(im)
    f.add("bake.times", "f", times)

f.save("tests/data/ocean_modifier.fix")
