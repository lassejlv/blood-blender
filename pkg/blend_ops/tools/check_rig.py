# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python-exit-code 1 -P pkg/blend_ops/tools/check_rig.py -- /tmp/anew"""
import subprocess
import sys
import tempfile
from pathlib import Path
import bpy


def build():
    child = bpy.context.object
    bpy.ops.object.armature_add(enter_editmode=True, location=(1, 2, 0))
    rig = bpy.context.object
    bones = rig.data.edit_bones
    thigh = bones[0]
    thigh.name = "Thigh"
    thigh.tail = (.2, 1, 0)
    shin = bones.new("Shin")
    shin.head = thigh.tail
    shin.tail = (0, 2, 0)
    shin.parent = thigh
    shin.use_connect = True
    shin.roll = .25
    shin.bbone_segments = 4
    goal = bones.new("Goal")
    goal.tail = (0, 1, 0)
    goal.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.data.bones.active = rig.data.bones["Shin"]
    col = rig.data.collections.new("Controls", parent=rig.data.collections[0])
    col.assign(rig.data.bones["Goal"])
    rig.data.collections.active = col
    rig.data.relation_line_position = 'HEAD'
    rig.data.bones["Shin"].inherit_scale = 'ALIGNED'
    leg = rig.pose.bones["Shin"]
    leg.select = True
    arm = rig.data
    arm.bones["Shin"].color.palette = "THEME05"
    leg.color.palette = 'CUSTOM'
    leg.color.custom.normal = (.1, .4, .7)
    leg.color.custom.select = (.35, .5, .8)
    leg.color.custom.active = (.4, .8, 1)
    leg.color.custom.show_colored_constraints = True
    leg.custom_shape = bpy.data.objects["Camera"]
    leg.custom_shape_transform = rig.pose.bones["Goal"]
    leg.custom_shape_scale_xyz = (.4, .6, .8)
    leg.custom_shape_translation = (1, .25, .5)
    leg.custom_shape_rotation_euler.z = .3
    leg.custom_shape_wire_width = 2.0
    leg.bbone_curveinx = .15
    leg.lock_rotation = True, False, True
    leg.ik_stiffness_z = .12
    ik = leg.constraints.new("IK")
    ik.target = rig
    ik.subtarget = "Goal"
    ik.chain_count = 2
    for frame, x in [(1, .25), (9, -.75)]:
        rig.pose.bones["Goal"].location = (x, 1.5, 0)
        rig.pose.bones["Goal"].keyframe_insert("location", frame=frame)
    child.parent = rig
    child.parent_type = "BONE"
    child.parent_bone = "Shin"
    child.parent_bone_head_tail_factor = .8
    bpy.ops.object.posemode_toggle()
    bpy.ops.poselib.create_pose_asset(pose_name="Stride")
    asset = bpy.data.actions["Stride"].asset_data
    asset.catalog_id = "a49bb86d-8fb2-4ae4-8756-123456789abc"
    asset.author = "Rig fixture"
    asset.description = "Step"
    bpy.ops.object.posemode_toggle()


def sample():
    rig = bpy.data.objects["Armature"]
    arm = rig.data
    leg = rig.pose.bones["Shin"]
    ik = leg.constraints[0]
    state = [arm.bones.active.name, arm.collections.active.name, arm.relation_line_position,
             [(c.name, c.parent and c.parent.name, sorted(b.name for b in c.bones)) for c in arm.collections_all],
             [(b.name, b.parent and b.parent.name, b.use_connect, b.use_deform, b.inherit_scale,
               b.bbone_segments) for b in arm.bones], leg.select, list(leg.lock_rotation), leg.ik_stiffness_z,
             leg.bbone_curveinx, ik.type, ik.target.name, ik.subtarget, ik.chain_count]
    action = bpy.data.actions["Stride"]
    asset = action.asset_data
    state.extend([asset.author, asset.description, asset.catalog_id, action.use_fake_user,
                  [(f.data_path, f.array_index, list(f.keyframe_points[0].co)) for f in
                   action.layers[0].strips[0].channelbags[0].fcurves],
                  arm.bones["Shin"].color.palette, leg.color.palette, list(leg.color.custom.normal),
                  list(leg.color.custom.select), list(leg.color.custom.active), leg.color.custom.show_colored_constraints,
                  leg.custom_shape.name, leg.custom_shape_transform.name, list(leg.custom_shape_scale_xyz),
                  list(leg.custom_shape_translation), list(leg.custom_shape_rotation_euler), leg.custom_shape_wire_width])
    values = []
    for frame in (1, 5, 9, 3):
        bpy.context.scene.frame_set(frame)
        for m in [b.matrix_local for b in arm.bones] + [b.matrix for b in rig.pose.bones] + [bpy.data.objects["Cube"].matrix_world]:
            values.extend(x for row in m for x in row)
    return state, values


with tempfile.TemporaryDirectory() as directory:
    src, dst = (str(Path(directory) / name) for name in ("rig.blend", "anew.blend"))
    build()
    bpy.ops.wm.save_as_mainfile(filepath=src)
    bpy.ops.wm.open_mainfile(filepath=src)
    expected, matrices = sample()
    subprocess.run([sys.argv[sys.argv.index("--") + 1], src, dst], check=True)
    bpy.ops.wm.open_mainfile(filepath=dst)
    actual, result = sample()
    assert expected == actual, (expected, actual)
    worst = max(abs(x - y) for x, y in zip(matrices, result, strict=True))
    print(f"{len(result)} matrix elements, maximum absolute error: {worst}")
    assert worst < 5e-6
