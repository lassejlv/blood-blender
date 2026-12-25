# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare a saved render that has text written over it. stamp.blood does the same.

The file and the scene have to be named alike on both sides, and what differs from run to run stays off."""
from pathlib import Path
import sys
import tempfile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document
import merging
import output


def check(case, writer):
    import items
    s = document.build()
    s.cycles.samples = 1
    s.camera.name = "Camera"
    r = s.render
    r.resolution_x, r.resolution_y = case.get("size", (400, 90))
    i = r.image_settings
    if case.get("layers"):
        i.media_type = "MULTI_LAYER_IMAGE"
    i.file_format = "OPEN_EXR_MULTILAYER" if case.get("layers") else "OPEN_EXR"
    i.color_depth, i.exr_codec, i.use_exr_interleave = "32", "ZIP", True
    for name in output.STAMPS:
        setattr(r, "use_stamp_" + name, name in case.get("shown", ["camera", "frame", "scene", "filename"]))
    r.stamp_note_text = case.get("note", "")
    s.frame_set(48)
    s.timeline_markers.new("Start", frame=3)
    pictures = []
    prop = case["feature"].rsplit(".", 1)[1]
    r.use_stamp = prop != "use_stamp"
    for props in ({}, case["props"]):
        for key, value in props.items():
            setattr(r, key, value)
        with tempfile.TemporaryDirectory() as folder:
            r.filepath = str(Path(folder) / "picture.exr")
            bpy.ops.render.render(write_still=True)
            pictures.append(merging.read(r.filepath))
    (before, _, _), (planes, about, kinds) = pictures
    out = {n: items.image(a.ravel().tolist(), a.shape[1], a.shape[0], 1, writer) for n, a in planes.items()}
    out["About"] = items.text([a for a in about if a.startswith("cycles.") and ".samples=" in a])
    out["Channels"] = items.text(kinds)
    return {"changed": any((before[n] != a).any() for n, a in planes.items()), "out": out}
