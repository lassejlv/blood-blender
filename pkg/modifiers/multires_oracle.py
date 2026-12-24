# SPDX-License-Identifier: GPL-3.0-or-later
"""Run stack edits on an actual modifier and read both original and evaluated geometry."""
import base64
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import drivers
import items


def run(name, **props):
    status = getattr(bpy.ops.object, name)(**props)
    if "FINISHED" not in status:
        raise RuntimeError(f"{name}: {status}")


def snapshot(ob, writer):
    out = {"base": items.mesh(ob.data, writer), **items.geometry(drivers.evaluated(ob), writer)}
    if ob.modifiers:
        m = ob.modifiers[0]
        levels = [m.levels, m.render_levels]
        if m.type == "MULTIRES":
            levels += [m.sculpt_levels, m.total_levels, int(m.is_external)]
        out["levels"] = items.values(levels, writer)
        out["stack"] = items.text([m.type, m.name, Path(getattr(m, "filepath", "")).name])
    return out


def multires(case, writer):
    ob = drivers.add_object("subject", items.make_mesh(case["mesh"]))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    key = case["feature"]
    props = case.get("props", {})
    if key == "op.object.subdivision_set":
        if "initial" in case:
            run("subdivision_set", level=case["initial"])
    else:
        m = ob.modifiers.new("Multires", "MULTIRES")
        for mode in case.get("seed", []):
            run("multires_subdivide", modifier=m.name, mode=mode)
        if "level" in case:
            m.levels = case["level"]
        if "source" in case:
            src = drivers.add_object("source", items.make_mesh(case["source"]))
            src.select_set(True)
            if case.get("pre_reshape"):
                run("multires_reshape", modifier=m.name)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "grids.btx"
        if key == "op.object.multires_external_pack":
            run("multires_external_save", filepath=str(path), relative_path=False)
        before = drivers.evaluated(ob).data.copy()
        before_base = ob.data.copy()
        levels = [(m.levels, getattr(m, "total_levels", 0), getattr(m, "is_external", False)) for m in ob.modifiers]
        if key == "modifier.MULTIRES":
            items.set_props(m, props)
        elif key == "op.object.multires_external_save":
            run("multires_external_save", filepath=str(path), relative_path=False, **props)
        else:
            run(key.split(".")[-1], **props)
        out = snapshot(ob, writer)
        if path.exists():
            out["file"] = items.text([base64.b64encode(path.read_bytes()).decode("ascii")])
        after = [(m.levels, getattr(m, "total_levels", 0), getattr(m, "is_external", False)) for m in ob.modifiers]
        changed = levels != after or not drivers.same(before, drivers.evaluated(ob).data) or not drivers.same(before_base, ob.data)
        if key == "modifier.MULTIRES":
            changed = not drivers.same(ob.data, drivers.evaluated(ob).data)
        return {"out": out, "changed": changed}
