# SPDX-License-Identifier: GPL-3.0-or-later
"""Drive Blender's RegionView3D with no display, using the Layout region."""
import bpy
import drivers
import items
from mathutils import Quaternion


def navigation(case, writer):
    bpy.context.preferences.view.smooth_view = 0
    with drivers.window_override():
        r = bpy.context.region
        view = bpy.context.space_data.region_3d
        if case.get("projection") == "CAMERA":
            bpy.ops.object.camera_add()
            bpy.context.scene.camera = bpy.context.object
            bpy.context.space_data.camera = bpy.context.object
            bpy.context.view_layer.update()
        view.view_perspective = case.get("projection", "PERSP")
        view.view_camera_roll = case.get("roll", 0)
        view.use_view_flip_x = case.get("flipped", False)
        # Background mode retains the saved view inverse, even if the quaternion
        # changes. Start at that rotation for steps about the screen X or Z axis.
        view.view_rotation = Quaternion(case.get("rotation", (1, 0, 0, 0)))
        view.view_location = (1, 2, 3)
        view.view_distance = case.get("distance", 10)
        bpy.context.space_data.lens = case.get("lens", 50)
        if "cube" in case:
            assert (r.width, r.height) == tuple(case["size"])
            bpy.ops.mesh.primitive_cube_add(size=case["cube"], location=case["center"])
            bpy.context.view_layer.update()
        if "cursor" in case:
            bpy.context.scene.cursor.location = case["cursor"]

        def state():
            return [
                *view.view_location, view.view_distance, *view.view_rotation,
                view.view_perspective == "ORTHO", bpy.context.space_data.lens,
                *view.view_camera_offset, view.view_camera_zoom,
                view.view_perspective == "CAMERA", view.view_camera_roll, view.use_view_flip_x,
            ]

        before = state()
        op = getattr(bpy.ops.view3d, case["feature"].split(".")[-1])
        assert "FINISHED" in op(**case.get("props", {}))
        after = state()
        return {"out": {"view": items.values(after, writer)}, "changed": before != after}
