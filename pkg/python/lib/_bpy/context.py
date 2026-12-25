# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_rna_context.cc and the parts of
# source/blender/blenkernel/intern/context.cc and editors/screen/screen_context.cc that work
# without a window.
"""`bpy.context`: where a script works."""
from _blood import call

from . import data as _data
from .objects import current_layer, depsgraph
from .rna import BoundFunction, Method, Slot, bpy_struct, class_of, function, getter, make, struct

_overrides = []
members = {}


def member(f):
    members[f.__name__] = f
    return f


def shown(test):
    return [o for o, selected, visible, selectable in call("scene.visibility") if test(selected, visible, selectable)]


@member
def active_object():
    return call("scene.active")


@member
def object():
    return call("scene.active")


@member
def visible_objects():
    return shown(lambda s, v, k: v)


@member
def selectable_objects():
    return shown(lambda s, v, k: k)


@member
def selected_objects():
    return shown(lambda s, v, k: s)


@member
def selected_editable_objects():
    return [o for o in selected_objects() if o.library is None]


@member
def editable_objects():
    return [o for o in visible_objects() if o.library is None]


@member
def objects_in_mode():
    ob = call("scene.active")
    if ob is None or ob.mode == "OBJECT":
        return []
    return [o for o in visible_objects() if o.mode == ob.mode and o.type == ob.type]


@member
def objects_in_mode_unique_data():
    seen, out = set(), []
    for o in objects_in_mode():
        if o.data not in seen:
            seen.add(o.data)
            out.append(o)
    return out


def _editing(kind, mode="EDIT"):
    ob = call("scene.active")
    return ob if ob is not None and ob.type == kind and ob.mode == mode else None


@member
def edit_object():
    ob = call("scene.active")
    return ob if ob is not None and ob.mode == "EDIT" else None


@member
def sculpt_object():
    return _editing("MESH", "SCULPT")


@member
def vertex_paint_object():
    return _editing("MESH", "VERTEX_PAINT")


@member
def weight_paint_object():
    return _editing("MESH", "WEIGHT_PAINT")


@member
def image_paint_object():
    return _editing("MESH", "TEXTURE_PAINT")


@member
def particle_edit_object():
    return _editing("MESH", "PARTICLE_EDIT")


@member
def pose_object():
    return _editing("ARMATURE", "POSE")


@member
def selected_pose_bones():
    ob = pose_object()
    return [b for o in objects_in_mode() for b in o.pose.bones if b.select] if ob else None


@member
def visible_pose_bones():
    ob = pose_object()
    return [b for o in objects_in_mode() for b in o.pose.bones if not b.bone.hide] if ob else None


@member
def active_pose_bone():
    ob = call("scene.active")
    if ob is None or ob.type != "ARMATURE" or ob.mode == "EDIT":
        return None
    b = ob.data.bones.active
    return ob.pose.bones.get(b.name) if b else None


@member
def active_bone():
    ob = call("scene.active")
    if ob is None or ob.type != "ARMATURE":
        return None
    return ob.data.edit_bones.active if ob.mode == "EDIT" else ob.data.bones.active


def _edit_bones(test):
    """The bones of every armature in edit mode, each data-block once."""
    if _editing("ARMATURE") is None:
        return None
    return [b for o in objects_in_mode_unique_data() for b in o.data.edit_bones if test(b)]


@member
def visible_bones():
    return _edit_bones(lambda b: not b.hide)


@member
def editable_bones():
    # EBONE_EDITABLE asks for a selected bone too.
    return _edit_bones(lambda b: not b.hide and b.select and not b.lock)


@member
def selected_bones():
    return _edit_bones(lambda b: not b.hide and b.select)


@member
def selected_editable_bones():
    return _edit_bones(lambda b: not b.hide and b.select and not b.lock)


@member
def selected_pose_bones_from_active_object():
    ob = pose_object()
    return [b for b in ob.pose.bones if b.select and not b.hide] if ob else None


@member
def markers():
    return list(scene().timeline_markers)


@member
def selected_markers():
    return [m for m in scene().timeline_markers if m.select]


@member
def asset_library_reference():
    space = workspace()
    return None if space is None else make(class_of(struct("AssetLibraryReference")), 0, space._path + ".asset_library_reference", {})


@member
def active_operator():
    return None


#: What there is only in an editor.
NOTHING = ("active_annotation_layer", "active_editable_fcurve", "active_nla_strip", "active_nla_track", "annotation_data", "annotation_data_owner",
           "editable_fcurves", "grease_pencil", "selected_editable_fcurves", "selected_editable_keyframes", "selected_editable_strips", "selected_movieclip_tracks",
           "selected_nla_strips", "selected_strips", "selected_visible_fcurves", "strips", "visible_fcurves", "area", "region", "space_data", "region_data", "gizmo_group", "region_popup", "asset", "active_file", "selected_files",
           "ui_list", "property", "button_pointer", "button_operator", "active_action", "active_strip", "active_sequence_strip", "sequencer_scene",
           "selected_visible_actions", "selected_editable_actions")

root = None


def _set(name):
    def read(self):
        if _overrides:
            for o in reversed(_overrides):
                if name in o:
                    return o[name]
        return table[name]()
    getter("Context." + name)(read)


class _Session:
    """What a program without a window has instead of preferences: Blender's defaults, and what scripts put there."""
    preferences = None


def window_manager():
    from . import kept
    kept.ready()
    return next(iter(kept.lists["window_managers"].values()))


def window():
    windows = window_manager().windows
    return windows[0] if len(windows) else None


def screen():
    w = window()
    return None if w is None else w.screen


def workspace():
    w = window()
    return None if w is None else w.workspace


def preferences():
    if _Session.preferences is None:
        _Session.preferences = make(class_of(struct("Preferences")), 0, "", {})
    return _Session.preferences


def scene():
    return call("scene.current")


table = {
    "scene": scene, "view_layer": current_layer, "blend_data": lambda: _data.root, "window_manager": window_manager, "preferences": preferences,
    "tool_settings": lambda: scene().tool_settings, "collection": lambda: collection(), "layer_collection": lambda: current_layer().active_layer_collection,
    "mode": lambda: mode(), "engine": lambda: scene().render.engine,
}
for _n in NOTHING:
    table[_n] = lambda: None
table["workspace"], table["window"], table["screen"] = workspace, window, screen
for _p in struct("Context").load().values():
    if _p.identifier in table:
        _set(_p.identifier)


def collection():
    return current_layer().active_layer_collection.collection


def mode():
    ob = call("scene.active")
    if ob is None or ob.mode == "OBJECT":
        return "OBJECT"
    if ob.mode == "EDIT":
        return {"MESH": "EDIT_MESH", "CURVE": "EDIT_CURVE", "SURFACE": "EDIT_SURFACE", "FONT": "EDIT_TEXT", "ARMATURE": "EDIT_ARMATURE", "META": "EDIT_METABALL",
                "LATTICE": "EDIT_LATTICE", "CURVES": "EDIT_CURVES", "GREASEPENCIL": "EDIT_GREASE_PENCIL", "POINTCLOUD": "EDIT_POINTCLOUD"}[ob.type]
    return {"POSE": "POSE", "SCULPT": "SCULPT", "WEIGHT_PAINT": "PAINT_WEIGHT", "VERTEX_PAINT": "PAINT_VERTEX", "TEXTURE_PAINT": "PAINT_TEXTURE",
            "PARTICLE_EDIT": "PARTICLE"}.get(ob.mode, ob.mode)


@function("Context.evaluated_depsgraph_get")
def evaluated_depsgraph_get(self):
    from .drivers import update
    update()
    return depsgraph()


class ContextTempOverride:
    """What `context.temp_override(..)` answers: other members while it is entered."""

    def __init__(self, members):
        self._members = members

    def __enter__(self):
        _overrides.append(self._members)
        self._was = None
        if "scene" in self._members and self._members["scene"] is not None:
            self._was = call("scene.current")
            call("scene.set_current", self._members["scene"])
        self._selection = None
        if "active_object" in self._members or "object" in self._members or "selected_objects" in self._members:
            self._selection = call("scene.active"), selected_real()
            active = self._members.get("active_object", self._members.get("object", self._selection[0]))
            call("scene.set_active", active)
            if "selected_objects" in self._members or "selected_editable_objects" in self._members:
                select(self._members.get("selected_objects") or self._members.get("selected_editable_objects") or [])
        return self

    def __exit__(self, *args):
        _overrides.remove(self._members)
        if self._selection is not None:
            active, chosen = self._selection
            if active is None or call("doc.has", active):
                call("scene.set_active", active)
            select([o for o in chosen if call("doc.has", o)])
        if self._was is not None and call("doc.has", self._was):
            call("scene.set_current", self._was)

    def logging_set(self, enable, /, *, proxy=False):
        pass


def selected_real():
    return [o for o, s, _, _ in call("scene.visibility") if s]


def select(objects):
    for o in selected_real():
        call("scene.select", False, o)
    for o in objects:
        call("scene.select", True, o)


def temp_override(self, *args, **members):
    """Temporarily override members in the context."""
    if args:
        raise TypeError("temp_override() takes no positional arguments")
    for k, v in members.items():
        if k in ("window", "screen", "area", "region") and v is not None and not isinstance(v, bpy_struct):
            raise TypeError('Expected a "bpy.types.%s" not a "%s"' % (k.capitalize(), type(v).__name__))
    return ContextTempOverride(members)


def finish(cls):
    """Gives the class of the context its members that are not properties."""

    def lookup(self, name):
        f = members.get(name)
        # Blender lets a script override only what it knows.
        for o in reversed(_overrides if f is not None or name in NOTHING else ()):
            if name in o:
                return o[name]
        if f is None:
            if name in NOTHING:
                return None
            raise AttributeError("'Context' object has no attribute '%s'" % name)
        return f()
    type.__setattr__(cls, "__getattr__", lookup)
    type.__setattr__(cls, "temp_override", temp_override)
    type.__setattr__(cls, "__dir__", lambda self: sorted(set(dir(type(self))) | set(members) | set(NOTHING)))

    def assign(self, name, value):
        if name in members or name in NOTHING:
            raise AttributeError('bpy_struct: Context property "%s" is read-only' % name)
        bpy_struct.__setattr__(self, name, value)
    type.__setattr__(cls, "__setattr__", assign)


def start():
    global root
    cls = class_of(struct("Context"))
    finish(cls)
    root = make(cls, 0, "", {})


BoundFunction, Method, Slot  # noqa: B018
