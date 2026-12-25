# SPDX-License-Identifier: GPL-3.0-or-later
"""Read the active camera's actual RNA collection and Image user count."""
import bpy
import items


def background(case, writer):
    cam = bpy.data.cameras.new("Test Camera")
    image = bpy.data.images.new("Plate", width=16, height=16)
    with bpy.context.temp_override(camera=cam):
        if case.get("seed"):
            bpy.ops.view3d.camera_background_image_add(name="Plate")
        if case.get("pair"):
            bpy.ops.view3d.camera_background_image_add()
        count = len(cam.background_images)
        result = getattr(bpy.ops.view3d, case["feature"].split(".")[-1])(**case.get("props", {}))
        names = sorted(result)
        values = [cam.show_background_images, image.users, len(cam.background_images)]
        for b in cam.background_images:
            names.extend([b.source, b.image.name if b.image else "-", b.display_depth, b.frame_method])
            values.extend([*b.offset, b.scale, b.rotation, b.use_flip_x, b.use_flip_y, b.alpha,
                           b.show_expanded, b.use_camera_clip, b.show_background_image])
        return {"changed": count != len(cam.background_images),
                "out": {"names": items.text(names), "values": items.values(values, writer, 1)}}
