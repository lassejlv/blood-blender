# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_msgbus.cc.
"""`bpy.msgbus`: calls a function when a property changes."""
import types

from .native import one, takes

module = types.ModuleType("bpy.msgbus")
_subscribers = []
_waiting = []


def _key(key, name):
    """What a subscription is about: a type or an object, and a property of it or any. Anything else is about nothing."""
    from .rna import bpy_struct, bpy_prop_array, bpy_prop_collection
    if isinstance(key, (bpy_prop_array, bpy_prop_collection)):
        return key._obj, key._prop.identifier
    if isinstance(key, bpy_struct):
        return key, None
    if hasattr(key, "_obj") and hasattr(key, "_prop"):
        return key._obj, key._prop.identifier
    if isinstance(key, type):
        return _kind(key, name), None
    if type(key) is tuple:
        if len(key) != 2:
            raise ValueError("%s: Expected a pair (type, property_id)" % name)
        kind = _kind(key[0], name)
        if type(key[1]) is not str:
            raise TypeError("%s: expected property to be a string" % name)
        if key[0].bl_rna.find(key[1]) is None:
            raise TypeError("%s: struct %s does not contain property %s" % (name, kind, key[1]))
        return kind, key[1]
    return "", None


def _kind(cls, name):
    s = getattr(cls, "bl_rna", None)
    if s is None:
        raise RuntimeError("%s, missing bl_rna attribute from '%s' instance (may not be registered)" % (name, type(cls).__name__))
    return s.identifier


def subscribe_rna(*args, **kw):
    """Register a message bus subscription."""
    if args:
        raise TypeError("subscribe_rna: only keyword arguments are supported")
    _subscribe(**kw)


@takes("subscribe_rna", "key owner args notify", "options", {"args": "tuple", "options": "set"})
def _subscribe(key, owner, args, notify, options=frozenset()):
    import types as t
    for o in options:
        if o != "PERSISTENT":
            raise ValueError("subscribe_rna: '%s' not found in ('PERSISTENT')" % o)
    where = _key(key, "subscribe_rna")
    if not isinstance(notify, t.FunctionType):
        raise TypeError("notify expects a function, found %s" % type(notify).__name__)
    _subscribers.append((where, owner, args, notify, "PERSISTENT" in options))


def publish_rna(*args, **kw):
    """Notify subscribers of changes to this property."""
    if args:
        raise TypeError("publish_rna: only keyword arguments are supported")
    _publish(**kw)


@takes("publish_rna", "key")
def _publish(key):
    _tell(*_key(key, "publish_rna"))


def _tell(obj, name):
    from .rna import bpy_struct
    kind = obj if isinstance(obj, str) else obj.bl_rna.identifier
    for s in _subscribers:
        (what, prop) = s[0]
        same = what == obj if isinstance(what, bpy_struct) and isinstance(obj, bpy_struct) else what == kind and isinstance(what, str)
        if same and (prop is None or name is None or prop == name) and s not in _waiting:
            _waiting.append(s)


def deliver():
    """Calls the functions that wait. The program does this between two events, as Blender does."""
    while _waiting:
        s = _waiting.pop(0)
        if s in _subscribers:
            try:
                s[3](*s[2])
            except Exception:
                import traceback
                traceback.print_exc()


@one("msgbus.clear_by_owner")
def clear_by_owner(owner, /):
    """Clear all subscribers using this owner."""
    _subscribers[:] = [s for s in _subscribers if s[1] is not owner]


module.subscribe_rna, module.publish_rna, module.clear_by_owner = subscribe_rna, publish_rna, clear_by_owner
