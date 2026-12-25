# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate shared animation inputs, not the evaluated answers, for check_cache.py."""
import json
from pathlib import Path
import struct

samples = [
    [[-1, -1, 0.1], [1, -1, 0.2], [-1, 1, 0.3], [1, 1, 0.4]],
    [[-1, -1, 0.4], [1, -1, 0.1], [-1, 1, 0.6], [1, 1, 0.9]],
    [[-1, -1, 0.7], [1, -1, 0.7], [-1, 1, 0.9], [1, 1, 1.0]],
]
values = [x for row in samples for co in row for x in co]
mdd = struct.pack(">2i3f36f", 3, 4, 0, 0.25, 0.5, *values)
pc2 = struct.pack("<12siiffi36f", b"POINTCACHE2", 1, 4, 0, 1, 3, *values)
axes = ["POS_X", "POS_Y", "POS_Z", "NEG_X", "NEG_Y", "NEG_Z"]
cases = []
for i, forward in enumerate(axes):
    cases.append({"props": {
        "forward_axis": forward, "up_axis": axes[(i + 1) % 6],
        "time_mode": ["FRAME", "TIME", "FACTOR"][i % 3],
        "eval_frame": 1.3, "eval_time": 0.4, "eval_factor": 0.45,
        "play_mode": "CUSTOM" if i < 3 else "SCENE",
        "deform_mode": "INTEGRATE" if i % 2 else "OVERWRITE",
        "factor": 0.8,
    }})
checks = [
    dict(feature="modifier.MESH_CACHE", name="mdd-pc2", driver="./check_cache.py:run",
         tolerance=dict(abs=2e-6, rel=1e-6), sweep=["cache_format", "interpolation"],
         case=dict(mesh="fixture:plane", MDD=list(mdd), PC2=list(pc2)), cases=cases),
    dict(feature="modifier.MESH_SEQUENCE_CACHE", name="sequence", driver="./check_cache.py:sequence",
         tolerance=dict(abs=2e-6, rel=1e-6), case=dict(mesh="fixture:plane", samples=samples),
         cases=[{"frame": 2}, {"frame": 1, "subframe": 0.25, "props": {"use_vertex_interpolation": True}}]),
]
path = Path(__file__).resolve().parents[1] / "parity.json"
text = path.read_text()
lines = [line for line in text.splitlines() if not any(check["feature"] in line for check in checks)]
lines[3:3] = ["    " + json.dumps(check, separators=(",", ":")) + "," for check in checks]
path.write_text("\n".join(lines) + "\n")
