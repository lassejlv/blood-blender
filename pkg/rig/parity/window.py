# SPDX-License-Identifier: GPL-3.0-or-later
"""Answers that tools/window_ops.py recorded from a Blender with a window."""
import json
from pathlib import Path

import items


def run(case, w):
    found = json.loads(Path(__file__).with_name("window.json").read_text())[case["record"]]
    return {"out": {"names": items.text(found["names"]), "state": items.values(found["state"], w)}, "changed": found["changed"]}
