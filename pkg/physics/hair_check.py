# SPDX-License-Identifier: GPL-3.0-or-later
"""Selection is not in the hair RNA. Observe it by applying the same weight brush to selected keys."""
import bpy
import json
from pathlib import Path
import sys
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "parity" / "oracle"))
import drivers
import items


def region():
    r = bpy.context.region
    projection = bpy.context.region_data.perspective_matrix
    return {"width": r.width, "height": r.height, "perspective_matrix": [list(row) for row in projection],
            "xray": True, "select_mode": "POINT"}


def setup():
    drivers.clean()
    bpy.ops.mesh.primitive_plane_add()
    ob = bpy.context.object
    bpy.ops.object.particle_system_add()
    settings = ob.particle_systems.active.settings
    settings.type = "HAIR"
    settings.count, settings.hair_step, settings.hair_length = 7, 3, 3.0
    bpy.context.scene.frame_set(1)
    return ob


def run(case, apply):
    ob = setup()
    op = case["feature"].split(".")[-1]
    shape = case.get("shape", False)
    if op == "shape_cut":
        bpy.ops.mesh.primitive_cube_add(size=case["cutter"])
        cutter = bpy.context.object
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.context.scene.tool_settings.particle_edit.shape_object = cutter
    if op == "unify_length" or case.get("curved"):
        ob.particle_systems.active.settings.factor_random = 0.15
        bpy.context.scene.frame_set(1)
    if op != "particle_edit_toggle":
        bpy.ops.particle.particle_edit_toggle()
        if op == "shape_cut":
            bpy.context.scene.tool_settings.particle_edit.shape_object = cutter
        bpy.context.scene.tool_settings.particle_edit.select_mode = "POINT"
        bpy.ops.particle.select_all(action="DESELECT")
        if op in ("select_more", "select_less", "select_linked", "weight_set"):
            bpy.ops.particle.select_tips()
        if op == "select_less":
            bpy.ops.particle.select_more()
        if op == "select_linked_pick" and case["props"].get("deselect"):
            bpy.ops.particle.select_all(action="SELECT")
        if op in ("hide", "reveal"):
            bpy.ops.particle.select_random(seed=12)
        if op == "reveal":
            bpy.ops.particle.hide()
        if shape:
            if op == "delete":
                bpy.ops.particle.select_tips()
            else:
                bpy.ops.particle.select_all(action="SELECT")
            if op == "connect_hair":
                with bpy.context.temp_override(particle_system=ob.particle_systems.active):
                    bpy.ops.particle.disconnect_hair()
            if op == "edited_clear":
                bpy.ops.particle.subdivide()
                with bpy.context.temp_override(particle_system=ob.particle_systems.active):
                    bpy.ops.particle.disconnect_hair()
                bpy.ops.particle.particle_edit_toggle()
    if apply:
        with drivers.window_override(), bpy.context.temp_override(particle_system=ob.particle_systems.active):
            if op == "select_linked_pick":
                bpy.context.space_data.shading.show_xray = True
                assert region() == json.loads(Path(case["view"]).read_text())
            assert "FINISHED" in getattr(bpy.ops.particle, op)(**case.get("props", {}))
    if op == "edited_clear":
        bpy.context.scene.frame_set(1)
        bpy.ops.particle.particle_edit_toggle()
    if op == "hide":
        bpy.ops.particle.select_all(action="SELECT")
    if not shape and op not in ("weight_set", "particle_edit_toggle"):
        bpy.ops.particle.weight_set()
    data = [int(ob.mode == "PARTICLE_EDIT")]
    if shape:
        data.append(int(ob.particle_systems.active.is_global_hair))
    for particle in ob.particle_systems.active.particles:
        data.append(len(particle.hair_keys))
        for key in particle.hair_keys:
            data.extend([*key.co_local, key.time, key.weight])
    if ob.mode == "PARTICLE_EDIT":
        bpy.ops.particle.particle_edit_toggle()
    return data


def hair_edit(case, w):
    before = run(case, False)
    after = run(case, True)
    return {"changed": before != after, "out": {"hair": items.values(after, w)}}


if __name__ == "__main__":
    drivers.start()
    setup()
    bpy.ops.particle.particle_edit_toggle()
    with drivers.window_override():
        path = Path(__file__).with_name("fixtures") / "particle_view.json"
        path.write_text(json.dumps(region(), indent=2) + "\n")
