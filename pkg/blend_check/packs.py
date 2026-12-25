# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes packs.blend, a file with images, sounds and a font that are packed or beside it:
~/blender/blender -b --factory-startup -P pkg/blend_check/packs.py"""
import os
import shutil
import wave

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "fonts", "NotoSansHebrew-Regular.woff2")
TMP = "/tmp/blood blender packs/"
data = bpy.data


def held(blocks, name, file, path, pack):
    os.makedirs(os.path.dirname(TMP + path), exist_ok=True)
    shutil.copy(TMP + file, TMP + path)
    x = blocks.load(TMP + path)
    x.name, x.use_fake_user, x.filepath = name, True, "//" + path
    if pack:
        x.pack()


bpy.ops.wm.read_factory_settings(use_empty=True)
os.makedirs(TMP, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=TMP + "a.blend")
made = data.images.new("Made", 4, 4)
made.filepath_raw, made.file_format = TMP + "a.png", "PNG"
made.save()
data.images.remove(made)
with wave.open(TMP + "a.wav", "wb") as w:
    w.setparams((1, 2, 8000, 0, "NONE", ""))
    w.writeframes(bytes(200))
shutil.copy(FONT, TMP + "a.woff2")
held(data.images, "Outside", "a.png", "wood.png", False)
held(data.images, "Inside", "a.png", "deep/inside.png", True)
nameless = data.images.new("Nameless", 4, 4)
nameless.use_fake_user = True
nameless.pixels[0] = 0.5
nameless.pack()
held(data.sounds, "Outside", "a.wav", "beep.wav", False)
held(data.sounds, "Inside", "a.wav", "deep/inside.wav", True)
held(data.fonts, "Outside", "a.woff2", "letters.woff2", False)
shutil.rmtree(TMP)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "packs.blend"), compress=True, relative_remap=False)
os.path.exists(os.path.join(HERE, "packs.blend1")) and os.remove(os.path.join(HERE, "packs.blend1"))
for x in (*data.images, *data.sounds, *data.fonts):
    print("HAS", type(x).__name__, x.name, x.filepath, x.packed_file and x.packed_file.size)
