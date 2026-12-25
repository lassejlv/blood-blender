# SPDX-License-Identifier: GPL-3.0-or-later
"""The tile that `uv.pack_islands` packs to: two squares at many places, with no image, a plain
image and a tiled image in the UV editor. A row of `cases` is image (0, 1, 2), target (1 closest,
2 active) and the active tile."""
import os
import random
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np

import fix

TILES = [1001, 1003, 1012, 1025]
rng = random.Random(8)
bpy.context.scene.tool_settings.use_uv_select_sync = False
plain = bpy.data.images.new("plain", 8, 8)
tiled = bpy.data.images.new("tiled", 8, 8, tiled=True)
for t in TILES[1:]:
    tiled.tiles.new(t)

bm = bmesh.new()
layer = bm.loops.layers.uv.new("UVMap")
for i in range(2):
    bm.faces.new([bm.verts.new((x + 2 * i, y, 0)) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))])
ob = fix.add("two", bm)
out = fix.mesh("two", ob.data)
middles = [(0.5, 0.5), (1.4, 1.6), (2.5, 1.5), (3.0, 1.0), (0.0, 0.0), (-2, 0.5), (4.6, 1.7), (1.5, 1.5), (4.5, 2.5), (7, 9), (3.5, 1.0), (1.0, 2.0)]
rows, befores, afters, cursors = [], [], [], []
for image in range(3):
    for target in (1, 2):
        for k, (mx, my) in enumerate(middles):
            active = rng.randrange(len(TILES))
            before = [(x * 0.25 + (0.5 * f - 0.375) + mx, y * 0.25 - 0.125 + my) for f in range(2) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
            fix.edit(ob)
            with fix.uv_editor():
                space = bpy.context.space_data
                space.image = [None, plain, tiled][image]
                space.uv_editor.tile_grid_shape = (3, 2)
                space.cursor_location = (mx, my)
                cursors += list(space.cursor_location)
                tiled.tiles.active_index = active
                bm = bmesh.from_edit_mesh(ob.data)
                layer = bm.loops.layers.uv.active
                for l, p in zip((l for f in bm.faces for l in f.loops), before):
                    l[layer].uv = p
                befores.append([c for f in bm.faces for l in f.loops for c in l[layer].uv])
                bmesh.update_edit_mesh(ob.data)
                bpy.ops.uv.pack_islands(udim_source=["CLOSEST_UDIM", "ACTIVE_UDIM"][target - 1], rotate=False, shape_method="AABB")
            afters.append(fix.uvs(fix.done(ob)))
            rows += [image, target, active]
out["cases"] = np.array(rows, np.int32)
out["cursors"] = np.array(cursors, np.float32)
out["before"] = np.array(befores, np.float32)
out["after"] = np.array(afters, np.float32)
out["tiles"] = np.array(TILES, np.int32)
fix.write("pack_tiles", out)
print(np.floor(np.array(afters)[:, :2]).reshape(3, 2, -1, 2).tolist())
