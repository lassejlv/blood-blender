# SPDX-License-Identifier: GPL-3.0-or-later
"""Constraints and parents that follow every kind of curve, and the other types of Make Parent."""
import bpy
import drivers
import items


def curve(case):
    spec = case["curve"]
    data = bpy.data.curves.new("Path", "CURVE")
    data.dimensions = "3D"
    spline = data.splines.new(spec["type"])
    rows = spec["points"]
    points = spline.bezier_points if spec["type"] == "BEZIER" else spline.points
    points.add(len(rows) - 1)
    for p, row in zip(points, rows):
        if spec["type"] == "BEZIER":
            p.handle_left_type = p.handle_right_type = "FREE"
            p.handle_left, p.co, p.handle_right = row[0:3], row[3:6], row[6:9]
        else:
            p.co = row[0:4]
        p.tilt, p.radius = row[-2:]
    for key, value in spec.get("spline", {}).items():
        setattr(spline, key, value)
    # Last, since this is what flattens the points of a 2D curve.
    data.dimensions = spec.get("dimensions", "3D")
    for key, value in spec.get("props", {}).items():
        setattr(data, key, value)
    ob = drivers.add_object("Path", data)
    ob.location, ob.rotation_euler, ob.scale = (.3, -.2, .5), (.1, .2, .3), (1.1, .9, 1.3)
    return ob


def rig():
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.armature_add(enter_editmode=True)
    ob = bpy.context.object
    bpy.context.scene.cursor.location = (.35, .1, 2)
    bpy.ops.armature.click_extrude()
    bpy.ops.object.mode_set(mode="POSE")
    ob.pose.bones[1].rotation_quaternion = (.8, .6, 0, 0)
    return ob


def flat(m):
    return [x for row in m for x in row]


def constraint(case, w):
    kind = case["feature"].split(".")[1]
    path = curve(case)
    scene = bpy.context.scene
    if kind == "SPLINE_IK":
        ob = rig()
        owner = ob.pose.bones[1]
        read = lambda: [x for b in ob.pose.bones for x in flat(b.matrix)]
    else:
        ob = owner = drivers.add_object("Owner", None)
        owner.location, owner.rotation_euler, owner.scale = (.15, -.25, .3), (.3, .1, .2), (1.2, .8, 1.1)
        read = lambda: flat(ob.matrix_world)
    scene.frame_set(3)
    before = read()
    c = owner.constraints.new(kind)
    c.target = path
    for key, value in case.get("props", {}).items():
        setattr(c, key, value)
    scene.frame_set(4)
    out = read()
    return {"out": {"matrix": items.values(out, w)}, "changed": out != before}


def parent(case, w):
    kind = case["props"]["type"]
    if "curve" in case:
        par = curve(case)
    elif kind == "LATTICE":
        par = drivers.add_object("Cage", bpy.data.lattices.new("Cage"))
        par.location = (.3, -.2, .5)
    else:
        par = rig()
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.mesh.primitive_cube_add(size=1, location=(.4, -.3, .6), rotation=(.3, .1, .2))
    child = bpy.context.object
    child.name = "Child"
    bpy.ops.object.select_all(action="DESELECT")
    child.select_set(True)
    par.select_set(True)
    bpy.context.view_layer.objects.active = par
    scene = bpy.context.scene
    scene.frame_set(20)
    assert bpy.ops.object.parent_set(**case["props"]) == {"FINISHED"}
    names, numbers = [child.parent.name if child.parent else "", child.parent_type, child.parent_bone], []
    numbers += flat(child.matrix_parent_inverse) + list(child.location)
    for frame in (20, 45):
        scene.frame_set(frame)
        numbers += flat(child.matrix_world)
    for m in child.modifiers:
        names += [m.type, m.name, m.object.name]
    for c in child.constraints:
        names += [c.type, c.name, c.target.name]
    mesh = child.data
    groups = {g.index: g.name for g in child.vertex_groups}
    names += list(groups.values())
    for v in mesh.vertices:
        weights = {groups[g.group]: g.weight for g in v.groups}
        numbers += [weights.get(name, 0) for name in groups.values()]
    if par.type == "ARMATURE":
        numbers += [int(b.use_relative_parent) for b in par.data.bones]
    if par.type == "CURVE":
        numbers += [int(par.data.use_path), int(par.data.use_path_follow), par.data.eval_time]
        if par.data.animation_data:
            names += [par.data.animation_data.action.name, par.data.animation_data.action_slot.identifier]
    return {"out": {"names": items.text(names), "state": items.values(numbers, w)}, "changed": True}
