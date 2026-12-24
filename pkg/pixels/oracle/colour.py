# SPDX-License-Identifier: GPL-3.0-or-later
"""Every colour space, display, view and look of Blender 5.3.1's configuration through the CPU
processor of PyOpenColorIO 2.5.0 with its default optimization, the one Blender uses.

    ~/blender/blender --background --factory-startup --python-exit-code 1 --python colour.py [-- FOLDER]

colour/scene.pxf    the chart: scene-linear Rec.709, 96 x 32; the tests put photo_96x64 above it
colour/hashes.txt   kind <tab> names <tab> FNV-1a over the bits of the output
colour/samples.pxf  a row for each line of hashes.txt, 32 pixels of its output

`refused` stands for a conversion that OpenColorIO refuses; it has no samples.

Blender's main thread rounds denormal numbers to zero, which moves values around 1e-38 by a few percent. The
fixtures are made without that, as PyOpenColorIO runs outside Blender.

Kinds: `to` and `from`, a colour space to and from scene linear; `view` and `inverse`, display, view
and look applied to the chart, and undone on the chart. With FOLDER the whole outputs go there.

For the configuration of colour_small.py the files go to colour/small/ and hold two kinds more: `builtin` and
`unbuiltin`, every builtin of OpenColorIO but those of ACES, which aces.py has, on the chart."""
import ctypes
import os
import sys

import numpy as np
import PyOpenColorIO as ocio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pxf

FORWARD, INVERSE = ocio.TRANSFORM_DIR_FORWARD, ocio.TRANSFORM_DIR_INVERSE


def folder():
    f = os.environ.get("BLENDER_COLORMANAGEMENT")
    return f or os.path.expanduser("~/blender/5.3/datafiles/colormanagement")


def is_small():
    return os.path.basename(os.path.normpath(folder())) == "small"


def fixture(name):
    return "colour/small/" + name if is_small() else "colour/" + name


def chart():
    r = np.random.default_rng(11)
    a = np.empty((32, 96, 4), np.float32)
    ramp = 2.0 ** np.linspace(-12, 12, 96)
    a[0, :, :3] = ramp[:, None]
    a[1, :, :3] = -ramp[:, None]
    a[2, :, :3] = np.linspace(-0.25, 1.25, 96)[:, None]
    colours = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1), (1, 0, 1), (1, 1, 0)]
    for i, c in enumerate(colours):
        a[3 + i, :, :3] = ramp[:, None] * np.array(c)
    a[9:16, :, :3] = r.uniform(0, 1, (7, 96, 3)) * 2.0 ** r.uniform(-10, 8, (7, 96, 1))
    a[16:20, :, :3] = r.uniform(-1, 1, (4, 96, 3)) * 2.0 ** r.uniform(-6, 6, (4, 96, 1))
    a[20:32, :, :3] = r.uniform(0, 1, (12, 96, 3))
    a[..., 3] = 1
    a[16:24, :, 3] = r.uniform(0, 1, (8, 96))
    return np.vstack([a, pxf.load("photo_96x64")])


def fnv(image):
    bits = np.where(np.isnan(image), np.uint32(0x7FC00000), image.view(np.uint32)).reshape(-1)
    h = 0xCBF29CE484222325
    for v in bits.tolist():
        h = ((h ^ v) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def run(processor, image):
    out = image.copy()
    processor.getDefaultCPUProcessor().apply(ocio.PackedImageDesc(out, image.shape[1], image.shape[0], 4))
    return out


def display_transform(config, display, view, look, direction=FORWARD):
    """The group that Blender makes, libocio_display_processor.cc."""
    group = ocio.GroupTransform()
    source = "scene_linear"
    if look:
        output = config.getLook(look).getProcessSpace()
        space = config.getColorSpace(config.getDisplayViewColorSpaceName(display, view))
        target = source if space.isData() else output
        group.appendTransform(ocio.LookTransform(source, target, look))
        source = target
    dvt = ocio.DisplayViewTransform(source, display, view)
    dvt.setLooksBypass(bool(look))
    group.appendTransform(dvt)
    group.setDirection(direction)
    return config.getProcessor(group)


def looks_for(config, view):
    """The looks Blender offers for a view: colormanage_compatible_look."""
    names = list(config.getLookNames())
    prefixes = {n.split(" - ")[0] for n in names if " - " in n}
    wanted = view if view in prefixes else view.split(" - ")[0]
    if wanted in prefixes:
        return [n for n in names if n.startswith(wanted + " - ")]
    return [n for n in names if " - " not in n]


def cases(config):
    for s in config.getColorSpaces(ocio.SEARCH_REFERENCE_SPACE_ALL, ocio.COLORSPACE_ALL):
        n = s.getName()
        yield "to", (n,), lambda n=n: config.getProcessor(n, "scene_linear")
        yield "from", (n,), lambda n=n: config.getProcessor("scene_linear", n)
    for d in config.getDisplays():
        for v in config.getViews(d):
            for look in [""] + looks_for(config, v):
                yield "view", (d, v, look), lambda d=d, v=v, l=look: display_transform(config, d, v, l)
                if not look:
                    yield "inverse", (d, v, look), lambda d=d, v=v, l=look: display_transform(config, d, v, l, INVERSE)


def builtin_cases():
    raw = ocio.Config.CreateRaw()
    for name, _ in ocio.BuiltinTransformRegistry().getBuiltins():
        if not name.startswith("ACES-"):
            yield "builtin", (name,), lambda n=name: raw.getProcessor(ocio.BuiltinTransform(n, FORWARD))
            yield "unbuiltin", (name,), lambda n=name: raw.getProcessor(ocio.BuiltinTransform(n, INVERSE))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    # FE_DFL_ENV: denormal numbers stay as they are.
    ctypes.CDLL("libm.so.6").fesetenv(ctypes.c_void_p(-1))
    config = ocio.Config.CreateFromFile(os.path.join(folder(), "config.ocio"))
    scene = chart()
    pxf.save("colour/scene", scene[:32])
    lines, samples = [], []
    for kind, names, make in list(cases(config)) + (list(builtin_cases()) if is_small() else []):
        try:
            out = run(make(), scene)
        except ocio.Exception as e:
            lines.append("%s\t%s\trefused\n" % (kind, "\t".join(names)))
            print(kind, names, e)
            continue
        if argv:
            out.astype("<f4").tofile(os.path.join(argv[0], "%d.f32" % len(lines)))
        lines.append("%s\t%s\t%016x\n" % (kind, "\t".join(names), fnv(out)))
        samples.append(out.reshape(-1, 4)[::288])
    pxf.save(fixture("samples"), np.array(samples))
    with open(os.path.join(pxf.FIXTURES, fixture("hashes.txt")), "w", encoding="utf-8") as f:
        f.writelines(lines)
    print(len(lines), "cases")


if __name__ == "__main__":
    main()
