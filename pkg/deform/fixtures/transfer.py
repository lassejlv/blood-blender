# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate input attributes and menu combinations for check_transfer.py."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
features = [json.loads(line) for line in (root / "../../tools/parity/list/data/features.jsonl").read_text().splitlines()]
modes = {f["key"]: f.get("modes", {}) for f in features}
fields = {
    "VGROUP_WEIGHTS": ("Bone", "POINT", "GROUP"),
    "BEVEL_WEIGHT_VERT": ("bevel_weight_vert", "POINT", "FLOAT"),
    "COLOR_VERTEX": ("Col", "POINT", "FLOAT_COLOR"),
    "SHARP_EDGE": ("sharp_edge", "EDGE", "BOOLEAN"),
    "SEAM": ("uv_seam", "EDGE", "BOOLEAN"),
    "CREASE": ("crease_edge", "EDGE", "FLOAT"),
    "BEVEL_WEIGHT_EDGE": ("bevel_weight_edge", "EDGE", "FLOAT"),
    "FREESTYLE_EDGE": ("freestyle_edge", "EDGE", "BOOLEAN"),
    "CUSTOM_NORMAL": ("custom_normal", "CORNER", "CUSTOM"),
    "COLOR_CORNER": ("Col", "CORNER", "FLOAT_COLOR"),
    "UV": ("Detail", "CORNER", "FLOAT2"),
    "SMOOTH": ("sharp_face", "FACE", "BOOLEAN"),
    "FREESTYLE_FACE": ("freestyle_face", "FACE", "BOOLEAN"),
}
counts = {"POINT": 8, "EDGE": 12, "CORNER": 24, "FACE": 6}
suffix = {"POINT": "verts", "EDGE": "edges", "CORNER": "loops", "FACE": "polys"}


def values(n, kind, target):
    for i in range(n):
        x = 0.25 if target else ((i * 3) % 7 + 1) / 8
        yield {"GROUP": x, "FLOAT": x, "BOOLEAN": bool(i % 2) != target,
               "FLOAT_COLOR": [x, 0.25, 0.8, 1], "FLOAT2": [x, 1 - x],
               "CUSTOM": [0.6, 0, 0.8]}[kind]


def case(feature, data, **kwargs):
    name, domain, kind = fields[data]
    layer = dict(name=name, type=kind, domain=domain, src=list(values(counts[domain], kind, False)))
    if "datalayout" not in feature and kind != "CUSTOM":
        layer["dst"] = list(values(counts[domain], kind, True))
    if feature.startswith("modifier"):
        key = suffix[domain]
        props = {f"use_{key[:-1]}_data": True, "data_types_" + key: [data]}
    else:
        props = {"data_type": data}
    props.update(kwargs)
    return dict(mesh="fixture:cube", layer=layer, props=props)


checks = []
for feature in ("op.object.data_transfer", "op.object.datalayout_transfer", "modifier.DATA_TRANSFER"):
    cases = []
    for kind, (_, domain, _) in fields.items():
        mapping = suffix[domain][:-1] + "_mapping"
        args = {mapping: "TOPOLOGY"} if mapping in modes[feature] else {}
        cases.append(case(feature, kind, **args))
    for mapping, kind in (("vert_mapping", "BEVEL_WEIGHT_VERT"), ("edge_mapping", "CREASE"),
                          ("loop_mapping", "UV"), ("poly_mapping", "SMOOTH"), ("mix_mode", "VGROUP_WEIGHTS")):
        for mode in modes[feature].get(mapping, []):
            cases.append(case(feature, kind, **{mapping: mode}))
    if feature.startswith("op."):
        for selection in ("ALL", "ACTIVE", "BONE_SELECT", "BONE_DEFORM"):
            cases.append(case(feature, "VGROUP_WEIGHTS", layers_select_src=selection,
                              layers_select_dst="ACTIVE" if selection == "ACTIVE" else "NAME"))
        cases.append(case(feature, "UV", layers_select_src="ALL", layers_select_dst="INDEX"))
    else:
        for layer, kind in (("vgroup", "VGROUP_WEIGHTS"), ("vcol_vert", "COLOR_VERTEX"),
                            ("vcol_loop", "COLOR_CORNER"), ("uv", "UV")):
            for dst in ("NAME", "INDEX"):
                cases.append(case(feature, kind, **{f"layers_{layer}_select_src": "ALL", f"layers_{layer}_select_dst": dst}))
    if "datalayout" in feature:
        cases.extend([dict(c, source_last=True) for c in cases])
    path = "fixtures/" + feature.lower().replace(".", "-") + ".jsonl"
    (root / path).write_text("".join(json.dumps(c, separators=(",", ":")) + "\n" for c in cases))
    checks.append(dict(name=feature.replace(".", "-"), feature=feature, driver="./check_transfer.py:run",
                       tolerance=dict(abs=2e-6, rel=1e-6), cases="./" + path))
text = (root / "parity.json").read_text().splitlines()
text = [line for line in text if "./check_transfer.py:run" not in line]
text[3:3] = ["    " + json.dumps(c, separators=(",", ":")) + "," for c in checks]
(root / "parity.json").write_text("\n".join(text) + "\n")
