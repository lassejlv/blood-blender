# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes files/, the images that the checks of reading use: chart.json cut to 21 by 13 pixels, saved by the
real Blender 5.3.1.

    ~/blender/blender --background --factory-startup --python files.py"""
import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "files"), exist_ok=True)
with open(os.path.join(HERE, "chart.json")) as f:
    chart = json.load(f)
a = np.array(chart["pixels"], np.float32).reshape(chart["height"], chart["width"], 4)[6:19, 10:31]
image = bpy.data.images.new("chart", a.shape[1], a.shape[0], alpha=True, float_buffer=True)
image.pixels.foreach_set(np.ascontiguousarray(a).ravel())
image.update()
scene = bpy.context.scene
settings = scene.render.image_settings
FILES = [
    ("PNG", "RGBA", "8"), ("PNG", "RGB", "8"), ("PNG", "BW", "8"), ("PNG", "RGBA", "16"), ("PNG", "BW", "16"),
    ("JPEG", "RGB", "8"), ("JPEG", "BW", "8"), ("BMP", "RGBA", "8"), ("BMP", "RGB", "8"), ("BMP", "BW", "8"),
    ("WEBP", "RGBA", "8"), ("WEBP", "RGB", "8"), ("TIFF", "RGBA", "8"), ("TIFF", "RGB", "16"), ("TIFF", "RGBA", "16"), ("TIFF", "BW", "8"),
    ("TARGA", "RGBA", "8"), ("TARGA", "BW", "8"), ("TARGA_RAW", "RGB", "8"), ("IRIS", "RGBA", "8"), ("IRIS", "BW", "8"),
    ("HDR", "RGB", "32"), ("DPX", "RGB", "10"), ("DPX", "RGBA", "16"), ("CINEON", "RGB", "10"),
    ("OPEN_EXR", "RGBA", "16"), ("OPEN_EXR", "RGB", "32"),
]
for kind, mode, depth in FILES:
    for display in ("sRGB", "Rec.2100-PQ") if (kind, mode, depth) == ("PNG", "RGBA", "16") else ("sRGB",):
        for quality in (75, 100) if kind == "WEBP" else (75,):
            scene.display_settings.display_device = display
            scene.view_settings.view_transform = "Standard"
            settings.file_format = kind
            settings.color_mode = mode
            settings.color_depth = depth
            settings.quality = quality
            settings.exr_codec = "ZIP"
            name = "_".join([kind.lower(), mode.lower(), depth] + ["pq"] * (display != "sRGB") + ["lossless"] * (kind == "WEBP" and quality == 100))
            image.save_render(os.path.join(HERE, "files", name + scene.render.file_extension), scene=scene)

# Files with layers, of the scene that ../compositor/oracle.py renders.
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "tools", "parity", "oracle")]
import drivers  # noqa: E402
import oracle  # noqa: E402

drivers.start()
drivers.clean()
with oracle.compositor().glow(["use_pass_z", "use_pass_normal"], False) as scene:
    settings = scene.render.image_settings
    settings.media_type, settings.color_depth, settings.exr_codec = "MULTI_LAYER_IMAGE", "16", "ZIP"
    for name, interleave in (("layers_parts", False), ("layers_interleaved", True)):
        settings.use_exr_interleave = interleave
        scene.render.filepath = os.path.join(HERE, "files", name + ".exr")
        bpy.ops.render.render(write_still=True)
