# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes a small file with an old Blender. Works from 2.79 on.

blender-2.79b/blender --background --factory-startup --python tools/make_old.py -- fixtures/old_279_32.blend
"""
import sys

import bpy

D = bpy.data
sc = bpy.context.scene
old = bpy.app.version < (2, 80, 0)


def link(ob):
    (sc.objects if old else sc.collection.objects).link(ob)
    return ob


me = D.meshes.new("Pyramid")
me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0.25), (-1, 1, 0), (0, 0, 1.5)], [],
               [(0, 1, 2, 3), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
(me.uv_textures if old else me.uv_layers).new(name="Uv")
ob = link(D.objects.new("Pyramid", me))
ob.location, ob.rotation_euler, ob.scale = (1.5, -2.25, 0.1), (0.1, 0.2, 0.3), (1, 2, 0.5)
ob["number"], ob["words"] = 7, "blood"
ob.vertex_groups.new(name="Left").add([0, 3], 0.75, "REPLACE")
ob.shape_key_add(name="Basis")
ob.shape_key_add(name="Tall").value = 0.4
for name in ("Red", "Green"):
    ma = D.materials.new(name)
    ma.diffuse_color = (0.8, 0.1, 0.05) if old else (0.8, 0.1, 0.05, 1)
    me.materials.append(ma)
for kind in ("SUBSURF", "ARRAY", "BEVEL"):
    ob.modifiers.new(kind.title(), kind)
cu = D.curves.new("Path", "CURVE")
cu.bevel_depth = 0.05
s = cu.splines.new("BEZIER")
s.bezier_points.add(2)
for i, p in enumerate(s.bezier_points):
    p.co, p.tilt = (i, i * i, 0), 0.1 * i
link(D.objects.new("Path", cu))
la = D.lattices.new("Cage")
la.points_u = 3
link(D.objects.new("Cage", la)).parent = ob
ca = D.cameras.new("Cam")
ca.lens, ca.clip_end = 85, 500
link(D.objects.new("Cam", ca)).constraints.new("TRACK_TO").target = ob
for frame, x in ((1, 0.0), (12, 3.0), (30, -1.5)):
    ob.location.x = x
    ob.keyframe_insert("location", index=0, frame=frame)
im = D.images.new("Checker", 8, 4)
if old:
    im.pack(as_png=True)
else:
    im.pack()
im.use_fake_user = True
sc.frame_end = 77
sc.render.resolution_x = 640
sc.timeline_markers.new("Here").frame = 9
(bpy.context.user_preferences if old else bpy.context.preferences).filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1], compress=True)
