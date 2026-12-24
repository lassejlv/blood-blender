# SPDX-License-Identifier: GPL-3.0-or-later
"""Write input meshes for the parity driver. No operator results are stored here."""
import json
import os
import sys
from pathlib import Path

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import fix

for name, split in [("sheet", False), ("split", True)]:
    ob = fix.add(name, fix.hills(4, seed=12))
    arrays = fix.mesh(name, ob.data)
    mesh = {k.split(".")[1]: a.tolist() for k, a in arrays.items() if not k.endswith((".uvs", ".seams"))}
    points = np.array(mesh["positions"]).reshape(-1, 3)
    points[:, :2] += 0.035 * np.sin(points[:, 2:3] * np.array([[2, 3]]))
    mesh["positions"] = points.ravel().tolist()
    uv = points[mesh["corner_verts"], :2] * 0.24 + 0.29
    if split:
        for face in range(len(mesh["face_offsets"]) - 1):
            a, b = mesh["face_offsets"][face:face + 2]
            if face % 4 >= 2:
                uv[a:b] = uv[a:b] * (1.2, 0.8) + (0.18, 0.38)
    else:
        uv[:, 1] += 0.04 * np.sin(uv[:, 0] * 9)
    mesh["attributes"] = {"UVMap": {"domain": "corner", "size": 2, "type": "FLOAT2", "data": uv.ravel().tolist()}}
    path = Path(fix.DATA) / (name + ".json")
    path.write_text(json.dumps(mesh, separators=(",", ":")) + "\n")
