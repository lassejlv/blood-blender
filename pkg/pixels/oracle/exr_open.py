# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens files that pixels.exr wrote in Blender 5.3.1 itself: with its image loader and with the
OpenEXR module of its Python. BLOOD_TOOL is the program built by `blood build pixels.oracle.exr.main`.

    BLOOD_TOOL=... ~/blender/blender --background --factory-startup --python-exit-code 1 --python exr_open.py"""
import collections
import os
import subprocess
import tempfile

import bpy
import numpy as np
import OpenEXR

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures")
LOSSLESS = ["none", "rle", "zips", "zip", "piz"]
LOSSY = ["pxr24", "b44", "b44a", "dwaa", "dwab"]


def pixels(path):
    """What Blender's loader gives, or its refusal."""
    try:
        im = bpy.data.images.load(path)
    except RuntimeError:
        return None
    w, h = im.size
    a = np.empty(len(im.pixels), np.float32)
    if len(a):
        im.pixels.foreach_get(a)
    out = (im.type, w, h, a)
    bpy.data.images.remove(im)
    return out


def same(a, b):
    if a is None or b is None:
        return False
    return a[:3] == b[:3] and a[3].tobytes() == b[3].tobytes()


def module(path):
    out = []
    for p in OpenEXR.File(path, separate_channels=True).parts:
        out.append({k: (str(c.pixels.dtype), c.pixels.tobytes()) for k, c in p.channels.items()})
    return out


tally = collections.Counter()
with tempfile.TemporaryDirectory() as tmp:
    jobs, commands = [], []
    for folder, prefix in (("exr", "none_"), ("exr_blender", "")):
        for n in sorted(os.listdir(os.path.join(FIXTURES, folder))):
            if not n.endswith(".exr") or not n.startswith(prefix):
                continue
            # Blender 5.3.1 crashes on parts of different sizes, refuses the subsampled files and
            # leaves channels of these names unset.
            if any(x in n for x in ("deep", "parts.exr", "luma", "sparse")) and folder == "exr":
                continue
            source = os.path.join(FIXTURES, folder, n)
            for c in LOSSLESS + LOSSY:
                out = os.path.join(tmp, "%s-%s" % (c, n))
                commands.append("copy %s %s %s" % (source, out, c))
                jobs.append((c, n, source, out))
            if folder == "exr":
                out = os.path.join(tmp, "image-" + n)
                commands.append("image %s %s" % (source, out))
                jobs.append(("image", n, source, out))
    r = subprocess.run([os.environ["BLOOD_TOOL"]], input="\n".join(commands) + "\n", text=True, capture_output=True)
    assert r.returncode == 0, r.stderr
    for c, n, source, out in jobs:
        unset = n[:-4] in ("names_alpha", "names_rg", "names_ycc")
        if c == "image":
            tally["Blender, image written by write_image", same(pixels(out), pixels(source))] += 1
            continue
        got = module(out)
        assert len(got) and all(got), n
        if c in LOSSY:
            tally["module opens", c, True] += 1
            tally["Blender opens", c, pixels(out) is not None] += 1
            continue
        ok = got == module(source)
        tally["module, same samples", c, ok] += 1
        if not unset:
            mine = pixels(out)
            fine = same(mine, pixels(source))
            # A multilayer image has no pixels of its own: there this only says that Blender opens it.
            kind = "Blender, same pixels" if mine and len(mine[3]) else "Blender opens, multilayer"
            tally[kind, c, fine] += 1
            if not fine:
                print("DIFFERENT", c, n)
for k, v in sorted(tally.items(), key=str):
    print("RESULT", *k, v)
assert not any(k[-1] is False for k in tally)
