# SPDX-License-Identifier: GPL-3.0-or-later
"""Render frames 1 to 3 of a moving cube into image files, with frame 2 there already.
"exposure" is a compositor effect of that many stops. frames.blood reads the same words."""
from pathlib import Path
import sys
import tempfile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document


def exposed(s, stops):
    tree = bpy.data.node_groups.new("Exposed", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers, light, out = (tree.nodes.new(k) for k in ("CompositorNodeRLayers", "CompositorNodeExposure", "NodeGroupOutput"))
    light.inputs["Exposure"].default_value = stops
    tree.links.new(layers.outputs["Image"], light.inputs["Image"])
    tree.links.new(light.outputs["Image"], out.inputs["Image"])
    s.compositing_node_group = tree


def save(s, writer):
    import OpenImageIO as oiio
    import items
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / "f_2.png").write_bytes(b"old")
        s.render.filepath = str(Path(folder) / "f_#")
        bpy.ops.render.render(animation=True)
        out = {}
        files = sorted(Path(folder).iterdir())
        out["Files"] = [f.name + (" kept" if f.read_bytes() == b"old" else "") for f in files]
        for f in files:
            if f.read_bytes() == b"old":
                continue
            picture = oiio.ImageInput.open(str(f))
            pixels = picture.read_image(oiio.FLOAT)[::-1]
            picture.close()
            h, w, n = pixels.shape
            out[f.name] = (pixels.ravel().tolist(), w, h, n)
        return out


def check(case, writer):
    import items
    s = document.build()
    s.cycles.samples = 1
    cube = s.objects["Cube"]
    for frame, x in ((1, -0.71), (3, 0.71)):
        cube.location.x = x
        cube.keyframe_insert("location", index=0, frame=frame)
    s.frame_start, s.frame_end = 1, 3
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_depth = "8"
    if "exposure" in case:
        exposed(s, case["exposure"])
    before = save(s, writer)
    for key, value in case["props"].items():
        setattr(s.render, key, value)
    after = save(s, writer)
    out = {k: items.image(*v, writer) for k, v in after.items() if k != "Files"}
    out["Files"] = items.text(after["Files"])
    return {"changed": before != after, "out": out}
