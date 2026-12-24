# SPDX-License-Identifier: GPL-3.0-or-later
"""Estimate Blender 5.3.1 node_composite_{anti_aliasing,filter,tone_map,displace,lens_distortion}.cc
costs by subtracting a one-node render from a nine-node render with the same input and output size.
Run on one CPU with Blender --background --factory-startup -t 1 --python pkg/pixels/oracle/effects_time.py
and compare with effects_time.blood. Includes graph overhead; not a microbenchmark.
"""
from pathlib import Path
import shutil
from statistics import median
import sys
from time import perf_counter

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place


def timing(kind, values):
    c = place.Place()
    c.file.format.exr_codec = "NONE"
    a = (np.arange(256 * 256 * 4) * 7919 % 1009).astype(np.float32) / 1009
    image = c.image(a.reshape((256, 256, 4)))
    out = image
    for i in range(9):
        links = {"Image": out}
        if kind == "Displace":
            links["Displacement"] = image
        out = c.node("CompositorNode" + kind, values, links).outputs[0]
        if i == 0:
            first = out
    c.want("time", first)

    def measure(socket):
        c.tree.links.new(socket, c.file.inputs[0])
        t = perf_counter()
        bpy.ops.render.render()
        return perf_counter() - t

    measure(first)
    measure(out)
    times = [(measure(out) - measure(first)) * 1000 / 8 for _ in range(7)]
    print("ms/node", kind, round(median(times), 3), [round(t, 3) for t in times])
    shutil.rmtree(c.dir)


timing("AntiAliasing", {})
timing("Filter", {"Type": "Sobel"})
timing("Tonemap", {})
timing("Displace", {})
timing("Lensdist", {"Distortion": 0.25, "Dispersion": 0.1})
