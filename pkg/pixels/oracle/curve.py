# SPDX-License-Identifier: GPL-3.0-or-later
"""Curve mappings evaluated by Blender's Python, for pkg/pixels/curve_tests.blood.

curve/curves.pxf has one case in a row, as plain numbers: wrap, extrapolated, use_clip, the clip rectangle (xmin, ymin,
xmax, ymax), the number of points, 12 points of (x, y, handle, selected), then the curve at each x of curve/at.pxf.
curve/presets.pxf has a preset in a row: preset, slope, the number of points, 16 points of (x, y, handle), and values."""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pxf

HANDLES = ["AUTO", "AUTO_CLAMPED", "VECTOR"]
rng = np.random.default_rng(11)
tree = bpy.data.node_groups.new("t", "CompositorNodeTree")
at = np.concatenate([np.linspace(-0.5, 1.5, 65), rng.uniform(-3, 4, 40), rng.uniform(0, 1, 60), [0, 1, -1e6, 1e6, 0.5]]).astype(np.float32)


def values(m, c):
    return [m.evaluate(c, float(x)) for x in at]


def case(points, wrap=False, extrapolated=True, use_clip=True, clip=(0, 0, 1, 1)):
    n = tree.nodes.new("CompositorNodeHueCorrect" if wrap else "ShaderNodeFloatCurve")
    m = n.mapping
    m.extend = "EXTRAPOLATED" if extrapolated else "HORIZONTAL"
    m.clip_min_x, m.clip_min_y, m.clip_max_x, m.clip_max_y = clip
    m.use_clip = use_clip
    c = m.curves[0]
    while len(c.points) > max(2, len(points)):
        c.points.remove(c.points[0])
    while len(c.points) < len(points):
        c.points.new(0, 0)
    for p, (x, y, h, s) in zip(c.points, points):
        p.location, p.handle_type, p.select = (x, y), HANDLES[int(h)], bool(s)
    m.update()
    flat = np.zeros((12, 4), np.float32)
    flat[: len(points)] = points
    return np.concatenate([[wrap, extrapolated, m.use_clip, *clip, len(points)], flat.ravel(), values(m, c)])


def scatter(n, lo=0, hi=1, handle=None, select=0.0):
    p = rng.uniform(lo, hi, (n, 4))
    p[:, 2] = rng.integers(0, 3, n) if handle is None else handle
    p[:, 3] = rng.uniform(0, 1, n) < select
    return p.astype(np.float32)


rows = []
for wrap in (False, True):
    for extrapolated in (False, True):
        for handle in (0, 1, 2, None):
            for n in (2, 3, 5, 9, 12):
                rows.append(case(scatter(n, handle=handle), wrap, extrapolated))
                ends = scatter(n, handle=handle)
                ends[0, 0], ends[-1, 0] = 0, 1
                rows.append(case(ends, wrap, extrapolated))
        # Points outside of the clip rectangle, pulled back when they are selected.
        rows.append(case(scatter(6, -0.4, 1.3, select=0.5), wrap, extrapolated))
        rows.append(case(scatter(6, -0.4, 1.3, select=0.5), wrap, extrapolated, use_clip=wrap))
        rows.append(case(scatter(5, -1, 1), wrap, extrapolated, clip=(-1, -1, 1, 1)))
        # Steep, flat, and with two points at one x.
        rows.append(case([(0.5, 0, 0, 0), (0.5, 1, 0, 0)], wrap, extrapolated))
        rows.append(case([(0, 0, 0, 0), (0.4, 0.2, 2, 0), (0.4, 0.8, 2, 0), (1, 1, 0, 0)], wrap, extrapolated))
        rows.append(case([(0, 0.5, 0, 0), (0.3, 0.5, 1, 0), (1, 0.5, 0, 0)], wrap, extrapolated))
        rows.append(case([(0, 0, 0, 0), (1, 1, 0, 0)], wrap, extrapolated))
pxf.save("curve/at", at.reshape(1, -1, 1))
pxf.save("curve/curves", np.array(rows, np.float32)[..., None])

PRESETS = ["LINE", "SHARP", "SMOOTH", "MAX", "MID8", "ROUND", "ROOT", "GAUSS", "BELL", "CONSTANT_MEDIAN"]
NEGATIVE, POSITIVE, BOTH = 0, 1, 2
rows = []


def preset(name, slope, m, index=0):
    c = m.curves[index]
    m.extend = "EXTRAPOLATED"
    m.update()
    flat = np.zeros((16, 3), np.float32)
    for i, p in enumerate(c.points):
        flat[i] = (*p.location, HANDLES.index(p.handle_type))
    rows.append(np.concatenate([[PRESETS.index(name), slope, len(c.points)], flat.ravel(), values(m, c)]))


scene = bpy.context.scene
for name in ("SHARP", "SMOOTH", "MAX", "LINE", "ROUND", "ROOT"):
    assert bpy.ops.render.shutter_curve_preset(shape=name) == {"FINISHED"}
    preset(name, BOTH, scene.render.motion_blur_shutter_curve)
preset("MID8", POSITIVE, tree.nodes.new("CompositorNodeHueCorrect").mapping)
preset("SMOOTH", NEGATIVE, bpy.data.brushes.new("b").curve_distance_falloff)
# A new scene: the one in the factory startup file has the presets of an older version.
sculpt = bpy.data.scenes.new("s").tool_settings.gpencil_sculpt
for name, m in (("GAUSS", sculpt.multiframe_falloff_curve), ("BELL", sculpt.thickness_primitive_curve)):
    preset(name, POSITIVE, m)
pxf.save("curve/presets", np.array(rows, np.float32)[..., None])
