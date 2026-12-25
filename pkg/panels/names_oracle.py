# SPDX-License-Identifier: GPL-3.0-or-later
"""Batch Rename and Purge Unused Data on a scene with one data-block of every kind."""
import types

import bpy
import items

KINDS = [("MESH", "meshes", "wall mesh 01"), ("CURVE", "curves", "Path 2"), ("META", "metaballs", "Ball"), ("VOLUME", "volumes", "Smoke"),
         ("GREASEPENCIL", "grease_pencils", "ink"), ("ARMATURE", "armatures", "Rig"), ("LATTICE", "lattices", "Cage"),
         ("LIGHT_PROBE", "lightprobes", "Probe"), ("SPEAKER", "speakers", "Horn")]
LISTS = ["scenes", "collections", "objects", "materials", "actions", "worlds", "lights", "cameras", *(k[1] for k in KINDS)]
STEP = {"name": "", "type": "REPLACE", "set_name": "", "set_method": "SUFFIX", "strip_chars": set(), "strip_part": set(), "replace_src": "", "replace_dst": "",
        "replace_match_case": False, "use_replace_regex_src": False, "use_replace_regex_dst": False, "case_method": "UPPER"}


def furnish():
    """The scene is the one that verify_names.blood sets up."""
    bpy.ops.wm.read_factory_settings(use_empty=False)
    scene = bpy.context.scene
    home = bpy.data.collections["Collection"]
    for kind, store, name in KINDS:
        new = getattr(bpy.data, store).new
        data = new(name, type="CURVE") if kind == "CURVE" else new(name, type="SPHERE") if kind == "LIGHT_PROBE" else new(name)
        ob = bpy.data.objects.new("ob " + name, data)
        home.objects.link(ob)
        ob.select_set(True)
    shelf = bpy.data.collections.new("Props_01")
    instance = bpy.data.objects.new("--inst--", None)
    home.objects.link(instance)
    instance.instance_type = "COLLECTION"
    instance.instance_collection = shelf
    instance.select_set(True)
    for name in ("Light", "Camera"):
        bpy.data.objects[name].select_set(True)
    bpy.data.objects["Cube"].animation_data_create().action = bpy.data.actions.new("walk cycle")
    scene.timeline_markers.new("start 1", frame=1).select = True
    scene.timeline_markers.new("end 2", frame=9).select = False
    spare = bpy.data.meshes.new("spare")
    spare.materials.append(bpy.data.materials.new("spare paint"))
    bpy.data.materials.new("kept").use_fake_user = True


def listing():
    out = [f"{store} {name}" for store in LISTS for name in sorted(x.name for x in getattr(bpy.data, store) if x.name != "Dots Stroke")]
    return [*out, *(f"marker {m.name}" for m in bpy.context.scene.timeline_markers)]


def names(case, writer):
    furnish()
    before = listing()
    props = dict(case.get("props", {}))
    if case["feature"] == "op.outliner.orphans_purge":
        result = bpy.ops.outliner.orphans_purge(**props)
    else:
        # The operator only runs from its dialog, which is what fills in _data. This is its own code, without the dialog.
        cls = bpy.types.WM_OT_batch_rename
        step = lambda a: types.SimpleNamespace(**{**STEP, **a})
        self = types.SimpleNamespace(data_type=props.get("data_type", "OBJECT"), data_source=props.get("data_source", "SELECT"),
                                     actions=[step(a) for a in props["actions"]], report=lambda *_: None,
                                     _apply_actions=cls._apply_actions, _data_from_context=cls._data_from_context)
        cls._data_update(self, bpy.context)
        result = cls.execute(self, bpy.context)
    if result != {"FINISHED"}:
        raise RuntimeError(result)
    after = listing()
    return {"changed": before != after, "out": {"names": items.text(after)}}
