# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_rna_gizmo.cc.
"""What a gizmo reads and changes: functions that a script gives it."""


def _target(gizmo, name, needed=True):
    if not isinstance(name, str):
        raise TypeError("expected a string (got %s)" % type(name).__name__)
    targets = gizmo._data.setdefault("_targets", {})
    if needed and name not in targets:
        raise ValueError("Gizmo target property '%s.%s' has not been initialized, Call \"target_set_prop\" first!" % (type(gizmo).__name__, name))
    return targets


def set_handler(self, target, get, set, range=None):
    """Assigns callbacks to a gizmos property."""
    for name, f in (("get", get), ("set", set), ("range", range)):
        if not callable(f) and not (name == "range" and f is None):
            raise ValueError("Argument '%s' not callable" % name)
    _target(self, target, False)[target] = get, set, range


def get_value(self, target, /):
    """Get the value of this target property."""
    v = _target(self, target)[target][0]()
    return tuple(v) if hasattr(v, "__len__") else float(v)


def set_value(self, target, value, /):
    """Set the value of this target property."""
    _target(self, target)[target][1](value)


def get_range(self, target, /):
    """Get the range for this target property."""
    f = _target(self, target)[target][2]
    if f is None:
        return 0.0, 0.0
    r = f()
    if not isinstance(r, tuple):
        raise TypeError("Expected a tuple, not %s" % type(r).__name__)
    if len(r) != 2:
        raise TypeError("Expected a tuple of size 2, not %d" % len(r))
    return r
