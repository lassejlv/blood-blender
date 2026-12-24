# SPDX-License-Identifier: GPL-3.0-or-later
"""Sculpt mesh attributes in Blender 5.3.1, including creation and removal."""
import bpy
import drivers
import items
from pathlib import Path
import sys
import tempfile
import struct

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sculpt_oracle_support import blender_dna


def set_colors():
    blendfile = blender_dna()
    with tempfile.TemporaryDirectory() as tmp:
        name = str(Path(tmp, "colors.blend"))
        bpy.ops.wm.save_as_mainfile(filepath=name, copy=True, compress=False, check_existing=False)
        with blendfile.open_blend(name) as f:
            entry, = f.find_blocks_from_code(b"ME")
            return [entry.get(b"face_sets_color_seed"), entry.get(b"face_sets_color_default")]


def seeded_mesh():
    """Set the clock-dependent initial seed only, in an uncompressed input copy."""
    blendfile = blender_dna()
    with tempfile.TemporaryDirectory() as tmp:
        name = str(Path(tmp, "seed.blend"))
        bpy.ops.wm.save_as_mainfile(filepath=name, copy=True, compress=False, check_existing=False)
        with blendfile.open_blend(name) as f:
            entry, = f.find_blocks_from_code(b"ME")
            offset, _ = entry.get_file_offset(b"face_sets_color_seed")
            seed = entry.get(b"face_sets_color_seed")
        with open(name, "r+b") as raw:
            raw.seek(offset)
            if struct.unpack("<i", raw.read(4))[0] != seed:
                raise ValueError("Unexpected Mesh DNA layout")
            raw.seek(offset)
            raw.write(struct.pack("<i", 0))
        with bpy.data.libraries.load(name) as (src, dst):
            dst.meshes = src.meshes
        return dst.meshes[0]


def snapshot(mesh):
    result = {}
    for attr in mesh.attributes:
        if not attr.name.startswith((".sculpt_", ".hide_")):
            continue
        if attr.data_type == "FLOAT_VECTOR":
            result[attr.name] = [x for v in attr.data for x in v.vector]
        else:
            result[attr.name] = [float(v.value) for v in attr.data]
    return result


def run(case, writer):
    with drivers.window_override():
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4)
        m = bpy.context.object.data
        m.vertices[12].co.z = 0.375
        for i, v in enumerate(m.attributes.new(".sculpt_mask", "FLOAT", "POINT").data):
            v.value = (i % 5) / 4
        for i, v in enumerate(m.attributes.new(".sculpt_face_set", "INT", "FACE").data):
            v.value = 3 + i % 4
        for i, v in enumerate(m.polygons):
            v.select = i % 3 == 0
            v.material_index = i % 2
        for name, kind in (("sharp_edge", "BOOLEAN"), ("uv_seam", "BOOLEAN"),
                           ("crease_edge", "FLOAT"), ("bevel_weight_edge", "FLOAT")):
            attr = m.attributes.get(name) or m.attributes.new(name, kind, "EDGE")
            for e, v in zip(m.edges, attr.data):
                v.value = all(i % 5 == 2 for i in e.vertices)
        m.update()
        is_colors = case["feature"] == "op.sculpt.face_sets_randomize_colors"
        if is_colors:
            old = m
            m = seeded_mesh()
            bpy.context.object.data = m
            bpy.data.meshes.remove(old)
        bpy.ops.ed.undo_push(message="Initialize sculpt undo")
        bpy.ops.sculpt.sculptmode_toggle()
        if case.get("hidden"):
            bpy.ops.paint.hide_show_masked(action="HIDE")
        src = case.get("props", {}).get("settings_source", "OPERATOR")
        settings, kept = None, {}
        if src != "OPERATOR":
            paint = bpy.context.tool_settings.sculpt
            settings = (paint if src == "SCENE" else paint.brush).mesh_automasking_settings
            kept = {name: getattr(settings, name) for name in (
                "use_automasking_boundary_edges", "use_automasking_boundary_face_sets",
                "boundary_edges_propagation_steps", "cavity_factor", "cavity_blur_steps", "use_automasking_cavity")}
            settings.use_automasking_boundary_edges = src == "SCENE"
            settings.use_automasking_boundary_face_sets = src == "BRUSH"
            settings.boundary_edges_propagation_steps = 2
            settings.cavity_factor = 0.25
            settings.cavity_blur_steps = 1
            settings.use_automasking_cavity = True
        before = snapshot(m)
        if is_colors:
            before["colors"] = set_colors()
        _, group, name = case["feature"].split(".")
        status = getattr(getattr(bpy.ops, group), name)(**case.get("props", {}))
        # Tool settings outlive a case, and the next one runs in the same Blender.
        for field, value in kept.items():
            setattr(settings, field, value)
        if status != {"FINISHED"}:
            raise RuntimeError(str(status))
        after = snapshot(m)
        if is_colors:
            after["colors"] = set_colors()
        return {"out": {k: items.values(v, writer, 3 if k.endswith(("_co", "_no")) else 1)
                        for k, v in after.items()}, "changed": before != after}
