# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json: python3 pkg/blend_check/checks.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES = "./../objects/parity/scenes/"
BUILT = {"meshes": {n: "fixture:" + n for n in ("cube", "plane", "cylinder")}}
YARD, LAYERS, SCENE2 = ({"scene": SCENES + n + ".json", **BUILT} for n in ("yard", "two layers", "two scenes"))
FILE = {"library": "./../blend_ops/fixtures/scene.blend"}
SHED = {"layer": {"select": ["Shed"], "active": "Shed"}}
LINKED = [["wm.link", {"directory": "$LIBRARY/Object/", "filename": "Follower"}], ["wm.link", {"directory": "$LIBRARY/Collection/", "filename": "Deep"}]]
MOVED = [["object.duplicate", {}], ["object.rotation_clear", {}], ["object.move_to_collection", {"collection_uid": "#Collection/Garden", "is_new": True, "new_collection_name": "New"}]]
DELETED = [["object.duplicate", {}], ["object.delete", {}], ["object.select_all", {"action": "SELECT"}]]


def open_file(name="a.blend"):
    return ["wm.open_mainfile", {"filepath": "$TMP/" + name}]


def undos(n):
    return [["ed.undo", {}]] * n


checks = {
    "op.ed.undo": [{**YARD, **SHED, "before": MOVED[:n]} for n in (1, 2, 3)] + [{**YARD, **SHED, "before": DELETED}, {**YARD, **SHED, "before": DELETED + undos(1)}, {**LAYERS, "before": [["object.select_all", {"action": "SELECT"}], ["object.delete", {}]]}],
    "op.ed.redo": [{**YARD, **SHED, "before": MOVED[:n] + undos(k)} for n, k in ((1, 1), (3, 2), (3, 3))] + [{**YARD, **SHED, "before": DELETED + undos(2)}],
    "op.wm.open_mainfile": [{**FILE, "props": {"filepath": "$LIBRARY"}}, {**YARD, **SHED, "before": [["wm.save_as_mainfile", {"filepath": "$TMP/a.blend"}], ["object.delete", {}]], "props": {"filepath": "$TMP/a.blend"}}],
    "op.wm.save_as_mainfile": [{**x, "props": {"filepath": "$TMP/a.blend", **p}, "after": [["object.select_all", {"action": "DESELECT"}], open_file()]} for x in ({**YARD, **SHED}, LAYERS, SCENE2, {}) for p in ({}, {"compress": True})]
    + [{**YARD, **SHED, "props": {"filepath": "$TMP/b.blend", "copy": True}, "after": [["object.delete", {}], open_file("b.blend")]}],
    "op.wm.save_mainfile": [{**YARD, **SHED, "before": [["wm.save_as_mainfile", {"filepath": "$TMP/a.blend"}], *MOVED], "props": p, "after": [["object.delete", {}], open_file()]} for p in ({}, {"compress": True})]
    + [{**SCENE2, "props": {"filepath": "$TMP/c.blend"}, "after": [open_file("c.blend")]}],
    "op.wm.append": [{**x, **FILE, "props": {"directory": "$LIBRARY/%s/" % kind, "filename": name, **p}} for x in ({}, {**YARD, **SHED}) for kind, name in (("Object", "Follower"), ("Collection", "Deep"), ("Material", "Red"), ("Mesh", "Cube"))
                     for p in ({}, {"autoselect": False, "active_collection": False}, {"set_fake": True})]
    + [{**FILE, "props": {"directory": "$LIBRARY/Collection/", "filename": "Deep", "instance_collections": True}}, {**FILE, "props": {"directory": "$LIBRARY/Mesh/", "filename": "Cube", "instance_object_data": False, "set_fake": True}}],
    "op.wm.link": [{**x, **FILE, "props": {"directory": "$LIBRARY/%s/" % kind, "filename": name, **p}} for x in ({}, {**YARD, **SHED}) for kind, name in (("Object", "Follower"), ("Collection", "Deep"), ("Material", "Red"), ("Mesh", "Cube"))
                   for p in ({}, {"autoselect": False, "active_collection": False}, {"instance_collections": False, "instance_object_data": False})]
    + [{**FILE, "props": {"directory": "$LIBRARY/%s/" % kind, "filename": name}, "after": [["wm.save_as_mainfile", {"filepath": "$TMP/a.blend"}], ["wm.read_homefile", {"use_factory_startup": True}], open_file()]} for kind, name in (("Object", "Follower"), ("Collection", "Deep"), ("Mesh", "Cube"))]
    + [{**FILE, "before": [["wm.link", {"directory": "$LIBRARY/Object/", "filename": "Follower"}]], "props": {"directory": "$LIBRARY/Collection/", "filename": "Deep"}}],
    "op.wm.lib_reload": [{**YARD, **SHED, "before": [["wm.save_as_mainfile", {"filepath": "$TMP/lib.blend"}], *change, ["wm.save_as_mainfile", {"filepath": "$TMP/new.blend"}], ["wm.read_homefile", {"use_factory_startup": True}],
                                                     *(["wm.link", {"directory": "$TMP/lib.blend/%s/" % kind, "filename": name, "instance_collections": False}] for kind, name in links), ["copy", {"from": "$TMP/new.blend", "to": "$TMP/lib.blend"}]],
                          "props": {"library": "lib.blend", "directory": "$TMP/", "filename": "lib.blend"}}
                         for change in ([["object.rotation_clear", {}]], [["object.select_all", {"action": "SELECT"}], ["object.location_clear", {}]]) for links in ([("Object", "Shed")], [("Collection", "Garden"), ("Object", "Shed")])],
    "op.wm.lib_relocate": [{**x, **FILE, "copies": ["b.blend"], "before": LINKED, "props": {"library": "scene.blend", "directory": "$TMP/", "filename": "b.blend"}, "after": after} for x in ({}, {**YARD, **SHED}) for after in ([], [["wm.save_as_mainfile", {"filepath": "$TMP/a.blend"}], ["wm.read_homefile", {"use_factory_startup": True}], open_file()])],
    "op.wm.read_homefile": [{**YARD, **SHED, "props": p} for p in ({"use_factory_startup": True}, {"use_factory_startup": True, "use_empty": True})],
}
out = {"port": {"entry": "blend_check.main"}, "checks": [
    {"name": key.split(".", 1)[1], "driver": "./oracle.py:session", "feature": key, "tolerance": {"abs": 2e-6, "rel": 2e-6}, "case": {"fields": "./../objects/parity/fields.json"}, "cases": cases}
    for key, cases in checks.items()]}
with open(os.path.join(HERE, "parity.json"), "w") as f:
    f.write(json.dumps(out, separators=(",", ":")).replace('{"name"', '\n{"name"').replace('},{"scene"', '},\n  {"scene"') + "\n")
print(sum(len(c["cases"]) for c in out["checks"]), "cases")
