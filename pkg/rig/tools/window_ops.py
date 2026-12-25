# SPDX-License-Identifier: GPL-3.0-or-later
"""xvfb-run -a -s "-screen 0 1280x800x24" blender --factory-startup --enable-event-simulate \\
    -p 0 0 1280 800 -P pkg/rig/tools/window_ops.py

Records the operators that need a window: those that pick the bone under the mouse, and those that
work on the active asset of an Asset Browser. The parity runner has no window, so it reads
parity/window.json instead. Run parity/make.py first and again after changing a case."""
import json
import sys
import traceback
from pathlib import Path

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Euler

rig = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(rig / "parity"), str(rig.parent.parent / "tools/parity/oracle")]
import assets
import oracle

checks = json.loads((rig / "parity.json").read_text())["checks"]
todo = [{"feature": check["feature"]} | check.get("case", {}) | case for check in checks
        if check["driver"].endswith("window.py:run") for case in check["cases"]]
table = json.loads((rig / "parity/fields.json").read_text())
found = {}


def context(kind):
    window = bpy.context.window_manager.windows[0]
    area = [a for a in window.screen.areas if a.type == kind][0]
    region = [r for r in area.regions if r.type == "WINDOW"][0]
    return {"window": window, "area": area, "region": region}


def state(case):
    ob = bpy.context.object
    if case["feature"].startswith("op.poselib."):
        return assets.snapshot(ob)
    return oracle.state(ob, table)


def prepare(case):
    with bpy.context.temp_override(**context("VIEW_3D")):
        if bpy.context.object and bpy.context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob)
        for action in list(bpy.data.actions):
            bpy.data.actions.remove(action)
        bpy.context.scene.cursor.location = (0, 0, 0)
        bpy.ops.object.armature_add(enter_editmode=True)
        bpy.context.object.name = "Armature"
        bpy.context.scene.cursor.location = (.75, 1.25, .5)
        for id, args in case["before"]:
            oracle.invoke(id, args)


def beside(where, on=(2, 2)):
    """A click numbers the objects, without which a pick in Pose Mode finds nothing."""
    with bpy.context.temp_override(**where):
        bpy.ops.view3d.select(location=on)


def one(case):
    """Each yield lets Blender handle its events and draw."""
    group, op = case["feature"].removeprefix("op.").split(".")
    call = getattr(getattr(bpy.ops, group), op)
    props = dict(case.get("props", {}))
    prepare(case)
    yield
    if group == "poselib":
        where = context("FILE_BROWSER")
        space = where["area"].spaces.active
        space.params.asset_library_reference = "LOCAL"
        yield
        for _ in range(20):
            space.activate_asset_by_id(bpy.data.actions[props["asset"]])
            yield
            with bpy.context.temp_override(**where):
                if bpy.context.asset and bpy.context.asset.name == props["asset"]:
                    break
        else:
            raise RuntimeError("the asset did not become active")
        del props["asset"]
        with bpy.context.temp_override(**where):
            before = state(case)
            assert call("EXEC_DEFAULT", **props) == {"FINISHED"}
            bpy.context.view_layer.update()
            after = state(case)
    else:
        where = context("VIEW_3D")
        name, region = props.pop("name"), where["region"]
        # A place where a click takes this bone, not its neighbour or a joint.
        for along in (.5, .6, .4, .7, .3, .8):
            ob = bpy.context.object
            with bpy.context.temp_override(**where):
                getattr(bpy.ops, group).select_all(action="DESELECT")
            b = (ob.data.edit_bones if ob.mode == "EDIT" else ob.pose.bones)[name]
            at = location_3d_to_region_2d(region, where["area"].spaces.active.region_3d, ob.matrix_world @ b.head.lerp(b.tail, along))
            spot = (int(at.x), int(at.y))
            assert 0 < spot[0] < region.width and 0 < spot[1] < region.height
            beside(where, spot)
            yield
            bones = ob.data.edit_bones if ob.mode == "EDIT" else ob.pose.bones
            if [b.name for b in bones if b.select] == [name]:
                break
        else:
            raise RuntimeError("no click takes %s in %s" % (name, case["record"]))
        x, y = region.x + spot[0], region.y + spot[1]
        prepare(case)
        for shift in (3, 0):
            where["window"].event_simulate(type="MOUSEMOVE", value="NOTHING", x=x + shift, y=y)
            yield
        beside(where)
        with bpy.context.temp_override(**where):
            before = state(case)
            result = call("INVOKE_DEFAULT", **props)
            assert result == {"FINISHED"}, (case["record"], result)
            bpy.context.view_layer.update()
            after = state(case)
    found[case["record"]] = {"names": after[0], "state": after[1], "changed": before != after}


def every():
    [a for a in bpy.context.window_manager.windows[0].screen.areas if a.type == "DOPESHEET_EDITOR"][0].ui_type = "ASSETS"
    # From the right, where the bones of the cases do not cover each other.
    view = context("VIEW_3D")["area"].spaces.active.region_3d
    view.view_rotation, view.view_location, view.view_distance = Euler((1.22, 0, 1.4)).to_quaternion(), (.3, 1, .6), 7
    yield
    for case in todo:
        yield from one(case)


steps = every()


def tick():
    try:
        next(steps)
        return .05
    except StopIteration:
        (rig / "parity/window.json").write_text(json.dumps(found, separators=(",", ":")) + "\n")
        print("recorded", len(found))
    except Exception:
        traceback.print_exc()
    sys.stdout.flush()
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(tick, first_interval=1)
