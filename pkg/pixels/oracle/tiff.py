# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender. Set TIFF_PYTHON to Python with tifffile, imagecodecs, numpy and Pillow.
External Python writes test inputs only; Blender and its linked OpenImageIO are the oracles."""
import os
from pathlib import Path
import subprocess
import sys

import numpy as np


def generate(root):
    import tifffile
    from PIL import Image
    rng = np.random.default_rng(87)

    def save(name, a, **kw):
        tifffile.imwrite(root / (name + ".tif"), a, metadata=None, datetime=False, software=False,
                         resolution=(117, 189), resolutionunit="INCH", **kw)

    for bits in (1, 2, 4, 8):
        a = rng.integers(0, 1 << bits, (11, 23), dtype=np.uint8)
        for white in (True, False):
            save(f"grey_{bits}_{white}", a, bitspersample=bits, photometric="miniswhite" if white else "minisblack")
        if bits == 8:
            save("palette", a, photometric="palette", colormap=rng.integers(0, 65536, (3, 256), dtype=np.uint16))
    for dtype in ("u1", "i1", "u2", "i2", "u4", "i4", "f2", "f4"):
        a = rng.random((9, 13, 4)) * 2 - 1
        if not dtype.startswith("f"):
            a = a * np.iinfo(dtype).max
        a = a.astype(dtype)
        for order in ("<", ">"):
            for tiled in (False, True):
                opts = dict(tile=(16, 16)) if tiled else dict(rowsperstrip=4)
                for planar in (False, True):
                    name = f"{dtype}_{'be' if order == '>' else 'le'}_{'tile' if tiled else 'strip'}_{'planar' if planar else 'chunky'}"
                    save(name, np.moveaxis(a, 2, 0) if planar else a, photometric="rgb", bigtiff=tiled != planar,
                         planarconfig=2 if planar else 1, byteorder=order, extrasamples=[1 if tiled else 2],
                         compression="deflate" if planar else "lzw", predictor=3 if dtype[0] == "f" else 2, **opts)
    for dtype in ("u1", "u2"):
        a = rng.integers(0, 256 ** int(dtype[1]), (13, 19, 4), dtype=dtype)
        for codec in (None, "packbits", "adobe_deflate", "lzw"):
            save(f"cmyk_{dtype}_{codec}", a, compression=codec, photometric="separated", rowsperstrip=4)
        save("greyalpha_" + dtype, a[:, :, :2], photometric="minisblack", extrasamples=[2])
        save("white_" + dtype, a[:, :, 0], photometric="miniswhite")
    save("long_lzw", rng.integers(0, 256, (64, 129), dtype=np.uint8), compression="lzw")
    for codec in ("group3", "group4"):
        a = rng.random((25, 127)) > 0.55
        Image.fromarray(a).save(root / (codec + ".tif"), compression=codec)


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "make":
    generate(Path(sys.argv[2]))
else:
    sys.path.insert(0, str(Path(__file__).parent))
    import formats
    import OpenImageIO as oiio

    root = Path(formats.TMP) / "inputs"
    root.mkdir()
    subprocess.run([os.environ["TIFF_PYTHON"], __file__, "make", str(root)], check=True)
    pack = formats.Pack(".tif")
    for depth in (8, 16):
        im = formats.image(formats.noise(19, 39), depth == 16)
        for mode in ("BW", "RGB", "RGBA"):
            for codec in ("NONE", "DEFLATE", "LZW", "PACKBITS"):
                name = f"blender{depth}_{mode}_{codec}"
                d = formats.render_as(im, name + ".tif", file_format="TIFF", color_mode=mode, color_depth=str(depth), tiff_codec=codec)
                (root / (name + ".tif")).write_bytes(d)
    for path in sorted(root.glob("*.tif")):
        a = pack.add(path.stem, path.read_bytes())
        if a is None:
            continue
        spec = oiio.ImageSpec()
        spec.attribute("oiio:UnassociatedAlpha", 1)
        inp = oiio.ImageInput.open(str(path), spec)
        native = inp.read_image(oiio.FLOAT if inp.spec().format.size() > 1 else oiio.UINT8)[::-1]
        if native.dtype == np.uint8:
            native = native.astype(np.float32) * np.float32(1 / 255)
        channels = native.shape[-1]
        indices = [0, 3] if channels == 2 else list(range(channels))
        np.testing.assert_allclose(a[:, :, indices], native, atol=1e-7, rtol=0)
        inp.close()
    pack.save("tiff/cases.pack")
