# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise Blender's brush asset library in a fresh temporary directory per case."""
import base64
from pathlib import Path
import tempfile
import sys

import bpy
import drivers
import items

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sculpt_oracle_support import blender_dna


def stored_values(path):
    blendfile = blender_dna()
    with blendfile.open_blend(str(path)) as f:
        brush, = f.find_blocks_from_code(b"BR")
        return [brush.get(key) for key in (b"size", b"alpha", b"hardness", b"spacing")]


def run(case, writer):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with tempfile.TemporaryDirectory() as directory, drivers.window_override():
        root = Path(directory).resolve()
        bpy.ops.mesh.primitive_cube_add()
        bpy.ops.ed.undo_push(message="Seed")
        bpy.ops.sculpt.sculptmode_toggle()
        paint = bpy.context.tool_settings.sculpt
        brush = paint.brush
        brush.use_unified_size = brush.use_unified_strength = False
        brush.size, brush.strength = 45, 0.625
        name = case["feature"].split(".")[-1]
        props = dict(case.get("props", {}))
        libraries = bpy.context.preferences.filepaths.asset_libraries
        lib = libraries.new(name="SculptFixtures", directory=directory)
        target = root / "Saved/Brushes/Shell.asset.blend"
        try:
            if name not in ("asset_save_as", "asset_activate"):
                bpy.ops.brush.asset_save_as(name="Shell", asset_library_reference=lib.name, catalog_path="Sculpt/Test")
                bpy.ops.brush.asset_activate(asset_library_type="CUSTOM", asset_library_identifier=lib.name,
                                             relative_asset_identifier="Saved/Brushes/Shell.asset.blend/Brush/Shell")
                if not paint.brush.library or Path(paint.brush.library.filepath).resolve() != target:
                    raise RuntimeError("Refusing to modify a brush outside the case's temporary library")
            if name in ("asset_save", "asset_revert"):
                paint.brush.strength = 0.25
            if name == "asset_load_preview":
                preview = root / "test.png"
                preview.write_bytes(base64.b64decode(case["image"]))
                props["filepath"] = str(preview)

            def snapshot():
                current = paint.brush
                values = [current.size, current.strength, current.hardness, current.spacing, int(target.exists())]
                text = [current.name, current.sculpt_brush_type]
                if name in ("asset_save_as", "asset_save", "asset_edit_metadata") and target.exists():
                    values += stored_values(target)
                    meta = current.asset_data
                    text += [meta.author or "", meta.description or "", meta.catalog_simple_name or ""]
                return values, text

            before = snapshot()
            status = getattr(bpy.ops.brush, name)(**props)
            if status != {"FINISHED"}:
                raise RuntimeError(str(status))
            after = snapshot()
            output = {"values": items.values(after[0], writer), "text": items.text(after[1])}
            changed = before != after
            if name == "asset_load_preview":
                preview = paint.brush.preview
                pixels = [((x >> n) & 255) / 255 for x in preview.image_pixels for n in (0, 8, 16, 24)]
                output["preview"] = items.values(pixels, writer, 4)
                changed = bool(preview.is_image_custom and pixels)
            return {"out": output, "changed": changed}
        finally:
            libraries.remove(lib)
