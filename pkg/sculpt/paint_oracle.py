# SPDX-License-Identifier: GPL-3.0-or-later
"""Palette, brush stencil and paint-curve RNA checks in Blender 5.3.1."""
from pathlib import Path
import sys
import tempfile

import bpy
import drivers
import items

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sculpt_oracle_support import blender_dna


def snapshot_palette(p):
    active = list(p.colors).index(p.colors.active) if p.colors.active else -1
    return [active] + [x for v in p.colors for x in (*v.color, v.weight)]


def run(case, writer):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _, group, name = case["feature"].split(".")
    with drivers.window_override():
        bpy.ops.mesh.primitive_cube_add()
        bpy.ops.ed.undo_push(message="Seed")
        bpy.ops.sculpt.sculptmode_toggle()
        paint = bpy.context.tool_settings.sculpt
        brush = paint.brush
        props = case.get("props", {})
        if group == "palette":
            for pal in list(bpy.data.palettes):
                bpy.data.palettes.remove(pal)
            active = bpy.data.palettes.new("Ink")
            paint.palette = active
            brush.use_unified_color = False
            brush.color = (0.5, 0.25, 0.125)
            for i, rgb in enumerate(case["colors"]):
                swatch = active.colors.new()
                swatch.color = rgb
                swatch.weight = i / 8
            active.colors.active = active.colors[1]
            other = bpy.data.palettes.new("More")
            other.colors.new().color = (0.75, 0.0, 0.25)

            def snapshot():
                return {"colors": snapshot_palette(paint.palette), "source": snapshot_palette(other)}
        elif group == "brush":
            brush = brush.copy()
            brush.asset_mark()
            bpy.ops.brush.asset_activate(asset_library_type="LOCAL", relative_asset_identifier="Brush/" + brush.name)
            assert paint.brush == brush
            for use_mask in [False, True]:
                tex = bpy.data.textures.new("Pattern", type="IMAGE")
                tex.image = bpy.data.images.new("Pattern", 64, 32)
                tex.extension = "REPEAT"
                tex.repeat_x, tex.repeat_y = 3, 2
                if use_mask:
                    brush.mask_texture = tex
                    slot = brush.mask_texture_slot
                    brush.mask_stencil_pos = (20, 60)
                    brush.mask_stencil_dimension = (30, 40)
                else:
                    brush.texture = tex
                    slot = brush.texture_slot
                    brush.stencil_pos = (20, 60)
                    brush.stencil_dimension = (30, 40)
                slot.map_mode = "STENCIL"
                slot.scale = (0.5, 0.25, 1)
                slot.angle = 0.5

            def snapshot():
                return {"stencil": [*brush.stencil_pos, *brush.stencil_dimension, brush.texture_slot.angle,
                                    *brush.mask_stencil_pos, *brush.mask_stencil_dimension, brush.mask_texture_slot.angle]}
        else:
            brush.stroke_method = "CURVE"
            for point in case.get("points", []):
                bpy.ops.paintcurve.add_point(location=point)

            def snapshot():
                if not brush.paint_curve:
                    return {"curve": [-1, 0]}
                return {"curve": curve_data(brush.paint_curve)}
        before = snapshot()
        status = getattr(getattr(bpy.ops, group), name)(**props)
        if status != {"FINISHED"}:
            raise RuntimeError(str(status))
        after = snapshot()
        return {"out": {k: items.values(v, writer) for k, v in after.items()}, "changed": before != after}


def curve_data(curve):
    blendfile = blender_dna()
    with tempfile.TemporaryDirectory() as tmp:
        local = curve.copy()
        local.use_fake_user = True
        path = str(Path(tmp, "curve.blend"))
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True, compress=False, check_existing=False)
        with blendfile.open_blend(path) as file:
            pc, = file.find_blocks_from_code(b"PC")
            count = pc.get(b"tot_points")
            out = [pc.get(b"add_index"), count]
            if count:
                points = pc.get_pointer(b"points")
                for i in range(count):
                    vector = points.get((b"bez", b"vec"), base_index=i)
                    out.extend(vector)
                    out.extend(points.get((b"bez", field), base_index=i) for field in (b"f1", b"f2", b"f3", b"h1", b"h2"))
                    out.append(points.get(b"pressure", base_index=i))
        bpy.data.batch_remove([local])
        return out


def image(case, writer):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with drivers.window_override("IMAGE_EDITOR"):
        image = bpy.data.images.new("Pigments", len(case["pixels"]), 1)
        image.pixels = [v for rgb in case["pixels"] for v in (*rgb, 1.0)]
        image.update()
        bpy.context.space_data.image = image
        status = bpy.ops.palette.extract_from_image(threshold=1)
        if status != {"FINISHED"}:
            raise RuntimeError(str(status))
        palette = bpy.data.palettes["Pigments"]
        return {"out": {"colors": items.values(snapshot_palette(palette), writer)}, "changed": True}
