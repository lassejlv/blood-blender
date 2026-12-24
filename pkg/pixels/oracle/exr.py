# SPDX-License-Identifier: GPL-3.0-or-later
"""The fixtures of pkg/pixels/exr, and a two-way check of pixels.exr against OpenEXR 3.4.10.

    python3 exr.py fixtures            writes fixtures/exr: files and hashes made by OpenEXR's C++ library
    python3 exr.py check BLOOD_TOOL    compares every codec and layout, both ways, on the larger set

EXR_REF names the program built from exr_ref.cpp:

    git clone -b v3.4.10 https://github.com/AcademySoftwareFoundation/openexr
    cmake -S openexr -B build -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTING=OFF -DCMAKE_INSTALL_PREFIX=$PREFIX
    cmake --build build --target install
    cp build/external/OpenJPH/src/core/libopenjph.a $PREFIX/lib
    g++ -O2 -std=c++17 -I$PREFIX/include/OpenEXR -I$PREFIX/include/Imath exr_ref.cpp -o exr_ref \\
        -Wl,--start-group $PREFIX/lib/*.a -Wl,--end-group -lpthread

BLOOD_TOOL is `blood build pixels.oracle.exr.main`."""
import collections
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "..", "fixtures", "exr")
REF = os.environ.get("EXR_REF", "exr_ref")
CODECS = ["none", "rle", "zips", "zip", "piz", "pxr24", "b44", "b44a", "dwaa", "dwab"]


def ref(*args):
    return subprocess.run([REF, *args], check=True, capture_output=True, text=True).stdout


def hashes(paths):
    """Name to hash of the samples, as OpenEXR reads them."""
    out = subprocess.run([REF, "hash", *paths], capture_output=True, text=True).stdout
    return dict(line.split(" ", 1) for line in out.splitlines())


def fnv(path):
    h = 0xCBF29CE484222325
    with open(path, "rb") as f:
        for b in f.read():
            h = (h ^ b) * 0x100000001B3 & (1 << 64) - 1
    return "%016x" % h


def fixtures():
    shutil.rmtree(FIXTURES, ignore_errors=True)
    os.makedirs(FIXTURES)
    ref("gen", FIXTURES, "small")
    for n in os.listdir(FIXTURES):
        if n.startswith("htj2k") and n != "htj2k32_half.exr":
            os.remove(os.path.join(FIXTURES, n))
    names = sorted(os.listdir(FIXTURES))
    lines = ["read %s %s" % x for x in sorted(hashes([os.path.join(FIXTURES, n) for n in names]).items())]
    # What OpenEXR makes of the same samples in another codec: the hash of the samples it then reads,
    # and that of the file, which only says something where no deflate is involved.
    with tempfile.TemporaryDirectory() as tmp:
        for n in names:
            if not n.startswith("none_") or "deep" in n or n == "none_parts.exr":
                continue
            for c in CODECS:
                to = os.path.join(tmp, "x.exr")
                ref("copy", os.path.join(FIXTURES, n), to, c)
                same = fnv(to) if c in ("none", "rle", "piz", "b44", "b44a") else "-"
                lines.append("copy %s %s %s %s" % (n, c, hashes([to])["x.exr"], same))
    with open(os.path.join(FIXTURES, "hashes.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    size = sum(os.path.getsize(os.path.join(FIXTURES, n)) for n in os.listdir(FIXTURES))
    print(len(names), "files,", len(lines), "hashes,", size, "bytes")


def blood(tool, commands):
    return subprocess.run([tool], input="\n".join(commands) + "\n", capture_output=True, text=True)


def check(tool):
    tally = collections.Counter()
    with tempfile.TemporaryDirectory() as tmp:
        gen, a, b = (os.path.join(tmp, d) for d in ("gen", "ref", "blood"))
        for d in (gen, a, b):
            os.mkdir(d)
        ref("gen", gen)
        names = [n for n in sorted(os.listdir(gen)) if not n.startswith("htj2k")]
        paths = [os.path.join(gen, n) for n in names]
        want = hashes(paths)
        got = dict(x.split(" ", 1) for x in blood(tool, ["hash " + p for p in paths]).stdout.splitlines())
        for n in names:
            ok = want[n] == got.get(n)
            tally["read", n.split("_")[0], ok] += 1
            if not ok:
                print("read", n, want[n], got.get(n))
        commands = []
        for n in names:
            if not n.startswith("none_") or "deep" in n:
                commands.append("copy %s %s" % (os.path.join(gen, n), os.path.join(b, n)))
                shutil.copy(os.path.join(gen, n), os.path.join(a, n))
                continue
            for c in CODECS:
                ref("copy", os.path.join(gen, n), os.path.join(a, c + "-" + n), c)
                commands.append("copy %s %s %s" % (os.path.join(gen, n), os.path.join(b, c + "-" + n), c))
        print(blood(tool, commands).stderr, end="")
        want = hashes([os.path.join(a, n) for n in sorted(os.listdir(a))])
        got = hashes([os.path.join(b, n) for n in sorted(os.listdir(b))])
        for n in want:
            codec = n.split("-")[0].split("_")[0]
            if "-" not in n and codec in ("pxr24", "b44", "b44a", "dwaa", "dwab"):
                continue  # packed a second time, so not the same samples
            ok = want[n] == got.get(n)
            same = n in got and open(os.path.join(a, n), "rb").read() == open(os.path.join(b, n), "rb").read()
            tally["write", codec, ("same bytes" if same else "same samples") if ok else False] += 1
            if not ok:
                print("write", n, want[n], got.get(n))
    for k, v in sorted(tally.items(), key=str):
        print(*k, v)


if __name__ == "__main__":
    {"fixtures": fixtures, "check": check}[sys.argv[1]](*sys.argv[2:])
