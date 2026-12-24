# SPDX-License-Identifier: GPL-3.0-or-later
"""Records bone rolls, rest poses, armature transforms and names with a side."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from common import dump, flat
from mathutils import Matrix, Vector

random.seed(2)
from armature_rig import *

clear()
rolls = []
for n in range(60):
    v = Vector(vec())
    if n % 3 == 1:
        v = Vector((u(-1, 1) * 10 ** -(n % 6), -1, u(-1, 1) * 10 ** -(n % 6)))
    if n == 58:
        v = Vector((0, -1, 0))
    if n == 59:
        v = Vector((0, 2, 0))
    roll = u(-4, 4)
    m = bpy.types.Bone.MatrixFromAxisRoll(v, roll)
    axis, back = bpy.types.Bone.AxisRollFromMatrix(m)
    t = Matrix.Rotation(u(-3, 3), 3, Vector(vec()))
    a = Vector(vec()).normalized()
    rolls.append({"v": list(v), "roll": roll, "m": flat(m), "axis": list(axis), "back": back,
                  "t": flat(t), "a": list(a), "around": bpy.types.Bone.AxisRollFromMatrix(t, axis=a)[1]})

rigs = []
for n in range(6):
    ob = new_rig(14)
    eb = edit(ob)
    if n == 1:
        # Roots, because the place of a child goes through an inverse, whose rounding is as large as these bones.
        for name in ("b3", "b4"):
            eb[name].use_connect = False
            eb[name].parent = None
        eb["b3"].tail = eb["b3"].head
        eb["b4"].tail = eb["b4"].head + Vector((3e-7, 0, -2e-7))
        eb["b9"].parent = eb["b4"]
        eb["b9"].head = eb["b4"].tail
        eb["b9"].use_connect = True
    if n == 2:
        for i in range(6):
            eb["b%d" % i].tail = eb["b%d" % i].head + Vector((u(-1, 1) * 10 ** -i, -1, u(-1, 1) * 10 ** -i))
    moved = []
    if n == 3:
        for i in (0, 5, 8):
            m = matrix(2.0)
            b = eb["b%d" % i]
            b.use_connect = False
            for c in b.children:
                c.use_connect = False
            before = [*b.head, *b.tail, b.roll]
            b.matrix = m
            moved.append({"before": before, "m": flat(m), "after": [*b.head, *b.tail, b.roll], "matrix": flat(b.matrix)})
    drawn = {b.name: {"edit": [*b.head, *b.tail, b.roll, b.head_radius, b.bbone_x], "connected": b.use_connect, "edit_mat": flat(b.matrix)} for b in eb}
    shift = matrix(1.0, 0.7, 1.4) if n % 2 else Matrix.LocRotScale(Vector(vec()), Matrix.Rotation(u(-3, 3), 3, Vector(vec())), Vector((1.7,) * 3))
    if n == 4:
        ob.data.transform(shift)
        shifted = {b.name: [*b.head, *b.tail, b.roll, b.head_radius, b.bbone_x] for b in eb}
        ob.data.transform(shift.inverted())
        for b in eb:
            e = drawn[b.name]
            b.head, b.tail, b.roll = e["edit"][:3], e["edit"][3:6], e["edit"][6]
    done()
    arm = ob.data
    start = bones(arm)
    for s in start:
        s.update(drawn[s["name"]])
        s["edit_shift"] = shifted[s["name"]] if n == 4 else []
        del s["flags"], s["shape"]
    arm.transform(shift)
    after = bones(arm)
    rigs.append({"bones": start, "moved": moved, "shift": flat(shift),
                 "shifted": [b["rest"] + b["arm_mat"] + b["mat"] for b in after]})

words = ["hand.L", "hand.R", "hand_l", "hand r", "hand-R.001", "L.hand", "r_hand.012", "l", "RL", "R.", ".R", "LeftArm", "leftarm", "LEFTARM",
         "ArmRight", "armright.007", "ArmRIGHT", "bright", "brightleft", "upRightArm", "left", "right.x", "Left5", "rightleft", "leftright", "Bone",
         "Bone.001", "Bone.L.001", "Bone.L.x01", "a.1", "øre.L", "Left_" + "x" * 58, "x" * 60 + ".L", "x" * 62 + "ø.R", "abc.9z1", "aa.5.L", "x-", "L-", "Bone.l.1a2"]
names = [{"name": w, "keep": bpy.utils.flip_name(w), "strip": bpy.utils.flip_name(w, strip_digits=True)} for w in words]

sides = []
for axis, axis_name in enumerate(["XAXIS", "YAXIS", "ZAXIS"]):
    ob = new_object("names", bpy.data.armatures.new("names"))
    eb = edit(ob)
    cases = []
    for i, (word, h, t) in enumerate([("a", 1, 2), ("b.L", -1, 2), ("c.L.R", 0, 1), ("d.Fr", 0, -1), ("e.Top.Bk", 1e-8, -2), ("f", 0, 0), ("g.Bot", -0.5, 0),
                                      ("h.L.", 1, 1), ("i" * 62, 2, 1), ("j.Bk.Fr.L", -3, 1)]):
        b = eb.new(word)
        b.head, b.tail = (5, 5, 5), (6, 6, 6)
        b.head[axis], b.tail[axis] = h, t
        cases.append((b, word, h, t))
    bpy.ops.armature.select_all(action="SELECT")
    bpy.ops.armature.autoside_names(type=axis_name)
    sides += [{"axis": axis, "name": w, "head": float(h), "tail": float(t), "got": b.name} for b, w, h, t in cases]
    done()
dump("armature.json", {"rolls": rolls, "rigs": rigs, "names": names, "sides": sides})
