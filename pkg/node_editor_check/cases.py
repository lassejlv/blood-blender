# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json, the checks of the node editor: python3 pkg/node_editor_check/cases.py"""
import json
from pathlib import Path

CHECKS = []
EXACT = {"abs": 0, "rel": 0}


def check(feature, cases, tolerance=None, sweep=None, **shared):
    c = {"name": feature.replace("_", "-"), "driver": "./oracle.py:run", "feature": "op.node." + feature,
         "tolerance": tolerance or {"abs": 1e-3, "rel": 1e-6}, "case": shared, "cases": cases}
    if sweep:
        c["sweep"] = sweep
    CHECKS.append(c)


def window(feature, cases, tolerance=None):
    check(feature, cases, tolerance or {"abs": 1.5, "rel": 5e-3})
    CHECKS[-1]["feature"] = feature
    CHECKS[-1]["name"] = feature.replace(".", "-").replace("_", "-").lower()


def with_(base, **more):
    return {**base, **more}


# A row of geometry nodes: a grid that is moved, joined with a cube and given to the output.
ROW = dict(
    interface=[["OUTPUT", "Geometry", "NodeSocketGeometry"]],
    nodes=[
        {"t": "GeometryNodeMeshGrid", "n": "Grid", "at": [-600, 200], "s": 1},
        {"t": "GeometryNodeMeshCube", "n": "Cube.big", "at": [-600, -120]},
        {"t": "GeometryNodeSetPosition", "n": "Set Position", "at": [-380, 200], "color": [0.2, 0.5, 0.7]},
        {"t": "GeometryNodeJoinGeometry", "n": "Join-all", "at": [-180, 60]},
        {"t": "GeometryNodeMeshCube", "n": "Cube_small", "at": [-380, -160], "color": [0.2, 0.5, 0.701]},
        {"t": "NodeGroupOutput", "n": "Group Output", "at": [40, 60]},
    ],
    links=[["Grid", "Mesh", "Set Position", "Geometry"], ["Set Position", "Geometry", "Join-all", "Geometry"], ["Cube.big", "Mesh", "Join-all", "Geometry"],
           ["Cube_small", "Mesh", "Join-all", "Geometry"], ["Join-all", "Geometry", "Group Output", "Geometry"]],
    active="Grid",
)


def picked(base, names, active=None):
    """The same tree with these nodes selected."""
    nodes = [{k: v for k, v in n.items() if k != "s"} | ({"s": 1} if n["n"] in names else {}) for n in base["nodes"]]
    out = {**base, "nodes": nodes, "active": active or (names[-1] if names else base.get("active"))}
    if out["active"] is None:
        del out["active"]
    return out


# A material: two textures mixed into a shader.
SHADE = dict(
    tree="shader",
    nodes=[
        {"t": "ShaderNodeTexNoise", "n": "Noise", "at": [-700, 200], "set": {"noise_dimensions": "4D"}, "in": {"Scale": 7.5}},
        {"t": "ShaderNodeTexVoronoi", "n": "Voronoi", "at": [-700, -160], "set": {"feature": "SMOOTH_F1"}},
        {"t": "ShaderNodeBrightContrast", "n": "Bright", "at": [-480, 100], "s": 1},
        {"t": "ShaderNodeHueSaturation", "n": "Hue", "at": [-480, -120]},
        {"t": "ShaderNodeBsdfPrincipled", "n": "Shader", "at": [-260, 160]},
        {"t": "ShaderNodeOutputMaterial", "n": "Out", "at": [60, 160]},
    ],
    links=[["Noise", "Color", "Bright", "Color"], ["Voronoi", "Color", "Hue", "Color"], ["Bright", "Color", "Shader", "Base Color"], ["Hue", "Color", "Shader", "Emission Color"], ["Shader", "BSDF", "Out", "Surface"]],
    active="Bright",
)

# Nodes in frames, one frame in another.
FRAMES = dict(
    nodes=[
        {"t": "NodeFrame", "n": "Outer", "label": "Everything", "at": [-500, 300]},
        {"t": "NodeFrame", "n": "Inner", "p": "Outer", "at": [-400, 200]},
        {"t": "ShaderNodeMath", "n": "Math", "at": [-300, 100], "p": "Inner"},
        {"t": "ShaderNodeClamp", "n": "Clamp", "at": [-120, 80], "p": "Inner"},
        {"t": "ShaderNodeValue", "n": "Value", "at": [-300, -160], "p": "Outer"},
        {"t": "ShaderNodeMath", "n": "Free", "at": [260, 60], "set": {"operation": "MULTIPLY_ADD"}},
    ],
    links=[["Value", "Value", "Math", "Value"], ["Math", "Value", "Clamp", "Value"], ["Clamp", "Result", "Free", "Value"]],
)

exec((Path(__file__).parent / "cases_select.py").read_text())
exec((Path(__file__).parent / "cases_edit.py").read_text())
exec((Path(__file__).parent / "cases_groups.py").read_text())
exec((Path(__file__).parent / "cases_add.py").read_text())
exec((Path(__file__).parent / "cases_swap.py").read_text())
exec((Path(__file__).parent / "cases_view.py").read_text())
exec((Path(__file__).parent / "cases_mouse.py").read_text())
exec((Path(__file__).parent / "cases_window.py").read_text())
exec((Path(__file__).parent / "cases_compositor.py").read_text())
exec((Path(__file__).parent / "cases_sync.py").read_text())

out = {"license": "SPDX-License-Identifier: GPL-3.0-or-later", "port": {"entry": "node_editor_check.main"}, "checks": CHECKS}
(Path(__file__).parent / "parity.json").write_text(json.dumps(out, indent=None, separators=(",", ":")).replace("},{\"name\"", "},\n{\"name\"") + "\n")
print(len(CHECKS), "checks,", sum(len(c["cases"]) for c in CHECKS), "cases")
