# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the scene before and after the real screen and view3d operators."""
import bpy
import drivers
import items


def operate(case):
    _, module, name = case["feature"].split(".")
    if name == "camera_to_view_selected":
        result = getattr(getattr(bpy.ops, module), name)(**case.get("props", {}))
    else:
        with drivers.window_override():
            result = getattr(getattr(bpy.ops, module), name)(**case.get("props", {}))
    bpy.context.view_layer.update()
    return items.text(sorted(result))


def timeline(case, w):
    scene = bpy.context.scene
    scene.timeline_markers.clear()
    for i, frame in enumerate(case.get("markers", [])):
        scene.timeline_markers.new(str(i), frame=frame)
    scene.frame_start, scene.frame_end = case.get("range", [1, 250])
    scene.render.fps, scene.render.fps_base = case.get("rate", [24, 1])
    scene.frame_set(case["frame"], subframe=case.get("subframe", 0))
    before = scene.frame_current, scene.frame_subframe
    status = operate(case)
    after = scene.frame_current, scene.frame_subframe
    return {"out": {"time": items.values(after, w, 2), "status": status}, "changed": before != after}


def view(case, w):
    scene = bpy.context.scene
    scene.timeline_markers.clear()
    scene.render.resolution_x, scene.render.resolution_y = case.get("resolution", [1920, 1080])
    scene.render.pixel_aspect_x, scene.render.pixel_aspect_y = case.get("aspect", [1, 1])
    scene.unit_settings.system, scene.unit_settings.scale_length = case.get("units", ["METRIC", 1])
    scene.tool_settings.transform_pivot_point = case.get("pivot", "MEDIAN_POINT")
    scene.cursor.rotation_mode = "XYZ"
    scene.cursor.rotation_euler = (0, 0, 0)
    items.set_props(scene.cursor, case.get("cursor"))
    objects = []
    for i, props in enumerate(case.get("data", [])):
        data = None
        if i == case.get("camera_index"):
            data = bpy.data.cameras.new("camera")
            items.set_props(data, case.get("camera"))
        if i == case.get("mesh_index"):
            data = items.make_mesh(case["mesh"])
        obj = drivers.add_object(str(i), data)
        objects.append(obj)
        items.set_props(obj, props)
        obj.select_set(i in case.get("selected", []))
    for child, parent in case.get("parents", []):
        objects[child].parent = objects[parent]
    bpy.context.view_layer.objects.active = objects[case["active"]] if "active" in case else None
    scene.camera = objects[case["initial_camera"]] if "initial_camera" in case else None
    bpy.context.view_layer.update()

    def state():
        result = {
            "cursor": items.transforms([scene.cursor.matrix], w),
            "camera": items.values([objects.index(scene.camera) if scene.camera else -1], w),
        }
        for i, obj in enumerate(objects):
            result[f"object {i}"] = items.transforms([obj.matrix_basis, obj.matrix_world], w)
            if obj.type == "CAMERA":
                result[f"scale {i}"] = items.values([obj.data.ortho_scale], w)
        return result

    before = state()
    status = operate(case)
    after = state()
    return {"out": {**after, "status": status}, "changed": before != after}
