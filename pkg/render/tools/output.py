# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the saved PNG: its name, its 8 bit pixels, its resolution and its text."""
from pathlib import Path
import struct
import sys
import tempfile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document

STAMPS = ("camera", "date", "filename", "frame", "frame_range", "hostname", "lens", "marker", "memory", "note",
          "render_time", "scene", "sequencer_strip", "time")
# Blender always adds these, and they differ from run to run.
VOLATILE = ("cycles.", "Software", "Date", "RenderTime", "Memory", "Hostname")


def chunks(data):
    at = 8
    while at < len(data):
        size = struct.unpack(">I", data[at:at + 4])[0]
        yield data[at + 4:at + 8], data[at + 8:at + 8 + size]
        at += size + 12


def save(s, name):
    import OpenImageIO as oiio
    with tempfile.TemporaryDirectory() as folder:
        s.render.filepath = str(Path(folder) / name)
        bpy.ops.render.render(write_still=True)
        path = next(Path(folder).iterdir())
        lines, ppm = [], [0, 0]
        for kind, body in chunks(path.read_bytes()):
            if kind == b"tEXt":
                key, value = body.split(b"\0", 1)
                if not key.decode("latin-1").startswith(VOLATILE):
                    lines.append(f"{key.decode('latin-1')}={value.decode('utf-8')}")
            if kind == b"pHYs":
                ppm = struct.unpack(">II", body[:8])
        picture = oiio.ImageInput.open(str(path))
        pixels = picture.read_image(oiio.FLOAT)[::-1]
        picture.close()
        return path.name, sorted(lines), ppm, pixels


def check(case, writer):
    import items
    s = document.build()
    s.cycles.samples = 1 if "dither" not in case["feature"] else 16
    s.camera.name = "Camera"
    s.camera.data.lens = case.get("lens", 50.0)
    r = s.render
    r.fps, r.fps_base = case.get("fps", 24), case.get("fps_base", 1.0)
    s.frame_start, s.frame_end = case.get("range", (1, 250))
    for name, frame in case.get("markers", []):
        s.timeline_markers.new(name, frame=frame)
    s.frame_set(case.get("frame", 48))
    r.image_settings.file_format = "PNG"
    r.image_settings.color_depth = "8"
    for name in STAMPS:
        setattr(r, "use_stamp_" + name, False)
    if ".fps" in case["feature"]:
        r.use_stamp_time = True
    if case["feature"].endswith("stamp_note_text"):
        r.use_stamp_note = True
    if case["feature"].endswith("use_stamp_note"):
        r.stamp_note_text = "Made in Blood"
    name = case.get("file", "picture.png")
    before = save(s, name)
    props = dict(case.get("props", {}))
    name = props.pop("filepath", name)
    for key, value in props.items():
        setattr(r, key, value)
    path, lines, ppm, pixels = save(s, name)
    changed = before[:3] != (path, lines, ppm) or not (before[3] == pixels).all()
    h, w, n = pixels.shape
    return {"changed": changed, "out": {
        "File": items.text([path]),
        "Text": items.text(lines),
        "Pixels per metre": items.values([float(x) for x in ppm], writer, 2),
        "Picture": items.image(pixels.ravel().tolist(), w, h, n, writer),
    }}
