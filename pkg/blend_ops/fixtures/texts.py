# SPDX-License-Identifier: GPL-3.0-or-later
"""Texts in a file of the real Blender: blender -b --factory-startup -P texts.py -- texts.blend"""
import sys
import bpy

for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
bpy.ops.outliner.orphans_purge(do_recursive=True)
a = bpy.data.texts.new("note.py")
a.write("def f(æ):\n\treturn '日本' + æ\n")
a.indentation = "TABS"
a.use_module = True
a.select_set(0, 6, 1, 11)
b = bpy.data.texts.new("empty")
b.filepath = "//other/file.txt"
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1], compress=True)
