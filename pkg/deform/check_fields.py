# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare attributes as well as geometry for modifiers which move no vertices."""
import drivers
import items


def uv(case, w):
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    others = drivers.add_objects(case)
    modifier = ob.modifiers.new("m", case["feature"].split(".")[-1])
    if "projectors" in case:
        modifier.projector_count = len(case["projectors"])
        for slot, name in zip(modifier.projectors, case["projectors"]):
            slot.object = others[name]
    items.set_props(modifier, case.get("props"), others)
    before = [[tuple(d.uv) for d in layer.data] for layer in ob.data.uv_layers]
    mesh = drivers.evaluated(ob).data
    after = [[tuple(d.uv) for d in layer.data] for layer in mesh.uv_layers]
    return {"out": {"mesh": items.mesh(mesh, w)}, "changed": before != after}
