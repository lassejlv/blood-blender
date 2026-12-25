# SPDX-License-Identifier: GPL-3.0-or-later
"""How far `eevee`'s pictures are from Blender's: python3 compare.py FOLDER [NAME ..]

Errors are of 8-bit display values (Standard view). FOLDER/NAME.side.png is Blender, Blood, and ten
times the difference.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def show(x):
    x = np.clip(x, 0, 1)
    return np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055) * 255


folder, *names = sys.argv[1:]
folder = Path(folder)
for name in names or sorted(p.stem for p in folder.glob("*.json")):
    s = json.loads((folder / f"{name}.json").read_text())
    a, b = (np.fromfile(folder / f"{name}.{k}", "<f4").reshape(s["height"], s["width"], 4) for k in ("ref.f32", "f32"))
    x, y = show(a[..., :3]), show(b[..., :3])
    d = np.abs(x - y)
    print(f"{name:8} mean {d.mean():.3f}  p99 {np.percentile(d, 99):.2f}  max {d.max():.1f}  over 8: {(d.max(-1) > 8).mean() * 100:.2f} %")
    n = len(s["objects"])
    if len(s["materials"]) == n and n > 20:
        side = int(np.ceil(np.sqrt(n)))
        size = s["width"] / side
        for i in range(n):
            r, c = i // side, i % side
            e = d[int(r * size):int((r + 1) * size), int(c * size):int((c + 1) * size)].mean()
            if e > 1:
                kinds = [w for w in s["materials"][i].splitlines() if w.startswith("node") and not any(k in w for k in ("Output", "Emission", "TexCoord", "SeparateXYZ"))]
                op = [w.split("\t")[-1] for w in s["materials"][i].splitlines() if any(k in w for k in ("operation", "blend_type", "_type\t", "\tmode\t"))]
                print(f"   tile {i}: mean {e:.2f} {kinds[:1]} {op}")
    Image.fromarray(np.concatenate([x, y, np.clip(d * 10, 0, 255)], 1).round().astype(np.uint8)).save(folder / f"{name}.side.png")
