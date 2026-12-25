# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_msgbus.cc.
"""`bpy.msgbus`: calls a function when a property changes."""
import types

module = types.ModuleType("bpy.msgbus")
_subscribers = []
_waiting = []


def _key(key):
    """What a subscription is about: a type or an object, and a property of it or any."""
    from .rna import bpy_struct, bpy_prop_array, bpy_prop_collection
    if isinstance(key, (bpy_prop_array, bpy_prop_collection)):
        return key._obj, key._prop.identifier
    if isinstance(key, bpy_struct):
        return key, None
    if isinstance(key, type) and getattr(key, "bl_rna", None) is not None:
        return key.bl_rna.identifier, None
    if isinstance(key, tuple):
        if len(key) != 2:
            raise ValueError("Expected a pair (type, property_id), got a tuple of length %d" % len(key))
        cls, name = key
        if not isinstance(cls, type) or getattr(cls, "bl_rna", None) is None:
            raise TypeError("subscribe_rna, missing bl_rna attribute from '%s' instance (may not be registered)" % type(cls).__name__)
        if not isinstance(name, str):
            raise ValueError("Expected the 2nd item in the tuple to be a string, not %s" % type(name).__name__)
        if cls.bl_rna.find(name) is None:
            raise TypeError("Property %s.%s not found" % (cls.bl_rna.identifier, name))
        return cls.bl_rna.identifier, name
    raise ValueError("Expected an a property or (type, property_id) pair, not %s" % type(key).__name__)


def subscribe_rna(*, key, owner, args, notify, options=set()):
    """Register a message bus subscription."""
    bad = set(options) - {"PERSISTENT"}
    if bad:
        raise ValueError("subscribe_rna: '%s' not found in ('PERSISTENT')" % bad.pop())
    where = _key(key)
    if not isinstance(args, tuple):
        raise TypeError("args must be a tuple, not %s" % type(args).__name__)
    if not callable(notify):
        raise TypeError("notify expects a callable, found %s" % type(notify).__name__)
    _subscribers.append((where, owner, args, notify))


def publish_rna(*, key):
    """Notify subscribers of changes to this property."""
    _tell(*_key(key))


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


def clear_by_owner(owner, /):
    """Clear all subscribers using this owner."""
    _subscribers[:] = [s for s in _subscribers if s[1] is not owner]


module.subscribe_rna, module.publish_rna, module.clear_by_owner = subscribe_rna, publish_rna, clear_by_owner
