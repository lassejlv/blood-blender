# SPDX-License-Identifier: GPL-3.0-or-later
"""Dynamic paint slots, layer types and corner bytes in Blender 5.3.1."""
import bpy
from pathlib import Path
import subprocess
import sys
import tempfile
import time
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "parity" / "oracle"))
import drivers
import items


def brush(case, w):
    props = case["props"]
    bpy.context.scene.frame_set(0)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8)
    ob = bpy.context.object
    bpy.ops.object.modifier_add(type="DYNAMIC_PAINT")
    bpy.ops.dpaint.type_toggle(type="CANVAS")
    bpy.ops.dpaint.output_toggle(output="A")
    bpy.ops.dpaint.output_toggle(output="B")
    bpy.ops.dpaint.surface_slot_add()
    ob.modifiers[0].canvas_settings.canvas_surfaces.active.surface_type = "WAVE"
    particles = props.get("paint_source") == "PARTICLE_SYSTEM"
    bpy.ops.mesh.primitive_cube_add(size=0.3 if particles else 0.9)
    source = bpy.context.object
    if particles:
        bpy.ops.object.particle_system_add()
        ps = source.particle_systems.active
        ps.settings.count, ps.settings.frame_end = 16, 1
    bpy.ops.object.modifier_add(type="DYNAMIC_PAINT")
    mod = source.modifiers[-1]
    mod.ui_type = "BRUSH"
    bpy.ops.dpaint.type_toggle(type="BRUSH")
    items.set_props(mod.brush_settings, props)
    if particles:
        mod.brush_settings.particle_system = ps
    source.update_tag()
    bpy.context.scene.frame_set(1)
    evaluated = drivers.evaluated(source).modifiers[-1].brush_settings
    assert all(getattr(evaluated, key) == value for key, value in props.items())
    mesh = drivers.evaluated(ob).data
    out = {"wave": items.values([v.co[:] for v in mesh.vertices], w, 3)}
    changed = False
    for layer in mesh.color_attributes:
        data = [[round(x * 255) for x in pixel.color_srgb] for pixel in layer.data]
        out[layer.name] = items.values(data, w, 4)
        changed |= any(pixel[0] for pixel in data)
    return {"changed": changed, "out": out}


def paint(case, w):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8)
    ob = bpy.context.object
    bpy.ops.object.modifier_add(type="DYNAMIC_PAINT")
    mod = ob.modifiers[0]
    op = case["feature"].split(".")[-1]
    props = case.get("props", {})
    if op != "type_toggle" or case.get("remove"):
        bpy.ops.dpaint.type_toggle(type=props.get("type", "CANVAS"))
    if op == "surface_slot_remove" and case.get("two"):
        bpy.ops.dpaint.surface_slot_add()

    def state():
        surfaces = mod.canvas_settings.canvas_surfaces if mod.canvas_settings else None
        return [mod.canvas_settings is not None, mod.brush_settings is not None,
                surfaces.active_index if surfaces is not None else -1,
                len(surfaces) if surfaces is not None else 0, len(ob.data.color_attributes)]

    before = state()
    assert "FINISHED" in getattr(bpy.ops.dpaint, op)(**props)
    changed = state() != before
    values = state()[:-1]
    labels = [mod.name]
    if mod.canvas_settings:
        for surface in mod.canvas_settings.canvas_surfaces:
            labels.extend((surface.name, surface.output_name_a, surface.output_name_b))
            values.extend((surface.frame_start, surface.frame_end))
    if op == "output_toggle":
        bpy.ops.mesh.primitive_cube_add(size=0.9)
        bpy.ops.object.modifier_add(type="DYNAMIC_PAINT")
        if case.get("brush"):
            bpy.context.object.modifiers[0].ui_type = "BRUSH"
        bpy.ops.dpaint.type_toggle(type="BRUSH")
        bpy.context.scene.frame_set(1)
        for layer in drivers.evaluated(ob).data.color_attributes:
            assert (layer.domain, layer.data_type) == ("CORNER", "BYTE_COLOR")
            labels.append(layer.name)
            for pixel in layer.data:
                values.extend(round(x * 255) for x in pixel.color_srgb)
    return {"changed": changed, "out": {"names": items.text(labels), "surface": items.values(values, w)}}


def sequence(case, w):
    """A background Blender has no window timer to finish the previous WM_JOB_TYPE_DPAINT_BAKE."""
    out = {}
    with tempfile.TemporaryDirectory() as folder:
        fmt = "PNG" if case.get("png") else "OPENEXR"
        subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python-exit-code", "1",
                        "--python", __file__, "--", folder, fmt], check=True)
        for path in sorted(Path(folder).iterdir()):
            image = bpy.data.images.load(str(path))
            image.colorspace_settings.name = "Non-Color"
            out[path.name] = items.image(image.pixels[:], *image.size, 4, w)
            bpy.data.images.remove(image)
    assert len(out) == 6, sorted(out)
    return {"changed": bool(out), "out": out}


def bake_scene(folder, fmt):
    drivers.start()
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8)
    canvas = bpy.context.object
    bpy.ops.object.modifier_add(type="DYNAMIC_PAINT")
    bpy.ops.dpaint.type_toggle(type="CANVAS")
    s = canvas.modifiers[0].canvas_settings.canvas_surfaces.active
    s.surface_format = "IMAGE"
    s.image_fileformat = fmt
    s.image_resolution = 16
    s.frame_end = 3
    s.use_output_b = True
    bpy.ops.mesh.primitive_cube_add(size=0.9)
    bpy.ops.object.modifier_add(type="DYNAMIC_PAINT")
    bpy.context.object.modifiers[0].ui_type = "BRUSH"
    bpy.ops.dpaint.type_toggle(type="BRUSH")
    bpy.context.view_layer.objects.active = canvas
    s.image_output_path = folder + "/"
    canvas.update_tag()
    bpy.context.view_layer.update()
    assert "FINISHED" in bpy.ops.dpaint.bake()
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and len(list(Path(folder).iterdir())) < 6:
        time.sleep(0.02)
    time.sleep(0.05)


if __name__ == "__main__":
    bake_scene(*sys.argv[-2:])
