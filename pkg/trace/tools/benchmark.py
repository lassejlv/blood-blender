# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b -t 4 -P pkg/trace/tools/benchmark.py -- /absolute/path/to/trace"""
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter
import zlib
import struct

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export as x
import scenes


exe = sys.argv[sys.argv.index("--") + 1]


def run(folder, name):
    text = subprocess.check_output([exe, folder, name], stderr=subprocess.STDOUT, text=True)
    build, render = re.search(r"build ([\d.e+-]+) s, render ([\d.e+-]+) s", text).groups()
    return float(build) + float(render)


def primary(folder):
    scenes.primary()
    x.finish(folder, "primary")
    s = bpy.context.scene
    rays = s.render.resolution_x * s.render.resolution_y * s.cycles.samples
    blood, cycles = [], []
    for _ in range(3):
        blood.append(run(folder, "primary"))
        start = perf_counter()
        bpy.ops.render.render(write_still=False)
        cycles.append(perf_counter() - start)
    for engine, times in (("Cycles", cycles), ("Blood", blood)):
        print(f"{engine}: median {median(times):.4f} s, {rays / median(times) / 1e6:.3f} million primary rays/s")


def rms(data):
    return np.sqrt(np.mean(np.square(data, dtype=np.float64)))


def compare_noise(folder):
    scenes.many_lights()
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y = 24, 16
    pairs = {}
    for count in (16, 64, 4096):
        s.cycles.samples = count
        name = f"lights-{count}"
        x.finish(folder, name)
        run(folder, name)
        b = (Path(folder) / (name + ".trace")).read_bytes()
        at = 8 + struct.unpack_from("<I", b, 4)[0]
        raw = np.frombuffer(zlib.decompress(b[at:]), np.uint8).reshape(4, -1).T.tobytes()
        ref = np.frombuffer(raw, "<f4", offset=24).reshape(-1, 4)[:, :3]
        mine = np.fromfile(Path(folder) / (name + ".mine"), "<f4").reshape(-1, 4)[:, :3]
        pairs[count] = ref, mine
    target = pairs[4096][0]
    for count, (ref, mine) in pairs.items():
        print(f"{count} spp: paired RMS {rms(ref - mine):.7g}; RMS from Cycles 4096: Cycles {rms(ref - target):.7g}, Blood {rms(mine - target):.7g}")


with tempfile.TemporaryDirectory() as folder:
    primary(folder)
    compare_noise(folder)
