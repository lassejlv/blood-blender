# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the linking collection, selected objects and the render after each operator."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import document


def state(lamp, subjects):
    group = lamp.light_linking.blocker_collection
    result = [group is not None]
    for ob in subjects:
        index = group.objects.find(ob.name) if group else -1
        exclude = index >= 0 and group.collection_objects[index].light_linking.link_state == "EXCLUDE"
        result.extend((ob.select_get(), index >= 0, exclude))
    return result


def check(case, writer):
    import items
    s = document.build()
    name = case["feature"].split(".")[-1]
    lamp = s.objects["light"]
    lamp.name = "Point"
    cube = s.objects["Cube"]
    other = s.objects["Instance"]
    floor = s.objects["Plane"]
    bpy.ops.object.select_all(action="DESELECT")
    lamp.select_set(True)
    cube.select_set(True)
    bpy.context.view_layer.objects.active = lamp
    subjects = [lamp, cube, other, floor]
    if name in {"light_linking_blockers_select", "light_linking_unlink_from_collection"}:
        bpy.ops.object.light_linking_blockers_link()
        cube.select_set(False)
        other.select_set(True)
    before = state(lamp, subjects)
    if name == "light_linking_unlink_from_collection":
        with bpy.context.temp_override(id=cube, collection=lamp.light_linking.blocker_collection):
            bpy.ops.object.light_linking_unlink_from_collection()
    else:
        getattr(bpy.ops.object, name)(**case.get("props", {}))
    after = state(lamp, subjects)
    passes, _ = document.x.render()
    out = {k: items.image(a.ravel().tolist(), a.shape[1], a.shape[0], a.shape[2], writer) for k, a in passes.items()}
    out[lamp.light_linking.blocker_collection.name] = items.values(np.asarray(after, dtype=np.float32), writer)
    return {"changed": after != before, "out": out}
