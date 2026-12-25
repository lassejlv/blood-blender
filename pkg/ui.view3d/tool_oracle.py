# SPDX-License-Identifier: GPL-3.0-or-later
"""Which tool Blender has after the operators that set it."""
import bpy
import items
from bl_ui.space_toolsystem_common import ToolSelectPanelHelper as Helper


def tools(case, w):
    c = bpy.context
    props = case["props"]
    space = props["space_type"]
    area = next(a for a in c.screen.areas if a.type == "VIEW_3D")
    has_tools = Helper._tool_class_from_space_type(space) is not None
    try:
        if has_tools:
            area.type = space
        region = next(r for r in area.regions if r.type == "WINDOW")
        with c.temp_override(area=area, region=region):
            if space == "VIEW_3D" and case.get("mode"):
                if c.view_layer.objects.active is None:
                    mesh = bpy.data.meshes.new("Tools")
                    c.collection.objects.link(bpy.data.objects.new("Tools", mesh))
                    c.view_layer.objects.active = bpy.data.objects["Tools"]
                bpy.ops.object.mode_set(mode=case["mode"])

            def active():
                if not has_tools:
                    return "-"
                tool = Helper._tool_active_from_context(c, space, create=True)
                return tool.idname if tool else "-"

            def shown():
                # Drawing the toolbar makes the button of a group show its active tool.
                if not has_tools:
                    return
                cls = Helper._tool_class_from_space_type(space)
                now = active()
                for group in cls.tools_from_context(c):
                    if type(group) is tuple and now in [t.idname for t in group]:
                        cls._tool_group_active[group[0].idname] = [t.idname for t in group].index(now)

            if has_tools:
                # A window also gives a name to each keymap that a tool describes with a function.
                for tool in Helper._tools_flatten(Helper._tool_class_from_space_type(space).tools_from_context(c)):
                    if tool and tool.keymap and callable(tool.keymap[0]):
                        tool.keymap[0] = tool.label
                # A window sets the tool of an editor when it opens. In the background that has not happened yet.
                start = {"IMAGE_EDITOR": "builtin.sample"}.get(space, "builtin.brush" if case.get("mode") == "SCULPT" else "builtin.select_box")
                bpy.ops.wm.tool_set_by_id(name=active() or start, space_type=space)
            shown()
            before = active()
            said = []
            for step in [*case.get("first", ()), props]:
                op = bpy.ops.wm.tool_set_by_index if "index" in step else bpy.ops.wm.tool_set_by_id
                said.append(sorted(op(**{"space_type": space, **step}))[0])
                shown()
                said.append(active())
    finally:
        area.type = "VIEW_3D"
        if case.get("mode"):
            bpy.ops.object.mode_set(mode="OBJECT")
    return {"out": {"tools": items.text(said)}, "changed": said[-1] != before}
