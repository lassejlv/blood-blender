# SPDX-License-Identifier: GPL-3.0-or-later
"""Both Cryptomatte nodes, and how Blender reads and writes their names, for
pkg/pixels/comp/cryptomatte_tests.blood."""
import os
import struct
import sys
import tempfile

import bpy
import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import base
import comp
import matte
import pxf

NAMES = ["Cube", "Suzanne", "a", "ab", "abc", "abcd", "Lampe \u00f8st", "Material.001", "x" * 62, "with space"]
NUMBERS = ["0.1", "1", "-3.5e-12", "123456789", "1e10", "1.17549435e-38", "3.40282347e+38", "0.000123456789",
           "0.00001", "99999999.5", "-7", "0.3333333333", "16777217", "5e-324"]

c = matte.Cases()


def murmur3(data):
    """The identifier of a name. Blender does not show it to Python, so `check` proves this copy."""
    m, h = 0xffffffff, 0
    turn = lambda x, r: (x << r | x >> (32 - r)) & m
    mix = lambda k: turn(k * 0xcc9e2d51 & m, 15) * 0x1b873593 & m
    whole = len(data) // 4 * 4
    for i in range(0, whole, 4):
        h = (turn(h ^ mix(int.from_bytes(data[i:i + 4], "little")), 13) * 5 + 0xe6546b64) & m
    if whole < len(data):
        h ^= mix(int.from_bytes(data[whole:], "little"))
    h ^= len(data)
    h = (h ^ h >> 16) * 0x85ebca6b & m
    h = (h ^ h >> 13) * 0xc2b2ae35 & m
    return h ^ h >> 16


def encoded(name):
    h = murmur3(name.encode())
    return h & 0x807fffff | min(max(h >> 23 & 255, 1), 254) << 23


def text_of(matte_id):
    n = c.tree.nodes.new("CompositorNodeCryptomatte")
    n.matte_id = matte_id
    text = n.matte_id
    c.tree.nodes.remove(n)
    return text


def as_float(bits):
    return struct.unpack("<f", struct.pack("<I", bits))[0]


lines = []
for name in NAMES:
    lines.append("name\t%s\t%d" % (name, encoded(name)))
for number in NUMBERS:
    lines.append("number\t%s\t%s" % (number, text_of("<%s>" % number)))
mixed = " Cube , <0.25>,,Suzanne,<-1e-5> "
lines.append("list\t%s\t%s" % (mixed, text_of(mixed)))
os.makedirs(os.path.join(pxf.FIXTURES, "cryptomatte"), exist_ok=True)
with open(os.path.join(pxf.FIXTURES, "cryptomatte", "names.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

ids = [as_float(encoded(n)) for n in ("Cube", "Suzanne", "abc", "Material.001")]


def layer(w, h, seed):
    """Two ranks a pixel: an identifier and its coverage, twice."""
    r = np.random.default_rng(seed)
    a = np.zeros((h, w, 4), np.float32)
    a[..., 0::2] = np.array(ids, np.float32)[r.integers(0, len(ids), (h, w, 2))]
    a[..., 1::2] = r.uniform(0, 0.5, (h, w, 2))
    return a


layers = [layer(48, 32, s) for s in (1, 2, 3)]
for i, a in enumerate(layers):
    pxf.save("cryptomatte/layer_%d" % i, a)
photo, wild = c.image(base.photo(48, 32)), c.image(comp.noise(45, 31, 2, -1, 3))


def wants(name, n, everything=True):
    c.want(name + "_matte", n.outputs["Matte"])
    if everything:
        c.want(name + "_image", n.outputs["Image"])
        c.want(name + "_pick", n.outputs["Pick"])


def legacy(name, image, matte_id, sources, everything=True):
    links = {i + 1: c.image(a) for i, a in enumerate(sources)}
    n = c.node("CompositorNodeCryptomatte", props={"matte_id": matte_id})
    c.tree.links.new(image, n.inputs["Image"])
    for i, v in links.items():
        c.tree.links.new(v, n.inputs[i])
    wants(name, n, everything)


legacy("legacy", photo, "Cube,abc", layers)
legacy("legacy_one", photo, "Suzanne,Suzanne", layers[:1], False)
legacy("legacy_none", photo, "", layers[:1], False)

# A multilayer image, as a renderer writes it.
path = os.path.join(tempfile.mkdtemp(prefix="pixels-crypto-"), "layers.exr")
spec = oiio.ImageSpec(48, 32, 12, oiio.FLOAT)
spec.channelnames = ["ViewLayer.CryptoObject%02d.%s" % (i, ch) for i in range(3) for ch in "RGBA"]
KEY = "cryptomatte/1234567/"
spec.attribute(KEY + "name", "ViewLayer.CryptoObject")
spec.attribute(KEY + "hash", "MurmurHash3_32")
spec.attribute(KEY + "conversion", "uint32_to_float32")
spec.attribute(KEY + "manifest", "{}")
buf = oiio.ImageBuf(spec)
buf.set_pixels(oiio.ROI(), np.concatenate(layers, 2)[::-1].copy())
assert buf.write(path), buf.geterror()
image = bpy.data.images.load(path)
n = c.node("CompositorNodeCryptomatteV2", props={"source": "IMAGE"})
n.image = image
n.matte_id = "Suzanne,Material.001"
c.tree.links.new(wild, n.inputs["Image"])
wants("image", n)

# One pixel for every name; its node must find it there and nowhere else.
row = np.zeros((32, 48, 4), np.float32)
row[0, :len(NAMES), 0] = [as_float(encoded(n)) for n in NAMES]
row[0, :len(NAMES), 1] = 1
for i, name in enumerate(NAMES):
    legacy("check_%d" % i, photo, name, [row], False)
found = c.run("cryptomatte", save=False)
for i in range(len(NAMES)):
    a = found.pop("check_%d_matte" % i)
    assert np.argwhere(a[..., 0] == 1).tolist() == [[0, i]], NAMES[i]
for name, a in found.items():
    pxf.save(os.path.join("cryptomatte", name), a)
