# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/bmesh/bmesh_py_api.cc.
"""This module provides access to blenders bmesh data structures."""
from _blood import call as _call

from . import types, utils, geometry, ops  # noqa: F401


def new(*, use_operators=True):
    """Return a new, empty BMesh."""
    if not isinstance(use_operators, bool) and use_operators not in (0, 1):
        raise ValueError("expected a bool or int (0/1), got %s" % type(use_operators).__name__)
    return types.BMesh._make(_call("bm.new"))


def from_edit_mesh(mesh, /):
    """Return a BMesh from this mesh, currently the mesh must already be in editmode."""
    if type(mesh).__name__ != "Mesh":
        raise TypeError("expected 'Mesh' type found '%s' instead" % type(mesh).__name__)
    if not mesh.is_editmode:
        raise ValueError("The mesh must be in editmode")
    n = _call("bm.edit", mesh)
    bm = types._edit.get(mesh._id)
    if bm is None or bm._id != n:
        bm = types._edit[mesh._id] = types.BMesh._make(n, mesh._id)
        active = mesh.uv_layers.active
        if active is not None:
            bm._active["l", "uv"] = active.name
    bm._stale()
    return bm


def update_edit_mesh(mesh, *, loop_triangles=True, destructive=True):
    """Update the mesh after changes to the BMesh in editmode, optionally recalculating n-gon tessellation."""
    if type(mesh).__name__ != "Mesh":
        raise TypeError("expected 'Mesh' type found '%s' instead" % type(mesh).__name__)
    if not mesh.is_editmode:
        raise ValueError("The mesh must be in editmode")
    mesh.name


def __dir__():
    return ["__doc__", "__loader__", "__name__", "__package__", "__spec__", "from_edit_mesh", "geometry", "new", "ops", "types", "update_edit_mesh", "utils"]
