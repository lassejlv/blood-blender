# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy.cc.
"""What Blender's own Python files build `bpy` on."""
import sys as _sys

from . import rna as _rna
from .rna import bpy_struct


class _Types(type(_sys)):
    """`bpy.types`: the classes, made when they are asked for."""

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        from . import ops, schema
        # Blender's own operators are not among the types: only those that scripts register.
        if name in ops.registered:
            return ops.registered[name]
        s = None if "_OT_" in name or not schema.has(name) else schema.struct(name)
        if s is None:
            raise AttributeError("'module' object has no attribute '%s'" % name)
        return _rna.class_of(s)

    def __dir__(self):
        from . import ops, schema
        return sorted(set(list(object.__dir__(self)) + [n for n in schema.names() if "_OT_" not in n] + ops.struct_names()))


for _n in ("Property", "Struct", "Function", "EnumPropertyItem"):
    _c = getattr(_rna.schema, _n)
    _c.__bases__ = (bpy_struct,)
    _c.__new__ = staticmethod(lambda cls, *args: object.__new__(cls))
    # They hold their values themselves, and are compared as objects.
    for _m in ("__eq__", "__ne__", "__setattr__", "__str__"):
        setattr(_c, _m, getattr(object, _m))
    setattr(_c, "bl_rna", _rna.schema.struct(_n))
for _n, _c in _rna.schema.CLASSES.items():
    _c.bl_rna = _rna.schema.struct(_rna.schema.KINDS[_n])
    _c.__qualname__ = _c.__name__

_Types.__name__ = "module"
types = _Types("bpy.types", "Access to internal Blender types")
types.bpy_struct = bpy_struct
types.bpy_struct_meta_idprop = _rna.bpy_struct_meta_idprop
types.bpy_prop = _rna.Slot
types.bpy_prop_array = _rna.bpy_prop_array
types.bpy_prop_collection = _rna.bpy_prop_collection
types.bpy_prop_collection_idprop = _rna.bpy_prop_collection_idprop
types.bpy_func = _rna.BoundFunction
for _n, _c in list(_rna.schema.CLASSES.items()):
    setattr(types, _rna.schema.KINDS[_n], _c)
types.Property, types.Struct, types.Function, types.EnumPropertyItem = _rna.schema.Property, _rna.schema.Struct, _rna.schema.Function, _rna.schema.EnumPropertyItem
for _c in (_rna.bpy_prop_array, _rna.bpy_prop_collection, _rna.bpy_prop_collection_idprop):
    _c.__module__ = "bpy_types"

_sys.modules["bpy.types"] = types

from . import idprop  # noqa: E402
from . import properties as props  # noqa: E402
from . import data as _data, kept as _kept, context as _context, mesh as _mesh, objects as _objects, nodes as _nodes, images as _images, keymaps as _keymaps, keys as _keys, animation as _animation, bones as _bones, keying as _keying, drivers as _drivers, callbacks as _callbacks  # noqa: E402,F401
from . import ops, app as _app, msgbus as _msgbus, units as _units, previews as _utils_previews  # noqa: E402
_utils_units = _units.module
from .register import (  # noqa: E402,F401
    register_class, unregister_class, resource_path, script_paths, user_resource, blend_paths, flip_name,
    escape_identifier, unescape_identifier, context_members, _bl_owner_id_get, _bl_owner_id_set, _wm_capabilities,
    system_resource, _driver_secure_code_test, _ghost_backend, register_cli_command, unregister_cli_command,
    finish_operator as _finish_operator,
)

from .gizmos import (  # noqa: E402,F401
    set_handler as _rna_gizmo_target_set_handler, get_value as _rna_gizmo_target_get_value,
    set_value as _rna_gizmo_target_set_value, get_range as _rna_gizmo_target_get_range,
)

# The classes with methods that Blender's Python files add.
import _bpy_types as _external  # noqa: E402

for _n, _c in list(vars(_external).items()):
    if isinstance(_c, type) and issubclass(_c, bpy_struct) and not _n.startswith("_") and _c.__module__ == _external.__name__:
        _rna.external[_n] = _c
        if _n not in _rna.classes and _rna.schema.has(_n):
            _s = _rna.schema.struct(_n)
            _rna.class_of(_s)

_finish_operator()
_bones.finish()
_context.start()
app = _app.module
msgbus = _msgbus.module
props = props.module
data = _data.root
context = _context.root

for _n, _m in (("app", app), ("app.handlers", app.handlers), ("app.translations", app.translations), ("props", props), ("msgbus", msgbus), ("utils.units", _utils_units)):
    _sys.modules["bpy." + _n] = _m
