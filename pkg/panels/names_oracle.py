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


def rig():
    """An armature in pose mode, a mesh whose vertex groups follow its bones and a constraint on one."""
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.object.armature_add(location=(0, 0, 0))
    ob = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT")
    bones = ob.data.edit_bones
    for name, parent in (("hand.L", "Bone"), ("hand.R", "Bone"), ("tip", "hand.L")):
        b = bones.new(name)
        b.head, b.tail = (0, 0, 1), (0, 0, 2)
        b.parent = bones[parent]
    bpy.ops.object.mode_set(mode="POSE")
    cube = bpy.data.objects["Cube"]
    cube.modifiers.new("Armature", "ARMATURE").object = ob
    for name in ("Bone", "hand.L", "other"):
        cube.vertex_groups.new(name=name)
    con = ob.pose.bones["tip"].constraints.new("COPY_LOCATION")
    con.target, con.subtarget = ob, "hand.R"
    for b in ob.pose.bones:
        b.select = b.name.startswith("hand")
    ob.data.bones.active = ob.data.bones["Bone"]


def bones():
    ob = bpy.context.object
    if ob is None or ob.type != "ARMATURE":
        return []
    return [*(f"bone {b.name} in {b.parent.name if b.parent else '-'}" for b in ob.data.bones), *(f"group {g.name}" for g in bpy.data.objects["Cube"].vertex_groups),
            f"subtarget {next(c for b in ob.pose.bones for c in b.constraints).subtarget}"]


def listing():
    out = [f"{store} {name}" for store in LISTS for name in sorted(x.name for x in getattr(bpy.data, store) if x.name != "Dots Stroke")]
    return [*out, *bones(), *(f"marker {m.name}" for m in bpy.context.scene.timeline_markers)]


def names(case, writer):
    furnish()
    if case.get("rig"):
        rig()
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
