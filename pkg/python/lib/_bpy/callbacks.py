# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_rna_callback.cc and the clipboard in bpy_rna_types_capi.cc.
"""Functions that scripts want called when an editor or the cursor is drawn. They are kept here in the order in which they
were added; without a window nothing draws, so nothing calls them yet."""
from .rna import prepared

SPACES = ("EMPTY", "VIEW_3D", "IMAGE_EDITOR", "NODE_EDITOR", "SEQUENCE_EDITOR", "CLIP_EDITOR", "DOPESHEET_EDITOR", "GRAPH_EDITOR", "NLA_EDITOR", "TEXT_EDITOR", "CONSOLE", "INFO", "TOPBAR",
          "STATUSBAR", "OUTLINER", "PROPERTIES", "FILE_BROWSER", "SPREADSHEET", "PREFERENCES", "PROJECT")
REGIONS = ("WINDOW", "HEADER", "CHANNELS", "TEMPORARY", "UI", "TOOLS", "TOOL_PROPS", "ASSET_SHELF", "ASSET_SHELF_HEADER", "PREVIEW", "HUD", "NAVIGATION_BAR", "EXECUTE", "FOOTER",
           "TOOL_HEADER", "XR", "SCRUBBING")
WHEN = ("POST_PIXEL", "POST_VIEW", "PRE_VIEW", "BACKDROP")


class PyCapsule:
    """What stands for a function that was added, to take it away again."""
    __slots__ = ("function", "args", "on", "region", "when")
    __module__ = "builtins"

    def __init__(self, *what):
        self.function, self.args, self.on, self.region, self.when = what

    def __repr__(self):
        return '<capsule object "RNA_HANDLE" at 0x%x>' % id(self)


#: What is drawn over editors, and what is drawn at the cursor.
drawing = []
cursors = []


def one(v, among):
    if v not in among:
        raise ValueError("enum identifier: '%s' not found in (%s)" % (v, ", ".join("'%s'" % x for x in among)))
    return v


def _checked(name, args, most):
    if len(args) < 2 and not args:
        raise ValueError("handler_add(handler): expected at least 2 args")
    if not callable(args[0]):
        raise TypeError("first argument isn't callable")
    if len(args) != most:
        raise TypeError("%s() takes exactly %d arguments (%d given)" % (name, most + 1, len(args) + 1))
    if not isinstance(args[1], tuple):
        raise TypeError("%s() argument 3 must be tuple, not %s" % (name, type(args[1]).__name__))


def _taken(among, args):
    if not args:
        raise ValueError("callback_remove(handler): expected at least 2 args")
    if args[0] not in among:
        raise ValueError("callback_remove(handler): null handler given, invalid or already removed")
    among.remove(args[0])


def draw_handler_add(cls, *args):
    """Add a function that is drawn over the editors of this type."""
    _checked("Space.draw_handler_add", args, 4)
    drawing.append(PyCapsule(args[0], args[1], cls.__name__, one(args[2], REGIONS), one(args[3], WHEN)))
    return drawing[-1]


def draw_handler_remove(cls, *args):
    """Remove a function that `draw_handler_add` added."""
    _taken(drawing, args)


def draw_cursor_add(cls, *args):
    """Add a function that is drawn at the cursor."""
    _checked("WindowManager.draw_cursor_add", args, 4)
    space = one(args[2], SPACES)
    cursors.append(PyCapsule(args[0], args[1], space, one(args[3], REGIONS), None))
    return cursors[-1]


def draw_cursor_remove(cls, *args):
    """Remove a function that `draw_cursor_add` added."""
    _taken(cursors, args)


class Clipboard:
    """`WindowManager.clipboard`. Without a window there is no clipboard to write to, as in Blender."""

    def __get__(self, obj, cls=None):
        return self if obj is None else ""

    def __set__(self, obj, value):
        if not isinstance(value, str):
            raise TypeError("bad argument type for built-in operation")


def _space(cls):
    type.__setattr__(cls, "draw_handler_add", classmethod(draw_handler_add))
    type.__setattr__(cls, "draw_handler_remove", classmethod(draw_handler_remove))


def _manager(cls, before=prepared["WindowManager"]):
    before(cls)
    type.__setattr__(cls, "clipboard", Clipboard())
    type.__setattr__(cls, "draw_cursor_add", classmethod(draw_cursor_add))
    type.__setattr__(cls, "draw_cursor_remove", classmethod(draw_cursor_remove))


prepared["Space"] = _space
prepared["WindowManager"] = _manager
