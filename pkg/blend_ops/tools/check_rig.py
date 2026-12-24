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
