# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise MOD_cloth.cc and MOD_collision.cc on objects built with the normal operators."""

import bpy
import drivers
import items


def drape(case, w):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12)
    ball = bpy.context.object
    bpy.ops.object.modifier_add(type="COLLISION")
    items.set_props(ball.collision, case.get("props", {}))
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=10, y_subdivisions=10, size=3.5, location=(0, 0, 1.2))
    sheet = bpy.context.object
    bpy.ops.object.modifier_add(type="CLOTH")
    out = {}
    for frame in range(1, max(case["read"]) + 1):
        bpy.context.scene.frame_set(frame)
        if frame in case["read"]:
            verts = [v.co[:] for v in drivers.evaluated(sheet).data.vertices]
            out[f"frame {frame}"] = items.values(verts, w, 3)
    return {"changed": max(v[2] for v in verts) - min(v[2] for v in verts) > 0.01, "out": out}


def rigid(case, w):
    scene = bpy.context.scene
    name = case["feature"].split(".")[-1]
    targets = []
    for x in (-2, 2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 3))
        targets.append(bpy.context.object)
    for target in targets:
        target.select_set(True)
    if name == "world_remove":
        bpy.ops.rigidbody.world_add()
    elif name in ("object_remove", "object_settings_copy"):
        bpy.ops.rigidbody.object_add()
        targets[-1].rigid_body.mass = 3.5
    elif name in ("objects_remove", "shape_change"):
        bpy.ops.rigidbody.objects_add()
    elif name == "constraint_remove":
        bpy.ops.rigidbody.constraint_add()

    def snapshot():
        numbers, labels = [], []

        def save(data):
            numbers.append(int(data is not None))
            if data is None:
                return
            for prop in data.bl_rna.properties:
                key = prop.identifier
                if key in ("rna_type", "point_cache", "effector_weights"):
                    continue
                value = getattr(data, key)
                if prop.type == "ENUM":
                    labels.append(f"{key}={value}")
                elif prop.type == "POINTER":
                    numbers.append(int(value is not None))
                elif prop.is_array:
                    numbers.extend(value)
                else:
                    numbers.append(value)

        world = scene.rigidbody_world
        save(world)
        for group in (world.collection, world.constraints) if world else (None, None):
            numbers.append(len(group.all_objects) if group else 0)
        for ob in targets:
            save(ob.rigid_body)
            save(ob.rigid_body_constraint)
        return numbers, labels

    before = snapshot()
    result = getattr(bpy.ops.rigidbody, name)(**case.get("props", {}))
    numbers, labels = snapshot()
    changed = (numbers, labels) != before
    for frame in range(1, 17):
        scene.frame_set(frame)
    for ob in targets:
        for column in drivers.evaluated(ob).matrix_world.col:
            numbers.extend(column)
    return {"changed": changed, "out": {"state": items.values(numbers, w), "settings": items.text(sorted(result) + labels)}}
