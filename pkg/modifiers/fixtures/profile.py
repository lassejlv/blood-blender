# SPDX-License-Identifier: GPL-3.0-or-later
"""~/blender/blender -b -P pkg/modifiers/fixtures/profile.py"""
import json
from pathlib import Path

import bpy

mesh = bpy.data.meshes.new("turned profile")
points = [(0, 0, 0), (1, 0, 0), (1, 0, 0.15), (0.4, 0, 0.3), (0.22, 0, 1.1),
          (0.35, 0, 1.5), (0.8, 0, 1.7), (0.9, 0, 2), (0.8, 0, 2.1)]
mesh.from_pydata(points, [(i, i + 1) for i in range(len(points) - 1)], [])
data = dict(positions=[x for v in mesh.vertices for x in v.co],
            edges=[i for edge in mesh.edges for i in edge.vertices],
            face_offsets=[0], corner_verts=[], corner_edges=[])
Path(__file__).with_name("profile.json").write_text(json.dumps(data) + "\n")
