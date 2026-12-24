# SPDX-License-Identifier: GPL-3.0-or-later
"""The 8-bit PNG files that the real Blender 5.3.1 saves of the chart in colour.py, for every display,
view and look, and with exposure, gamma, white balance, curves and dithering.

    ~/blender/blender --background --factory-startup --python-exit-code 1 --python colour_png.py [-- FOLDER]

colour/png.txt          input, display, view, look, exposure, gamma, temperature, tint, curves, dither, and
                        FNV-1a over the bytes, four a pixel with straight alpha, bottom row first
colour/png_samples.pxf  a row for each line, 32 pixels of its bytes as floats

The input is `float`, the chart, or `byte`, the chart clamped to 0..1 as sRGB bytes. A temperature of 0
stands for no white balance. For the configuration of colour_small.py start Blender with OCIO set to it; the files
then go to colour/small/. With FOLDER the whole files go there as raw bytes."""
import os
import sys
import tempfile

import bpy
import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colour
import pxf

TEMP = tempfile.mkdtemp(prefix="pixels-colour-")
EXTRA = [("AgX", "None"), ("AgX", "AgX - Punchy"), ("Filmic", "Medium High Contrast"), ("Standard", "None"), ("Khronos PBR Neutral", "None")]


SMALL_EXTRA = [("Film", "None"), ("Film", "Film - Soft"), ("Standard", "Warm")]


def read(path):
    config = oiio.ImageSpec()
    config.attribute("oiio:UnassociatedAlpha", 1)
    f = oiio.ImageInput.open(path, config)
    a = f.read_image(oiio.UINT8)
    f.close()
    return np.ascontiguousarray(a.reshape(f.spec().height, f.spec().width, 4)[::-1])


def fnv(a):
    h = 0xCBF29CE484222325
    for v in a.reshape(-1).tolist():
        h = ((h ^ v) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def settings(scene, display, view, look, exposure=0.0, gamma=1.0, temperature=0.0, tint=0.0, curves=0, dither=0.0):
    scene.display_settings.display_device = display
    v = scene.view_settings
    v.view_transform = view
    v.look = look
    v.exposure, v.gamma = exposure, gamma
    v.use_white_balance = temperature != 0
    if temperature:
        v.white_balance_temperature, v.white_balance_tint = temperature, tint
    v.use_curve_mapping = curves != 0
    if curves:
        m = v.curve_mapping
        if len(m.curves[3].points) == 2:
            m.curves[3].points.new(0.3, 0.55)
            m.curves[0].points.new(0.6, 0.4)
            m.black_level = (0.02, 0.0, 0.01)
            m.white_level = (1.5, 1.2, 1.0)
        m.update()
    scene.render.dither_intensity = dither


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    scene = bpy.context.scene
    config = colour.ocio.Config.CreateFromFile(os.path.join(colour.folder(), "config.ocio"))
    chart = colour.chart()
    h, w, _ = chart.shape
    inputs = {}
    for name, a in (("float", chart), ("byte", np.clip(chart, 0, 1))):
        i = bpy.data.images.new(name, w, h, float_buffer=name == "float", alpha=True)
        i.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
        i.update()
        inputs[name] = i
    f = scene.render.image_settings
    f.media_type, f.file_format, f.color_mode, f.color_depth = "IMAGE", "PNG", "RGBA", "8"

    tree = bpy.data.node_groups.new("dither", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = tree
    node = tree.nodes.new("CompositorNodeImage")
    node.image = inputs["float"]
    out = tree.nodes.new("NodeGroupOutput")
    tree.links.new(node.outputs[0], out.inputs[0])
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
    scene.render.compositor_device, scene.render.compositor_precision = "CPU", "FULL"

    cases = []
    for d in config.getDisplays():
        for v in config.getViews(d):
            for look in ["None"] + colour.looks_for(config, v):
                cases.append(("float", d, v, look))
    for v, look in SMALL_EXTRA if colour.is_small() else EXTRA:
        for more in ((1.5, 1.0), (-2.0, 1.0), (0.0, 1.8), (0.7, 0.6), (0.0, 1.0, 3200.0, 10.0), (0.5, 1.0, 9000.0, -40.0),
                     (0.0, 1.0, 0.0, 0.0, 1), (0.4, 1.2, 5000.0, 25.0, 1), (0.0, 1.0, 0.0, 0.0, 0, 1.0), (0.3, 1.1, 0.0, 0.0, 0, 2.0)):
            cases.append(("float", "sRGB", v, look) + more)
        cases.append(("byte", "sRGB", v, look))
        cases.append(("byte", "sRGB", v, look, 0.5, 1.2, 4000.0, 5.0, 1))
    lines, samples = [], []
    for c in cases:
        values = c[4:] + (0.0, 1.0, 0.0, 0.0, 0, 0.0)[len(c) - 4:]
        settings(scene, c[1], c[2], c[3], *values)
        path = os.path.join(TEMP, "case.png")
        if values[5]:
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
        else:
            inputs[c[0]].save_render(path, scene=scene)
        a = read(path)
        os.remove(path)
        if argv:
            a.tofile(os.path.join(argv[0], "%d.u8" % len(lines)))
        lines.append("%s\t%s\t%016x\n" % ("\t".join(c[:4]), "\t".join("%.9g" % float(np.float32(x)) for x in values), fnv(a)))
        samples.append(a.reshape(-1, 4)[::288])
    pxf.save(colour.fixture("png_samples"), np.array(samples, np.float32))
    with open(os.path.join(pxf.FIXTURES, colour.fixture("png.txt")), "w", encoding="utf-8") as out:
        out.writelines(lines)
    print(len(lines), "cases")


if __name__ == "__main__":
    main()
