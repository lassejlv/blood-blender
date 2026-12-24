# SPDX-License-Identifier: GPL-3.0-or-later
"""export PIXELS_INTEROP_DIR=$(mktemp -d /dev/shm/pixels.XXXXXX)
blood test --release pkg/pixels/raster -k 'export in-memory'
~/blender/blender --background --factory-startup --python-exit-code 1 --python pkg/pixels/oracle/format_times.py
blood bench pkg/pixels/raster

OIIO includes opening and closing a memory-backed file and transferring the ndarray; Blood takes
and returns buffers. Both read native samples from exactly the same encoded bytes, one thread.
"""
import os
from pathlib import Path
from statistics import median
import sys
import time

import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, str(Path(__file__).parent))
import formats

oiio.attribute("threads", 1)
root = Path(os.environ["PIXELS_INTEROP_DIR"])


def measure(fn):
    fn()
    samples = []
    for _ in range(15):
        start = time.perf_counter_ns()
        fn()
        samples.append((time.perf_counter_ns() - start) * 1e-6)
    return round(median(samples), 3)


def read(path):
    cfg = oiio.ImageSpec()
    cfg.attribute("oiio:UnassociatedAlpha", 1)
    inp = oiio.ImageInput.open(str(path), cfg)
    data = inp.read_image(inp.spec().format)
    assert data is not None and inp.close()
    return data


def write(path, data):
    out = oiio.ImageOutput.create(str(path))
    spec = oiio.ImageSpec(512, 512, 4, oiio.UINT16)
    spec.attribute("oiio:UnassociatedAlpha", int(path.suffix == ".png"))
    spec.attribute("png:compressionLevel", 1)
    if path.suffix == ".tif":
        spec.attribute("compression", "zip")
    assert out.open(str(path), spec) and out.write_image(data) and out.close()


for ext in ("png", "tif", "tga", "rgb", "hdr", "dpx", "cin"):
    path = root / ("gradient." + ext)
    want = formats.load(str(path))[1]
    got = np.fromfile(str(path) + ".f32", "<f4").reshape(want.shape)
    diff = np.abs(got - want).max()
    print(ext, "Blender max", float(diff), "read ms", measure(lambda: read(path)) if ext != "cin" else "n/a")
    assert diff <= (2e-7 if ext == "cin" else 1e-7)
    if ext in ("png", "tif"):
        data = read(path)
        print(ext, "write ms", measure(lambda: write(root / ("oiio." + ext), data)))
        assert np.array_equal(data, read(root / ("oiio." + ext)))

files = sorted(root.glob("blender*_orig.tif"))
assert len(files) == 24
for original in files:
    ours = str(original).replace("_orig.tif", ".tif")
    np.testing.assert_array_equal(formats.load(str(original))[1], formats.load(ours)[1])
print("All", len(files), "TIFFs written by Blood agree exactly on reload in Blender.")
