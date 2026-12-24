# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the rig operator sweeps for tools/parity/parity."""
import json
from pathlib import Path

checks = []


def case(feature, *, before=None, call=None, props=None, sweep=(), alternatives=None):
    shared = {"fields": "./parity/fields.json"}
    if before:
        shared["before"] = before
    if props:
        shared["props"] = props
    if call:
        shared["call"] = call
    checks.append({"name": feature.replace(".", "_"), "feature": feature, "driver": "./parity/oracle.py:check",
                   "tolerance": {"abs": 5e-6, "rel": 2e-6}, "case": shared, "sweep": sweep,
                   "cases": alternatives or [{}]})


extra = ["armature.bone_primitive_add", {"name": "Target", "length": .75, "align": "AXES"}]
pose = ["object.mode_set", {"mode": "POSE"}]
leave = ["object.mode_set", {"mode": "OBJECT"}]
selected = [extra, pose, ["pose.select_all", {"action": "SELECT"}]]
case("object.ARMATURE", props={"radius": 1.5})
case("mode.EDIT_ARMATURE", before=[leave], call="object.mode_set", props={"mode": "EDIT"})
case("mode.POSE", call="object.mode_set", props={"mode": "POSE"})
case("op.object.posemode_toggle", before=[leave])
actions = [{"props": {"action": action}} for action in ("SELECT", "DESELECT", "INVERT", "TOGGLE")]
case("op.armature.select_all", before=[extra], alternatives=actions)
case("op.pose.select_all", before=[extra, pose], alternatives=actions)
case("op.armature.bone_primitive_add", sweep=["space", "align"], props={"name": "Bone", "length": 1.375, "use_deform": False})
case("op.armature.click_extrude")
case("op.armature.extrude", alternatives=[{}, {"props": {"forked": True}}])
case("op.pose.ik_add", before=selected, alternatives=[{}, {"props": {"with_targets": False}}])
case("op.pose.ik_clear", before=selected + [["pose.ik_add", {}]])
result = {"port": {"entry": "rig.parity.main"}, "checks": checks}
Path(__file__).parents[1].joinpath("parity.json").write_text(json.dumps(result, indent=2) + "\n")
