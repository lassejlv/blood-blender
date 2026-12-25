# SPDX-License-Identifier: GPL-3.0-or-later
"""Run with Blender 5.3.1 in background mode. Optionally pass -- DIRECTORY for Blood exports."""
import os
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import dump
import scenes


def still():
    box, ball, plate, bent = scenes.static()
    box["rating"] = 4
    box["message"] = "brass"
    box["hot"] = True
    box["mass"] = 2.4
    scenes.uvs(box.data, "Second", 0.8)
    root = scenes.link("Pivot", None)
    root.location = (1.2, 4, -4)
    root.rotation_euler = (1, 0.25, -0.3)
    ball.parent = root
    scenes.link("Copy", box.data).location = (-6, 2, 3)
    for i, kind in enumerate(("POINT", "SUN", "SPOT")):
        l = bpy.data.lights.new("Lamp" + str(i), kind)
        l.color = (0.4, 0.2, 0.6)
        l.energy = 120 + i
        l.use_shadow = i != 1
        o = scenes.link(kind, l)
        o.location = (3, 2, 1)
        o.rotation_euler = (0.6, 0.3, -1.5)
    for i, kind in enumerate(("PERSP", "ORTHO")):
        c = bpy.data.cameras.new("Lens" + str(i))
        c.type = kind
        c.lens = 42
        c.shift_x = 0.125
        c.shift_y = -0.25
        c.ortho_scale = 3.5
        c.dof.use_dof = True
        c.dof.focus_distance = 12.5
        o = scenes.link(kind, c)
        o.rotation_euler = (0.95, -0.5, 0.1)
        o.location = (-3, 2, 4)
    for o in bpy.context.scene.objects:
        o.select_set(o in (plate, ball, root))


def rig():
    bpy.context.scene.frame_end = 6
    bpy.context.scene.render.fps = 30
    arm = scenes.link("Rig", bpy.data.armatures.new("Rig"))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    root = arm.data.edit_bones.new("Hip")
    root.head, root.tail = (0, 0, -1), (0, 0, 0)
    child = arm.data.edit_bones.new("Arm")
    child.head, child.tail = root.tail, (1, 0.5, 1)
    child.parent, child.use_connect = root, True
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.location = (2, 0, 0)
    box = scenes.link("Skin", scenes.cube("Body"))
    box.parent = arm
    box.modifiers.new("Rig", "ARMATURE").object = arm
    for i, name in enumerate(("Hip", "Arm")):
        group = box.vertex_groups.new(name=name)
        group.add(list(range(4 * i, 4 * i + 4)), 1, "REPLACE")
    box.shape_key_add(name="Basis")
    key = box.shape_key_add(name="Smile")
    key.data[4].co.z += 0.4
    key.data[6].co.y += 0.2
    driver = scenes.link("Animated", None)
    bone = arm.pose.bones["Arm"]
    for frame, v in [(1, 0), (3, 0.6), (6, 1)]:
        driver.location = (v * 2, 1 - v, v)
        driver.keyframe_insert("location", frame=frame)
        bone.rotation_quaternion = (1, 0, v * 0.25, 0)
        bone.keyframe_insert("rotation_quaternion", frame=frame)
        key.value = v
        key.keyframe_insert("value", frame=frame)
    bpy.context.scene.frame_set(1)


def imported(source, name, **options):
    dump.clear()
    bpy.ops.wm.fbx_import(filepath=str(source), **options)
    bpy.context.scene.frame_set(1)
    dump.save(str(HERE / "want" / (name + ".json")))


def rounded():
    """Surfaces with subdivision data, which the exporter writes from the last modifier."""
    for i, (levels, render, boundary) in enumerate(((1, 3, "ALL"), (0, 2, "PRESERVE_CORNERS"), (2, 2, "ALL"))):
        o = scenes.link("Round" + str(i), scenes.cube("Round" + str(i)))
        o.location.x = 3 * i
        m = o.modifiers.new("Subdivision", "SUBSURF")
        m.levels, m.render_levels, m.boundary_smooth = levels, render, boundary


if "--" in sys.argv:
    for path in sorted(Path(sys.argv[-1]).glob("*.fbx")):
        imported(path, "out-" + path.stem)
else:
    for name, options in [
        ("still", dict(bake_anim=False, use_mesh_edges=True, mesh_smooth_type="EDGE", use_custom_props=True)),
        ("some", dict(bake_anim=False, use_selection=True, mesh_smooth_type="FACE", use_triangles=True,
                      axis_forward="X", axis_up="Z", global_scale=0.4, colors_type="LINEAR")),
        ("round", dict(bake_anim=False, use_subsurf=True)),
        ("rig", dict(bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0)),
    ]:
        dump.clear()
        {"rig": rig, "round": rounded}.get(name, still)()
        dump.save(str(HERE / (name + ".json")))
        file = HERE / (name + ".fbx")
        bpy.ops.export_scene.fbx(filepath=str(file), check_existing=False, path_mode="RELATIVE", **options)
        imported(file, name, **({"import_colors": "LINEAR"} if name == "some" else {}))
    imported(HERE / "still.fbx", "plain", global_scale=0.125, use_custom_normals=False, import_colors="NONE")
    imported(HERE / "rig.fbx", "rest", use_anim=False, ignore_leaf_bones=True)
    imported(HERE / "text.fbx", "text")
