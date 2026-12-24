# SPDX-License-Identifier: GPL-3.0-or-later
"""Edit mesh cases with initial attribute values and a real skin layer."""
import bpy
import drivers
import items
from mathutils import Matrix


def edit(case, w):
    me = items.make_mesh(case["mesh"])
    ob = drivers.add_object("subject", me)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    sel = case["select"]
    with drivers.window_override():
        bpy.context.scene.transform_orientation_slots[0].type = "GLOBAL"
        bpy.context.tool_settings.transform_pivot_point = "MEDIAN_POINT"
        bpy.context.tool_settings.mesh_select_mode = [k in sel for k, _ in drivers.SELECT]
        for key, attr in drivers.SELECT:
            for item in getattr(me, attr):
                item.select = item.index in sel.get(key, ())
        if "radii" in case:
            bpy.ops.mesh.customdata_skin_add()
            for v, radius in zip(me.skin_vertices[0].data, case["radii"]):
                v.radius = radius
        for name, values in case.get("initial", {}).items():
            attr = me.attributes.new(name, "FLOAT", "POINT" if name == "crease_vert" else "EDGE")
            attr.data.foreach_set("value", values)
        before = items.mesh(me, w)
        bpy.ops.object.mode_set(mode="EDIT")
        op = getattr(bpy.ops.transform, case["feature"].split(".")[-1])
        props = case["props"].copy()
        if "viewmat" in props:
            props["viewmat"] = Matrix(props["viewmat"])
        status = op("EXEC_DEFAULT", **props)
        bpy.ops.object.mode_set(mode="OBJECT")
        if "FINISHED" not in status:
            raise RuntimeError(str(status))
        after = items.mesh(me, w)
        return {"out": {"mesh": after}, "changed": after != before}
