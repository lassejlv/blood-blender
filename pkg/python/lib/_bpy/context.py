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
    return [b for o in objects_in_mode() for b in o.pose.bones if b.bone.select] if ob else None


@member
def visible_pose_bones():
    ob = pose_object()
    return [b for o in objects_in_mode() for b in o.pose.bones if not b.bone.hide] if ob else None


@member
def active_pose_bone():
    ob = call("scene.active")
    if ob is None or ob.type != "ARMATURE":
        return None
    b = ob.data.bones.active
    return ob.pose.bones.get(b.name) if b else None


@member
def active_bone():
    ob = call("scene.active")
    return ob.data.bones.active if ob is not None and ob.type == "ARMATURE" else None


@member
def active_operator():
    return None


#: What there is only in a window.
NOTHING = ("window", "screen", "area", "region", "space_data", "region_data", "gizmo_group", "region_popup", "asset", "active_file", "selected_files",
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
    """What a program without a window has instead of a window manager and preferences: Blender's
    defaults, and what scripts put there."""
    manager = None
    preferences = None
    workspace = None


def window_manager():
    if _Session.manager is None:
        _Session.manager = make(class_of(struct("WindowManager")), 0, "", {"name": "WinMan"})
    return _Session.manager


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
table["workspace"] = lambda: None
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
    call("scene.update")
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
        return False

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
        raise TypeError("temp_override() takes at most 0 positional arguments (%d given)" % len(args))
    p = struct("Context")
    for k, v in members.items():
        if k in ("window", "screen", "area", "region") and v is not None and not isinstance(v, bpy_struct):
            raise TypeError("Expected a %s, not a %s" % (k.capitalize(), type(v).__name__))
        del p
        p = None
    return ContextTempOverride(members)


def finish(cls):
    """Gives the class of the context its members that are not properties."""

    def lookup(self, name):
        for o in reversed(_overrides):
            if name in o:
                return o[name]
        f = members.get(name)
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
