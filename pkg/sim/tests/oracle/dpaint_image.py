# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender's dynamicpaint.cc, image sequence surfaces. Read the full float EXRs, not a render."""
import os
import sys
import tempfile
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dpaint as dp

dp.N = 7
SIZE = 20
FRAMES = 5


def unwrap(me):
    layer = me.uv_layers.new()
    for face in me.polygons:
        right = face.index % 6 >= 3
        for i in face.loop_indices:
            x, y, _ = me.vertices[me.loops[i].vertex_index].co
            layer.data[i].uv = (0.62 + x * 0.31, 0.49 - y * 0.35) if right else (0.39 + x * 0.34, 0.5 + y * 0.43)
    colors = me.color_attributes.new("start", "BYTE_COLOR", "CORNER")
    for i, c in enumerate(colors.data):
        c.color_srgb = ((i % 7) / 7, (i % 5) / 5, (i % 11) / 11, 0.8)
    me.calc_loop_triangles()
    if not dp.NAMES:
        dp.f.add("uv", "f", [p.uv[:] for p in me.uv_layers.active.data])
        dp.f.add("tris", "i", [t.loops[:] for t in me.loop_triangles])
        dp.f.add("colors", "b", np.rint(np.array([c.color_srgb[:] for c in colors.data]) * 255))


def read(path):
    image = bpy.data.images.load(str(path))
    result = np.empty(SIZE * SIZE * 4, "f4")
    image.pixels.foreach_get(result)
    bpy.data.images.remove(image)
    return result


def case(name, kind, brush=None, **settings):
    sc, ob, br, s, b = dp.setup(kind, FRAMES, surface=settings, brush=brush, image=True)
    unwrap(ob.data)
    if name == "corners":
        s.init_color_type = "VERTEX_COLOR"
        s.init_layername = "start"
    if name == "texture":
        s.init_color_type = "TEXTURE"
        s.init_texture = bpy.data.textures.new("gradient", type="BLEND")
    s.image_resolution = SIZE
    s.image_fileformat = "OPENEXR"
    s.use_output_b = kind == "PAINT"
    with tempfile.TemporaryDirectory() as tmp:
        s.image_output_path = tmp + os.sep
        ob.update_tag()
        bpy.context.view_layer.update()
        canvas_m = [dp.cols(ob.matrix_world)] * FRAMES
        layers = [("out", s.output_name_a)]
        if s.use_output_b:
            layers.append(("wet", s.output_name_b))
        result = bpy.ops.dpaint.bake()
        assert result == {"FINISHED"}
        deadline = time.monotonic() + 30
        last = Path(tmp) / f"{layers[-1][1]}{FRAMES:04d}.exr"
        while not last.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(0.05)
        for key, prefix in layers:
            images = [read(Path(tmp) / f"{prefix}{i:04d}.exr") for i in range(1, FRAMES + 1)]
            dp.f.add(f"{name}.{key}", "f", images)
            print(name, key, "changed", np.count_nonzero(images[-1] != images[0]))
    dp.record(name, kind, FRAMES, sc, ob, br, s, b, canvas_m)
    dp.f.add(f"{name}.image", "i", [SIZE, s.use_premultiply, s.displace_type == "DEPTH"])
    dp.NAMES.append(name)


case("paint", "PAINT", {"paint_alpha": 0.6})
case("corners", "PAINT", use_antialiasing=False, use_premultiply=False)
case("texture", "PAINT")
case("spread", "PAINT", {"paint_wetness": 0.8}, use_spread=True, spread_speed=2.5)
case("depth", "DISPLACE", displace_type="DEPTH", use_incremental_displace=True)
case("dent", "DISPLACE", use_antialiasing=False)
case("wave", "WAVE", use_wave_open_border=True)
dp.f.add("names", "b", list(",".join(dp.NAMES).encode()))

_, _, _, _, brush = dp.setup("PAINT", FRAMES)
ramp = brush.paint_ramp
ramp.elements[0].position = 0.07
ramp.elements[1].position = 0.93
ramp.elements.new(0.34)
ramp.elements.new(0.6)
for el, color in zip(ramp.elements, [(1, 0, 0.1, 1), (0.8, 0.65, 0.5, 0.2), (0.2, 0.2, 0.2, 0), (1, 0, 0, 0.9)]):
    el.color = color
dp.f.add("stops", "f", [[e.position, *e.color] for e in ramp.elements])
x = np.linspace(0, 1, 81, dtype="f4")
dp.f.add("samples", "f", x)
for mode in ("RGB", "HSV", "HSL"):
    ramp.color_mode = mode
    if mode == "RGB":
        for blend in ("LINEAR", "EASE", "CONSTANT", "CARDINAL", "B_SPLINE"):
            ramp.interpolation = blend
            dp.f.add(blend, "f", [ramp.evaluate(float(u))[:] for u in x])
    else:
        for hue in ("NEAR", "FAR", "CW", "CCW"):
            ramp.hue_interpolation = hue
            dp.f.add(mode + hue, "f", [ramp.evaluate(float(u))[:] for u in x])
dp.f.save("tests/data/dpaint_image.fix")
