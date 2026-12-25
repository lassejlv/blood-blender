# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes eevee.json: the settings of EEVEE in Blender's startup scene and in a scene that is added.

    ~/blender/blender -b --factory-startup -P pkg/ops/fixtures/eevee.py
"""
import json
from pathlib import Path

import bpy


def settings(x):
    return {p.identifier: settings(getattr(x, p.identifier)) if p.type == "POINTER" else getattr(x, p.identifier) for p in x.bl_rna.properties if p.identifier not in ("rna_type", "name")}


out = {"startup": settings(bpy.context.scene.eevee), "added": settings(bpy.data.scenes.new("Added").eevee)}
Path(__file__).with_suffix(".json").write_text(json.dumps(out, indent=1) + "\n")
