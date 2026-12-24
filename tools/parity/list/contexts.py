# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs inside Blender: finds, for every operator, a mode and an editor in which it can run.

    blender --background --factory-startup --python contexts.py -- contexts.json polling [skip..]

It asks each operator's own poll function, in every mode and every editor. An operator that is
never allowed here needs data this scene does not have (a movie clip, a bake) or a real window.

Some polls crash Blender without a window. The file "polling" always names the operator being
asked, so build.py can start again without it.
"""
import json
import mmap
import sys

import bpy

OBJECTS = (
    ("MESH", lambda: mesh(), ("OBJECT", "EDIT", "SCULPT", "VERTEX_PAINT", "WEIGHT_PAINT", "TEXTURE_PAINT")),
    ("ARMATURE", lambda: armature(), ("OBJECT", "EDIT", "POSE")),
    ("CURVE", lambda: bpy.ops.curve.primitive_bezier_curve_add(), ("EDIT",)),
    ("SURFACE", lambda: bpy.ops.surface.primitive_nurbs_surface_surface_add(), ("EDIT",)),
    ("FONT", lambda: bpy.ops.object.text_add(), ("EDIT",)),
    ("META", lambda: bpy.ops.object.metaball_add(), ("EDIT",)),
    ("LATTICE", lambda: bpy.ops.object.add(type="LATTICE"), ("EDIT",)),
    ("CURVES", lambda: bpy.ops.object.curves_random_add(), ("EDIT", "SCULPT_CURVES")),
    ("POINTCLOUD", lambda: bpy.ops.object.pointcloud_random_add(), ("EDIT",)),
    ("GREASEPENCIL", lambda: bpy.ops.object.grease_pencil_add(type="MONKEY"),
     ("EDIT", "SCULPT_GREASE_PENCIL", "PAINT_GREASE_PENCIL", "WEIGHT_GREASE_PENCIL", "VERTEX_GREASE_PENCIL")),
    ("EMPTY", lambda: bpy.ops.object.empty_add(), ("OBJECT",)),
    ("LIGHT", lambda: bpy.ops.object.light_add(), ("OBJECT",)),
    ("CAMERA", lambda: bpy.ops.object.camera_add(), ("OBJECT",)),
)


def mesh():
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.object
    ob.vertex_groups.new(name="g").add(range(8), 1.0, "REPLACE")
    ob.shape_key_add(name="Basis")
    ob.shape_key_add(name="Key")
    ob.modifiers.new("Subdivision", "SUBSURF")
    ob.modifiers.new("Particles", "PARTICLE_SYSTEM")
    ob.modifiers.new("Cloth", "CLOTH")
    ob.constraints.new("COPY_LOCATION")
    ob.data.materials.append(bpy.data.materials.new("m"))
    ob.data.uv_layers.new(name="uv")
    ob.data.color_attributes.new("c", "BYTE_COLOR", "CORNER")
    ob.keyframe_insert("location")


def armature():
    bpy.ops.object.armature_add()
    bone = bpy.context.object.pose.bones[0]
    bone.constraints.new("COPY_LOCATION")
    bone.keyframe_insert("location")
    bpy.context.object.data.collections.new("bones")


def operators():
    for module in dir(bpy.ops):
        for name in dir(getattr(bpy.ops, module)):
            yield "%s.%s" % (module, name), getattr(getattr(bpy.ops, module), name)


def prepare_editors(scene):
    editor = scene.sequence_editor_create()
    strip = editor.strips.new_effect(name="c", type="COLOR", channel=1, frame_start=1, length=10)
    strip.select = True
    editor.active_strip = strip
    text = bpy.data.texts.new("t")
    image = bpy.data.images.new("i", 8, 8)
    mask = bpy.data.masks.new("k")
    mask.layers.new()
    tree = bpy.data.node_groups.new("g", "GeometryNodeTree")
    tree.nodes.active = tree.nodes.new("ShaderNodeMath")
    comp = bpy.data.node_groups.new("n", "CompositorNodeTree")
    return {"TEXT_EDITOR": ("text", text), "IMAGE_EDITOR": ("image", image), "UV": ("image", image),
            "GeometryNodeTree": ("node_tree", tree), "CompositorNodeTree": ("node_tree", comp)}


def main():
    target, polling, *skip = sys.argv[sys.argv.index("--") + 1:]
    with open(polling, "wb") as f:
        f.write(b" " * 128)
    with open(polling, "r+b") as f:
        note = mmap.mmap(f.fileno(), 128)
    window = bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    data = prepare_editors(window.scene)
    try:
        area.ui_type = "?"
    except TypeError as e:
        editors = str(e).split("(", 1)[1].rstrip(")\n ").replace("'", "").split(", ")
    ops = [(i, op, i.encode().ljust(128)) for i, op in operators() if i not in skip]
    found = {}
    for kind, make, modes in OBJECTS:
        area.ui_type = "VIEW_3D"
        region = next(r for r in area.regions if r.type == "WINDOW")
        with bpy.context.temp_override(window=window, area=area, region=region):
            if bpy.context.object and bpy.context.object.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            bpy.ops.object.select_all(action="DESELECT")
            make()
        for mode in modes:
            area.ui_type = "VIEW_3D"
            region = next(r for r in area.regions if r.type == "WINDOW")
            with bpy.context.temp_override(window=window, area=area, region=region):
                try:
                    bpy.ops.object.mode_set(mode=mode)
                except (RuntimeError, TypeError) as e:
                    print("mode", kind, mode, str(e).strip())
                    continue
                context_mode = bpy.context.mode
            for ui in editors:
                area.ui_type = ui
                if ui in data:
                    try:
                        setattr(area.spaces.active, *data[ui])
                    except (AttributeError, TypeError):
                        pass
                region = next((r for r in area.regions if r.type == "WINDOW"), None)
                if region is None:
                    continue
                with bpy.context.temp_override(window=window, area=area, region=region):
                    for idname, op, label in ops:
                        if idname in found:
                            continue
                        note[:] = label
                        try:
                            if op.poll():
                                found[idname] = [context_mode, ui]
                        except Exception:  # A poll written for a window that is not there.
                            pass
    note[:] = b" " * 128
    with open(target, "w", encoding="utf-8") as f:
        json.dump(found, f, sort_keys=True, indent=0)
    print("allowed somewhere: %d of %d" % (len(found), len(ops)))


try:
    main()
except BaseException:
    import traceback
    traceback.print_exc()
    sys.exit(1)
