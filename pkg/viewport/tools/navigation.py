# SPDX-License-Identifier: GPL-3.0-or-later
"""Drive Blender's RegionView3D with no display, using the Layout region."""
import bpy
import drivers
import items
from mathutils import Quaternion


def clip_border(case, writer):
    drivers.start()
    with drivers.window_override():
        region = bpy.context.region
        view = bpy.context.space_data.region_3d
        assert [region.width, region.height] == case["size"]
        assert [x for col in view.perspective_matrix.transposed() for x in col] == case["matrix"]
        before = view.use_clip_planes
        result = bpy.ops.view3d.clip_border(**case["props"])
        assert "FINISHED" in result, result
        values = [view.use_clip_planes]
        for x, y, z, w in view.clip_planes:
            values.extend([x, y, z, w / case["distance"]])
        return {"out": {"planes": items.values(values, writer)}, "changed": before != view.use_clip_planes}


def navigation(case, writer):
    # The parity runner reuses a window. Switching its largest area to UV and
    # back changes both the region dimensions and the saved view inverse.
    drivers.start()
    bpy.context.preferences.view.smooth_view = 0
    with drivers.window_override():
        r = bpy.context.region
        view = bpy.context.space_data.region_3d
        if case.get("projection") == "CAMERA" or case["feature"] == "op.view3d.view_camera":
            bpy.ops.object.camera_add()
            bpy.context.scene.camera = bpy.context.object
            bpy.context.space_data.camera = bpy.context.object
            settings = bpy.context.scene.render
            settings.resolution_x, settings.resolution_y = case.get("render", [1920, 1080])
            settings.resolution_percentage = case.get("percentage", 100)
            bpy.context.view_layer.update()
        if "size" in case:
            assert (r.width, r.height) == tuple(case["size"]), (r.width, r.height, case["size"])
        view.view_perspective = case.get("projection", "PERSP")
        view.view_camera_offset = case.get("offset", (0, 0))
        view.view_camera_zoom = case.get("zoom", 0)
        view.view_camera_roll = case.get("roll", 0)
        view.use_view_flip_x = case.get("flipped", False)
        # Background mode retains the saved view inverse, even if the quaternion
        # changes. Start at that rotation for steps about the screen X or Z axis.
        view.view_rotation = Quaternion(case.get("rotation", (1, 0, 0, 0)))
        view.view_location = (1, 2, 3)
        view.view_distance = case.get("distance", 10)
        bpy.context.space_data.lens = case.get("lens", 50)
        if "cube" in case:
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
                *bpy.context.scene.cursor.location, *bpy.context.scene.cursor.matrix.to_quaternion(),
            ]

        before = state()
        op = getattr(bpy.ops.view3d, case["feature"].split(".")[-1])
        result = op(**case.get("props", {}))
        assert "FINISHED" in result, (case["feature"], result)
        after = state()
        return {"out": {"view": items.values(after, writer)}, "changed": before != after}
