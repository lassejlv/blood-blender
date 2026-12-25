# SPDX-License-Identifier: GPL-3.0-or-later
"""Single OpenColorIO transforms over a chart, through the default CPU processor, the one Blender uses.

    ~/blender/blender --background --factory-startup --python-exit-code 1 --python colour_ops.py

Also lists what is in the shipped configuration (fixtures/colour/config.ocio is a copy of it)."""
import os
import sys

import numpy as np
import PyOpenColorIO as ocio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pxf


def chart():
    """64 x 16: steps of 2^-12 to 2^12, their negatives, colours, and values that are not finite."""
    r = np.random.default_rng(5)
    a = np.empty((16, 64, 4), np.float32)
    ramp = 2.0 ** np.linspace(-12, 12, 64)
    a[0, :, :3] = ramp[:, None]
    a[1, :, :3] = -ramp[:, None]
    a[2, :, :3] = np.linspace(-0.25, 1.25, 64)[:, None]
    for c in range(3):
        a[3 + c, :, :3] = 0
        a[3 + c, :, c] = ramp
    a[6:, :, :3] = r.uniform(-1, 1, (10, 64, 3)) * 2.0 ** r.uniform(-10, 10, (10, 64, 1))
    a[..., 3] = r.uniform(0, 1, (16, 64))
    a[0, :, 3] = 1
    a[1, :8, 0] = [0, -0.0, np.inf, -np.inf, np.nan, 1e-42, 3e38, 1]
    return a


def cases():
    inverse, forward = ocio.TRANSFORM_DIR_INVERSE, ocio.TRANSFORM_DIR_FORWARD
    out = {}
    for d, n in ((forward, "fwd"), (inverse, "inv")):
        for style, s in ((ocio.NEGATIVE_CLAMP, "clamp"), (ocio.NEGATIVE_MIRROR, "mirror"), (ocio.NEGATIVE_PASS_THRU, "pass")):
            out["power_%s_%s" % (s, n)] = ocio.ExponentTransform([2.4, 2.4, 2.4, 1], style, d)
        for style, s in ((ocio.NEGATIVE_LINEAR, "linear"), (ocio.NEGATIVE_MIRROR, "mirror")):
            out["toe_%s_%s" % (s, n)] = ocio.ExponentWithLinearTransform([2.4, 2.4, 2.4, 1], [0.055, 0.055, 0.055, 0], style, d)
        out["log2_" + n] = ocio.LogTransform(2, d)
        out["log10_" + n] = ocio.LogTransform(10, d)
        out["log_affine_" + n] = ocio.LogAffineTransform(
            logSideSlope=[0.25] * 3, logSideOffset=[0.4] * 3, linSideSlope=[5.5] * 3, linSideOffset=[0.05] * 3, direction=d)
        out["log_affine_" + n].setBase(10)
        logc = ocio.LogCameraTransform([0.0105909904954696] * 3, 10, [0.247189638318671] * 3, [0.385536998692443] * 3,
                                       [5.55555555555556] * 3, [0.0522722750251688] * 3, direction=d)
        out["log_camera_" + n] = logc
        slog = ocio.LogCameraTransform([0.01125] * 3, 10, [0.255620723362659] * 3, [0.410557184750733] * 3,
                                       [5.26315789473684] * 3, [0.0526315789473684] * 3, [6.62194371177582] * 3, d)
        out["log_camera_slope_" + n] = slog
        out["matrix_" + n] = ocio.MatrixTransform(
            [3.2409699, -1.5373832, -0.4986108, 0, -0.9692436, 1.8759675, 0.0415551, 0, 0.0556301, -0.2039770, 1.0569715, 0,
             0, 0, 0, 1], [0.1, -0.2, 0.3, 0], d)
        out["range_" + n] = ocio.RangeTransform(0.1, 0.9, -0.5, 2.0, d)
    return out


if __name__ == "__main__":
    a = chart()
    pxf.save("colour/chart", a)
    raw = ocio.Config.CreateRaw()
    names = sorted(cases())
    rows = []
    for name in names:
        b = a.copy()
        cpu = raw.getProcessor(cases()[name]).getDefaultCPUProcessor()
        cpu.apply(ocio.PackedImageDesc(b, 64, 16, 4))
        rows.append(b)
    pxf.save("colour/ops", np.concatenate(rows))
    for i, name in enumerate(names):
        print(i, name)
