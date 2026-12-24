# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender 5.3.1 and its OpenEXR 3.4.10 module against the Blood HTJ2K reader and writer.

blood build pixels.oracle.exr.main -o /tmp/exr_tool
~/blender/blender --background --factory-startup --python-exit-code 1 --python pkg/pixels/oracle/exr_ht.py -- /tmp/exr_tool
"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
import OpenEXR as exr

OUT = Path(__file__).resolve().parents[1] / "fixtures/exr_ht"
SOC = b"\xff\x4f\xff\x51"


def dump(path):
    """The exact layout of pixels.oracle.exr.dump for a single scanline part."""
    file = exr.File(str(path), separate_channels=True)
    channels = file.channels()
    h, w = next(iter(channels.values())).pixels.shape
    data = bytearray(struct.pack("<6I", 1, 1, 0, 0, w, h))
    for name in sorted(channels):
        channel = channels[name]
        data.extend(name.encode() + b"\0" + bytes([int(channel.type())]))
        data.extend(channel.pixels.tobytes())
    return data


def hash_bytes(data):
    h = 0xCBF29CE484222325
    for b in data:
        h = (h ^ b) * 0x100000001B3 & (1 << 64) - 1
    return f"{h:016x}"


def blender_pixels(path):
    im = bpy.data.images.load(str(path), check_existing=False)
    try:
        a = np.empty(len(im.pixels), np.float32)
        assert a.size == im.size[0] * im.size[1] * 4 and a.size > 0
        im.pixels.foreach_get(a)
        return a
    finally:
        bpy.data.images.remove(im)


def make_files():
    OUT.mkdir(exist_ok=True, parents=True)
    scene = bpy.context.scene
    f = scene.render.image_settings
    f.media_type, f.file_format = "IMAGE", "OPEN_EXR"
    f.color_mode, f.color_depth, f.exr_codec = "RGBA", "16", "HTJ2K"
    # Uneven edges, several chunks, and a tile-wide patch of exact zeroes for the inclusion tree.
    y, x = np.mgrid[:259, :43].astype(np.float32)
    rgba = np.stack([x / 16, y / 128, (x - y) / 64, np.ones_like(x)], -1)
    image = bpy.data.images.new("HT", 43, 259, float_buffer=True, alpha=True)
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.save_render(str(OUT / "blender32.exr"), scene=scene)
    bpy.data.images.remove(image)
    exr.File({"compression": exr.HTJ2K256_COMPRESSION}, {"RGBA": rgba}).write(str(OUT / "rgba256.exr"))
    y, x = np.mgrid[:67, :269]
    bits = np.zeros(x.shape, np.uint32)
    bits[:2] = np.random.default_rng(12).integers(0, 2**32, bits[:2].shape, dtype=np.uint32)
    bits[-1, :5] = [0x80000000, 0x7FC12345, 0xFF800000, 0xFFFFFFFF, 0x7F800000]
    channels = {"Z": bits.view(np.float32), "id": bits, "Y": (x - y).astype(np.float16)}
    exr.File({"compression": exr.HTJ2K256_COMPRESSION}, channels).write(str(OUT / "mixed256.exr"))


def check(tool):
    paths = sorted(OUT.glob("*.exr"))
    expected = []
    with tempfile.TemporaryDirectory() as tmp:
        commands, copies = [], []
        for path in paths:
            assert SOC in path.read_bytes()
            commands.append(f"dump {path} {tmp}/{path.stem}.raw")
            for lines in (32, 256):
                target = Path(tmp) / f"{lines}_{path.name}"
                commands.append(f"copy {path} {target} htj2k{lines}")
                copies.append((path, target, lines))
        subprocess.run([tool], input="\n".join(commands) + "\n", text=True, check=True)
        for path in paths:
            raw = dump(path)
            assert raw == (Path(tmp) / f"{path.stem}.raw").read_bytes(), path
            expected.append(f"{path.name} {hash_bytes(raw)}")
            print("Blood read", path.name, len(raw), "bytes, 0 differing")
        for path, target, lines in copies:
            assert SOC in target.read_bytes()
            assert exr.File(str(target)).header()["compression"] == getattr(exr, f"HTJ2K{lines}_COMPRESSION")
            assert dump(path) == dump(target), target
            print("OpenEXR read", target.name, "0 differing bytes")
            if not path.name.startswith("mixed"):
                a, b = blender_pixels(path), blender_pixels(target)
                assert a.tobytes() == b.tobytes(), target
                print("Blender read", target.name, a.size, "values, max error", np.abs(a - b).max())
    (OUT / "expected.txt").write_text("\n".join(expected) + "\n")


if __name__ == "__main__":
    print(bpy.app.version_string, exr.__version__)
    make_files()
    check(sys.argv[sys.argv.index("--") + 1])
