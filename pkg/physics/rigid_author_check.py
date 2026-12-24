# SPDX-License-Identifier: GPL-3.0-or-later
"""Rigid authoring ops, including channel coordinates and interpolation after baking."""
import bpy
from bpy_extras import anim_utils
import drivers
import items


def author(case, w):
    objects = []
    for x in (0, 8, 3):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 3))
        objects.append(bpy.context.object)
    for ob in objects:
        ob.select_set(True)
    bpy.ops.rigidbody.objects_add()
    objects[1].scale = (0.5, 1.5, 2)
    op = case["feature"].split(".")[-1]
    with drivers.window_override():
        assert "FINISHED" in getattr(bpy.ops.rigidbody, op)(**case.get("props", {}))
    scene = bpy.context.scene
    values = [scene.frame_current, bpy.context.object == objects[2], len(bpy.context.selected_objects)]
    names = []
    if op == "mass_calculate":
        masses = [ob.rigid_body.mass for ob in objects]
        values.extend(masses)
        changed = any(mass != 1 for mass in masses)
    elif op == "connect":
        for ob in scene.objects:
            con = ob.rigid_body_constraint
            if con:
                names.extend((ob.name, con.object1.name, con.object2.name, con.type))
                values.extend(ob.location)
        changed = bool(names)
    else:
        for ob in objects:
            ad = ob.animation_data
            bag = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
            values.append(ob.rigid_body is not None)
            for curve in bag.fcurves:
                names.append(f"{curve.data_path}[{curve.array_index}]")
                values.append(len(curve.keyframe_points))
                for key in curve.keyframe_points:
                    values.extend([*key.co, key.interpolation == "LINEAR"])
        changed = bool(names)
    out = {"values": items.values(values, w)}
    if names:
        out["names"] = items.text(names)
    bpy.ops.rigidbody.world_remove()
    return {"changed": changed, "out": out}
