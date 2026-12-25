# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the running, unzipped application, not a second headless session."""

import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import time


def pixels(path):
    with tempfile.TemporaryDirectory() as folder:
        bmp = Path(folder) / "frame.bmp"
        subprocess.run(["sips", "-s", "format", "bmp", str(path), "--out", str(bmp)],
                       check=True, stdout=subprocess.DEVNULL)
        data = bmp.read_bytes()
    start = struct.unpack_from("<I", data, 10)[0]
    width, height, _, depth = struct.unpack_from("<iiHH", data, 18)
    assert depth in (24, 32) and width > 0 and height != 0
    size = depth // 8
    stride = (width * size + 3) & ~3
    # Ignore palettes, timeline, outliner, controls and window chrome.
    return [data[row + x * size:row + x * size + 3]
            for y in range(abs(height) // 5, abs(height) * 4 // 5, 2)
            for row in [start + stride * (abs(height) - 1 - y if height > 0 else y)]
            for x in range(width // 12, width * 3 // 4, 2)]


def changed(before, after):
    assert len(before) == len(after) and len(before) > 1000
    return sum(max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2])) > 12
               for a, b in zip(before, after))


def call(stream, tool, **args):
    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": tool, "arguments": args}}
    stream.write(json.dumps(request).encode() + b"\n")
    stream.flush()
    reply = json.loads(stream.readline())
    assert "error" not in reply and not reply["result"].get("isError"), reply
    return reply["result"]["content"][0]["text"]


def main(window, proof):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(20)
        client.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], "blood-blender.sock"))
        stream = client.makefile("rwb")
        before = pixels(proof / "window.png")
        assert "Suzanne" not in call(stream, "scene")
        for op, args, name in [
            ("mesh.primitive_monkey_add", {"location": [0, 3, 0], "size": 3}, "add"),
            ("view3d.rotate", {"dx": 93, "dy": 31}, "orbit"),
            ("view3d.move", {"dx": 52, "dy": -38}, "pan"),
            ("view3d.zoom", {"factor": 0.75}, "zoom"),
            ("ed.undo", {}, "undo"),
        ]:
            call(stream, "run", op=op, args=args)
            assert ("Suzanne" in call(stream, "scene")) == (name != "undo"), op
            path = proof / (name + ".png")
            for _ in range(10):
                time.sleep(0.4)
                subprocess.run(["screencapture", "-x", "-o", "-l", window, str(path)], check=True)
                after = pixels(path)
                difference = changed(before, after)
                if difference > len(before) // 1000:
                    break
            else:
                raise RuntimeError(f"{op} did not visibly change the viewport")
            print(f"{op}: {difference}/{len(before)} viewport samples changed", flush=True)
            before = after


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
