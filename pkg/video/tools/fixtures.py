# SPDX-License-Identifier: GPL-3.0-or-later
"""Has Blender write the movies that the checks read, one for each codec and container it offers.

    ~/blender/blender -b --factory-startup -P pkg/video/tools/fixtures.py
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "../../tools/parity/oracle")]
sys.dont_write_bytecode = True

import drivers  # noqa: E402
import items  # noqa: E402
import oracle  # noqa: E402

MOVIES = [
    ("h264", "MPEG4", "H264", "AAC", {}), ("h265", "MKV", "H265", "FLAC", {}), ("vp9", "WEBM", "WEBM", "OPUS", {"color_mode": "RGBA"}),
    ("av1", "MKV", "AV1", "NONE", {"size": [256, 192], "color_depth": "10"}), ("mpeg1", "MPEG1", "MPEG1", "MP2", {}),
    ("mpeg2", "MPEG2", "MPEG2", "AC3", {}), ("theora", "OGG", "THEORA", "VORBIS", {}), ("mpeg4", "AVI", "MPEG4", "MP3", {}),
    ("flash", "FLASH", "FLASH", "MP3", {"props": {"audio_mixrate": 44100}}), ("prores", "QUICKTIME", "PRORES", "PCM", {"color_depth": "10"}),
    ("dv", "DV", "DV", "NONE", {"size": [720, 480], "frames": 2, "fps": 30, "fps_base": 1.001}),
    ("dnxhd", "QUICKTIME", "DNXHD", "NONE", {"size": [1280, 720], "frames": 1, "props": {"video_bitrate": 60000}}),
    ("ffv1", "MKV", "FFV1", "NONE", {"color_mode": "RGBA", "color_depth": "16", "frames": 3}), ("huffyuv", "AVI", "HUFFYUV", "NONE", {"frames": 3}),
    ("png", "QUICKTIME", "PNG", "NONE", {"color_mode": "RGBA", "frames": 6}), ("qtrle", "QUICKTIME", "QTRLE", "NONE", {"color_mode": "BW", "frames": 6}),
]

drivers.start()
for name, container, codec, audio, more in MOVIES:
    drivers.clean()
    case = {"container": container, "codec": codec, "props": {}, **more}
    if audio != "NONE":
        case["audio"] = audio
    with tempfile.TemporaryDirectory() as folder:
        made = oracle.render_movie(case, items.Writer(folder, name))
        shutil.copy(made, os.path.join(HERE, "fixtures", name + os.path.splitext(made)[1]))
