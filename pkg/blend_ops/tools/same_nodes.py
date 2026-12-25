# SPDX-License-Identifier: GPL-3.0-or-later
"""Compares node trees: same_nodes.py BLENDER.json OTHER.json. The other is what node_facts.py wrote about another file,
or, with --ours, what `blend_ops.trees` printed. Prints what differs. Numbers may differ by one part in a million."""
import json
import math
import re
import sys

ours = "--ours" in sys.argv
want, got = (json.load(open(p)) for p in [a for a in sys.argv[1:] if a.endswith(".json")])
bad = []


def same(at, a, b):
    if isinstance(a, bool) or isinstance(b, bool) or isinstance(a, str) or a is None or b is None:
        if a != b and not (a in (None, "") and b in (None, "")):
            bad.append((at, a, b))
    elif isinstance(a, dict):
        for k in a:
            if k not in b:
                bad.append(("%s.%s" % (at, k), a[k], "nothing"))
            else:
                same("%s.%s" % (at, k), a[k], b[k])
        if not ours:
            bad.extend(("%s.%s" % (at, k), "nothing", b[k]) for k in b if k not in a)
    elif isinstance(a, list):
        if at.endswith("settings.vector") and isinstance(b, list):
            # As many numbers as the dimensions say.
            b = b[:len(a)]
        if not isinstance(b, list) or len(a) != len(b):
            bad.append((at, a, b))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                same("%s[%d]" % (at, i), x, y)
    elif not isinstance(b, (int, float)) or not math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6):
        bad.append((at, a, b))


def tree(t):
    """A tree of the document in the words of node_facts.py."""
    panels = {p["identifier"]: p["name"] for p in t["panels"]}
    nodes = {}
    for n in t["nodes"]:
        side = lambda ss: [{"identifier": s["identifier"], "name": s["name"], "type": s["type"], "hide": s["hide"], "enabled": s["enabled"], "value": s["default_value"]} for s in ss]
        base = {k: n[k] for k in ("bl_idname", "label", "location", "width", "parent", "select", "mute", "hide", "show_options", "use_custom_color", "color")}
        nodes[n["name"]] = {**base, "settings": {k: v for k, v in n.items() if k not in base}, "inputs": side(n["inputs"]), "outputs": side(n["outputs"])}
    links = []
    for i, l in enumerate(t["links"]):
        into = [k for k, x in enumerate(t["links"]) if (x["to_node"], x["to_socket"]) == (l["to_node"], l["to_socket"])]
        links.append("%s.%s > %s.%s %d%s" % (l["from_node"], l["from_socket"], l["to_node"], l["to_socket"], into.index(i), " muted" if l["is_muted"] else ""))
    face = []

    def items(panel):
        order = [("INPUT", s) for s in t["inputs"] if s["is_panel_toggle"]] + [("OUTPUT", s) for s in t["outputs"]] + [("INPUT", s) for s in t["inputs"] if not s["is_panel_toggle"]]
        for name, s in order:
            if s["panel"] == panel:
                face.append({"socket": s["name"], "in": panels.get(panel, ""), "side": name, "type": s["type"], "description": s["description"], "hide_value": s["hide_value"], "identifier": s["identifier"], "value": s["default_value"]})
        for p in t["panels"]:
            if p["parent"] == panel:
                face.append({"panel": p["name"], "in": panels.get(panel, ""), "closed": p["default_closed"]})
                items(p["identifier"])
    items(0)
    return {"kind": t["kind"], "nodes": nodes, "links": sorted(links), "interface": face, "active": t["active"]}


TYPES = {"FLOAT": "VALUE", "BOOL": "BOOLEAN", "COLOR": "RGBA", "INTVECTOR": "INT_VECTOR"}
if ours:
    for k, v in got.items():
        if "nodes" in v:
            got[k] = tree(v)
        elif "node_group" in v:
            got[k] = {"node_group": v["node_group"], "inputs": {i["identifier"]: {"value": i["value"], "attribute": i["attribute_name"]} for i in v.get("inputs", ())}, "outputs": {i["identifier"]: {"attribute": i["attribute_name"]} for i in v.get("outputs", ())}}
    for v in want.values():
        if "nodes" in v:
            for i in v["interface"]:
                if "type" in i:
                    word = re.match("Float|IntVector|Int|Bool|Vector|Color|Rotation|Matrix|String|Menu|Shader|Object|Image|Geometry|Collection|Texture|Material|Bundle|Closure|Font|Sound", i["type"]).group(0).upper()
                    i["type"] = TYPES.get(word, word)
        elif "node_group" in v:
            v["inputs"] = {k: {"value": i["value"], "attribute": i["attribute"]} for k, i in v["inputs"].items()}
            v["outputs"] = {k: {"attribute": i["attribute"]} for k, i in v["outputs"].items()}
same("", want, got)
for at, a, b in bad[:int(sys.argv[-1]) if sys.argv[-1].isdigit() else 60]:
    print("%s: %s, not %s" % (at, str(a)[:90], str(b)[:90]))


def count(v):
    return sum(map(count, v.values())) if isinstance(v, dict) else sum(map(count, v)) if isinstance(v, list) else 1


print(len(bad), "of", count(want), "values differ")
sys.exit(1 if bad else 0)
