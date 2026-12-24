# SPDX-License-Identifier: GPL-3.0-or-later
"""Run View3D display commands using Blender's actual space settings."""
import ctypes

import bpy
import drivers
import items


def display(case, writer):
    with drivers.window_override():
        sp = bpy.context.space_data
        s = sp.shading
        s.type = case.get("initial", "SOLID")
        s.light = "MATCAP"
        s.show_xray = case.get("xray", False)
        s.show_xray_wireframe = case.get("wire_xray", True)
        sp.show_gizmo = False
        sp.show_gizmo_object_translate = True
        sp.show_gizmo_object_rotate = False
        sp.show_gizmo_object_scale = False

        def state():
            # MATCAP_FLIP_X has no RNA accessor. In Blender 5.3.1 the flag is
            # a short after four chars, see DNA_view3d_types.h, View3DShading.
            assert bpy.app.version[:3] == (5, 3, 1)
            flag = ctypes.c_uint16.from_address(s.as_pointer() + 4).value
            return [
                ("WIREFRAME", "SOLID", "MATERIAL", "RENDERED").index(s.type),
                s.show_xray, s.show_xray_wireframe, bool(flag & 64),
                sp.show_gizmo, sp.show_gizmo_object_translate,
                sp.show_gizmo_object_rotate, sp.show_gizmo_object_scale,
            ]

        if state()[3]:
            bpy.ops.view3d.toggle_matcap_flip()
        before = state()
        op = getattr(bpy.ops.view3d, case["feature"].split(".")[-1])
        props = dict(case.get("props", {}))
        if "mask" in case:
            props["type"] = {name for i, name in enumerate(("TRANSLATE", "ROTATE", "SCALE"))
                             if case["mask"] & (1 << i)}
        history = []
        for _ in range(case.get("repeat", 1)):
            assert "FINISHED" in op(**props)
            history.extend(state())
        return {"out": {"display": items.values(history, writer, size=8)}, "changed": before != history[:8]}
