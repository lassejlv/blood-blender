# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes paths.blend, a file that names files of every kind:
~/blender/blender -b --factory-startup -P pkg/blend_check/paths.py"""
import os
import shutil
import wave

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
FAR = "/nowhere/media/"

bpy.ops.wm.read_factory_settings(use_empty=True)
data = bpy.data


def image(name, source, path):
    im = data.images.new(name, 4, 4)
    im.source, im.filepath, im.use_fake_user = source, path, True
    return im


image("Beside", "FILE", "//wood.png")
image("Far", "FILE", FAR + "stone.png")
image("Loose", "FILE", "loose.png")
image("Up", "FILE", "//../up/./here.png")
image("Nameless", "FILE", "")
image("Tiles", "TILED", "//skin.<UDIM>.png")
image("Frames", "SEQUENCE", FAR + "frame_0001.png")
packed = data.images.new("Packed", 4, 4)
packed.pack()
packed.filepath, packed.use_fake_user = FAR + "packed.png", True
text = data.texts.new("notes.txt")
text.filepath = FAR + "notes.txt"
data.texts.new("Unsaved")

scene = bpy.context.scene
mesh = data.meshes.new("Sea")
mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
sea = data.objects.new("Sea", mesh)
scene.collection.objects.link(sea)
sea.modifiers.new("Ocean", "OCEAN").filepath = FAR + "ocean"
sea.modifiers.new("Cache", "MESH_CACHE").filepath = "//sea.mdd"
sea.modifiers.new("Empty Cache", "MESH_CACHE")

material = data.materials.new("Lamp")
material.use_nodes = True
material.use_fake_user = True
for name, mode, path in (("Lamp", "EXTERNAL", FAR + "lamp.ies"), ("Inside", "INTERNAL", FAR + "unused.ies")):
    node = material.node_tree.nodes.new("ShaderNodeTexIES")
    node.name, node.mode, node.filepath = name, mode, path
tree = data.node_groups.new("Import", "GeometryNodeTree")
tree.use_fake_user = True
tree.nodes.new("GeometryNodeImportOBJ").inputs[0].default_value = FAR + "wheel.obj"
tree.nodes.new("GeometryNodeImportSTL")

edit = scene.sequence_editor_create()
strips = edit.strips
frames = strips.new_image("Shots", FAR + "shot_1.png", 1, 1)
for n in (2, 3):
    frames.elements.append("shot_%d.png" % n)
strips.new_image("Still", "//still.png", 2, 1)
# A sound has to be there when it is added.
BEEP = "/tmp/blood blender paths/beep.wav"
os.makedirs(os.path.dirname(BEEP), exist_ok=True)
with wave.open(BEEP, "wb") as w:
    w.setparams((1, 2, 8000, 0, "NONE", ""))
    w.writeframes(bytes(1600))
strips.new_sound("Beep", BEEP, 3, 1)
shutil.rmtree(os.path.dirname(BEEP))
smoke = data.objects.new("Smoke", mesh)
scene.collection.objects.link(smoke)
smoke.modifiers.new("Dust", "PARTICLE_SYSTEM")
smoke.modifiers.new("Hair", "PARTICLE_SYSTEM")
smoke.particle_systems[1].settings.type = "HAIR"
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "paths.blend"), compress=True, relative_remap=False)
os.path.exists(os.path.join(HERE, "paths.blend1")) and os.remove(os.path.join(HERE, "paths.blend1"))
print(*bpy.utils.blend_paths(absolute=False, packed=True, local=False), sep="\n")
