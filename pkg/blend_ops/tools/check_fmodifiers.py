# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python-exit-code 1 -P pkg/blend_ops/tools/check_fmodifiers.py -- /tmp/anew"""
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy


def build():
    cube = bpy.context.object
    for t, v in [(1, 1), (4, 3), (7, -2)]:
        for key in ("location", "rotation_euler", "scale"):
            setattr(cube, key, (v, -v, .5 * v))
            cube.keyframe_insert(key, frame=t)
    modifiers = [
        ("CYCLES", dict(mode_before="MIRROR", mode_after="REPEAT_OFFSET", cycles_before=2)),
        ("NOISE", dict(depth=2, scale=.75, strength=.5, roughness=.2, blend_type="ADD")),
        ("ENVELOPE", dict(reference_value=.75, default_min=-2, default_max=3)),
        ("STEPPED", dict(frame_step=1.75, frame_offset=-.5, frame_start=-1, use_frame_start=True)),
        ("LIMITS", dict(use_min_x=True, min_x=1, use_max_y=True, max_y=1.25)),
        ("GENERATOR", dict(poly_order=2, coefficients=(1, 4, -2))),
        ("GENERATOR", dict(mode="POLYNOMIAL_FACTORISED", poly_order=2, coefficients=(1, 2, 3, -4))),
        ("FNGENERATOR", dict(function_type="COS", phase_multiplier=.5, use_additive=True, amplitude=2.75)),
        ("SMOOTH", dict(sigma=1.5, filter_width=4)),
    ]
    for curve, (kind, props) in zip(curves(), modifiers, strict=True):
        m = curve.modifiers.new(kind)
        for key, value in props.items():
            setattr(m, key, value)
        if kind == "ENVELOPE":
            for frame, low, high in [(-1, -3, 5), (7, -4, 2)]:
                point = m.control_points.add(frame)
                point.min, point.max = low, high
        if kind == "FNGENERATOR":
            m.use_influence, m.influence = True, .6


def curves():
    return bpy.data.objects["Cube"].animation_data.action.layers[0].strips[0].channelbags[0].fcurves


def snapshot():
    result = []
    for f in curves():
        m = f.modifiers[0]
        result.append((f.data_path, f.array_index, m.name, m.type, m.active, m.mute,
                       m.influence, m.use_influence, [f.evaluate(t / 4) for t in range(-32, 81)]))
    return result


def main(program):
    build()
    with tempfile.TemporaryDirectory() as folder:
        src, dst = (str(Path(folder) / name) for name in ("in.blend", "out.blend"))
        bpy.ops.wm.save_as_mainfile(filepath=src, compress=True)
        before = snapshot()
        subprocess.run([program, src, dst], check=True)
        bpy.ops.wm.open_mainfile(filepath=dst)
        after = snapshot()
        assert len(before) == len(after) == 9
        for a, b in zip(before, after):
            assert a == b, (a[:8], b[:8], max(abs(x - y) for x, y in zip(a[8], b[8])))
        print("All eight modifier types, including both generators: 1,017 evaluations match exactly.")


main(sys.argv[-1])
