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

PATHS = {"library": "./paths.blend", "copies": ["a.blend"], "before": [["wm.open_mainfile", {"filepath": "$TMP/a.blend"}]], "paths": True}
FIND = {"find/lamp.ies": 3, "find/deep/lamp.ies": 9, "find/deep/er/notes.txt": 1, "find/shot_1.png": 4, "find/deep/shot_3.png": 5, "find/beep.wav": 2, "find/empty/ocean": 0, "find/skin.1001.png": 3, "find/deep/wood.png": 2, "wood.png": 3}
PACKS = {**PATHS, "library": "./packs.blend"}
OUTSIDE = {"wood.png": 3, "beep.wav": 4, "letters.woff2": 5}
THERE = {"textures/inside.png": 3, "deep/inside.wav": 4}
SAVED = [["wm.save_as_mainfile", {"filepath": "$TMP/b.blend"}], ["wm.read_homefile", {"use_factory_startup": True}], ["wm.open_mainfile", {"filepath": "$TMP/b.blend"}]]

OWN = {**FILE, "copies": ["lib.blend"], "paths": True, "before": [["wm.save_as_mainfile", {"filepath": "$TMP/a.blend"}], *(["wm.link", {"directory": "$TMP/lib.blend/%s/" % kind, "filename": name}] for kind, name in (("Object", "Follower"), ("Collection", "Deep")))]}
ALONE = [SAVED[0], ["remove", {"path": "$TMP/lib.blend"}], *SAVED[1:]]


def open_file(name="a.blend"):
    return ["wm.open_mainfile", {"filepath": "$TMP/" + name}]


def undos(n):
    return [["ed.undo", {}]] * n


checks = {
    "op.ed.undo": [{**YARD, **SHED, "before": MOVED[:n]} for n in (1, 2, 3)] + [{**YARD, **SHED, "before": DELETED}, {**YARD, **SHED, "before": DELETED + undos(1)}, {**LAYERS, "before": [["object.select_all", {"action": "SELECT"}], ["object.delete", {}]]}],
    "op.ed.redo": [{**YARD, **SHED, "before": MOVED[:n] + undos(k)} for n, k in ((1, 1), (3, 2), (3, 3))] + [{**YARD, **SHED, "before": DELETED + undos(2)}],
    "op.wm.open_mainfile": [{**FILE, "props": {"filepath": "$LIBRARY"}}, {**YARD, **SHED, "before": [["wm.save_as_mainfile", {"filepath": "$TMP/a.blend"}], ["object.delete", {}]], "props": {"filepath": "$TMP/a.blend"}}],
    "op.wm.save_as_mainfile": [{**x, "props": {"filepath": "$TMP/a.blend", **p}, "after": [["object.select_all", {"action": "DESELECT"}], open_file()]} for x in ({**YARD, **SHED}, LAYERS, SCENE2, {}) for p in ({}, {"compress": True})]
    + [{**PATHS, "around": {"deep/down/x": 1}, "props": {"filepath": "$TMP/deep/down/b.blend", "copy": copy}, "after": after} for copy, after in ((False, []), (False, [open_file("deep/down/b.blend")]), (True, []), (True, [open_file("deep/down/b.blend")]))]
    + [{**PATHS, "around": {"deep/x": 1}, "props": {"filepath": "$TMP/deep/b.blend", "relative_remap": False}, "after": [open_file("deep/b.blend")]}]
    + [{**YARD, **SHED, "props": {"filepath": "$TMP/b.blend", "copy": True}, "after": [["object.delete", {}], open_file("b.blend")]}],
    "op.wm.save_mainfile": [{**YARD, **SHED, "before": [["wm.save_as_mainfile", {"filepath": "$TMP/a.blend"}], *MOVED], "props": p, "after": [["object.delete", {}], open_file()]} for p in ({}, {"compress": True})]
    + [{**PATHS, "around": {"deep/x": 1}, "props": {"filepath": "$TMP/deep/b.blend", **p}, "after": [open_file("deep/b.blend")]} for p in ({}, {"relative_remap": True})]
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
    "op.file.make_paths_relative": [{**PATHS, "after": after} for after in ([], SAVED)],
    "op.file.make_paths_absolute": [{**PATHS, "after": after} for after in ([], SAVED)],
    "op.file.report_missing_files": [{**PATHS, "around": x} for x in ({}, FIND)],
    "op.file.find_missing_files": [{**PATHS, "around": FIND, "props": p, "after": after} for p in ({"directory": "$TMP/find/"}, {"directory": "$TMP/find/deep/"}, {"directory": "$TMP/find/", "find_all": True}, {"directory": "$TMP/none/"}) for after in ([], SAVED)],
    "op.file.pack_all": [{**PACKS, "around": OUTSIDE, "after": after} for after in ([], SAVED)] + [{**PACKS, "around": OUTSIDE, "before": PACKS["before"] + [["file.pack_all", {}]]}],
    "op.file.unpack_all": [{**PACKS, "around": THERE, "props": {"method": m}, "after": after} for m in ("USE_LOCAL", "WRITE_LOCAL", "USE_ORIGINAL", "WRITE_ORIGINAL", "KEEP") for after in ([], SAVED)]
    # Without a file the pixels of an image are packed again on saving here, where Blender loses them.
    + [{**PACKS, "around": THERE, "props": {"method": "REMOVE"}}],
    "op.file.unpack_item": [{**PACKS, "props": {"id_name": "Inside", "id_type": t, "method": m}} for t in (19785, 20307) for m in ("USE_LOCAL", "WRITE_ORIGINAL")],
    "op.file.autopack_toggle": [{**PACKS, "around": OUTSIDE, "after": after} for after in ([], SAVED, [["file.autopack_toggle", {}], *SAVED])],
    "op.file.pack_libraries": [{**OWN, "after": after} for after in ([], ALONE)],
    "op.file.unpack_libraries": [{**OWN, "before": OWN["before"] + [["file.pack_libraries", {}], ["remove", {"path": "$TMP/lib.blend"}]], "after": after} for after in ([], SAVED)] + [OWN],
    "op.wm.read_homefile": [{**YARD, **SHED, "props": p} for p in ({"use_factory_startup": True}, {"use_factory_startup": True, "use_empty": True})],
}
out = {"port": {"entry": "blend_check.main"}, "checks": [
    {"name": key.split(".", 1)[1], "driver": "./oracle.py:session", "feature": key, "tolerance": {"abs": 2e-6, "rel": 2e-6}, "case": {"fields": "./../objects/parity/fields.json"}, "cases": cases}
    for key, cases in checks.items()]}
with open(os.path.join(HERE, "parity.json"), "w") as f:
    f.write(json.dumps(out, separators=(",", ":")).replace('{"name"', '\n{"name"').replace('},{"scene"', '},\n  {"scene"') + "\n")
print(sum(len(c["cases"]) for c in out["checks"]), "cases")
