# SPDX-License-Identifier: GPL-3.0-or-later
# Ports the registering of classes in source/blender/python/intern/bpy_rna.cc, and
# bpy_rna_operator.cc, bpy_operator_wrap.cc and bpy.cc.
"""Classes that scripts register, and the small functions of `_bpy`."""
import os
import sys

from . import ops, schema
from .native import one, one_of, takes
from .rna import Method, PropertyDeferred, Slot, bpy_struct, class_of, function, getter, make, struct

#: What can be registered: the identifier that finds it, and whether it has to be there.
KINDS = ("Operator", "Panel", "Menu", "Header", "UIList", "PropertyGroup", "AddonPreferences", "NodeTree", "Node", "NodeSocket", "NodeTreeInterfaceSocket", "RenderEngine",
         "KeyingSetInfo", "Gizmo", "GizmoGroup", "AssetShelf", "FileHandler", "USDHook", "Macro", "WorkSpaceTool")
#: Registered classes by kind and identifier.
found = {}


def kind_of(cls):
    s = getattr(cls, "bl_rna", None)
    for a in (s.ancestors() if s is not None else ()):
        if a.identifier in KINDS:
            return a.identifier
    return None


def registrable(cls, prefix):
    if not isinstance(cls, type):
        raise ValueError("%s expected a class argument, not '%s'" % (prefix, type(cls).__name__))


def deferred(cls):
    """The properties that a class names in its annotations, those of its bases first."""
    out = {}
    for c in reversed(cls.__mro__):
        if "bl_rna" in c.__dict__ and c is not cls:
            continue
        notes = c.__dict__.get("__annotations__")
        if not notes:
            continue
        for k, v in notes.items():
            # Text, when the file starts with `from __future__ import annotations`.
            if isinstance(v, str):
                try:
                    v = eval(v, vars(sys.modules[c.__module__]) if c.__module__ in sys.modules else {}, dict(vars(c)))
                except Exception:
                    continue
            if isinstance(v, PropertyDeferred):
                out[k] = v
    return out


def fail(cls, kind, text):
    return RuntimeError("Error: Registering %s class: '%s', %s\n" % (kind.lower(), cls.__name__, text))


def check_operator(cls, kind="operator"):
    idname = cls.__dict__.get("bl_idname", getattr(cls, "bl_idname", None))
    if not isinstance(idname, str):
        raise AttributeError("expected %s, %s class to have an \"bl_idname\" attribute" % ("Operator", cls.__name__))
    if "_OT_" in idname:
        idname = ops.lower(idname)
    if "." not in idname:
        raise fail(cls, kind, "bl_idname '%s' must contain 1 '.' character" % idname)
    if idname.count(".") != 1:
        raise fail(cls, kind, "bl_idname '%s' must contain 1 '.' character" % idname)
    for i, c in enumerate(idname):
        if not (c.islower() or c.isdigit() or c in "._") or not c.isascii():
            raise fail(cls, kind, "bl_idname '%s' at position %d, is invalid" % (idname, i))
    if getattr(cls, "bl_label", None) is None:
        raise AttributeError("expected %s, %s class to have an \"bl_label\" attribute" % ("Operator", cls.__name__))
    return idname


def lift(cls):
    """Settings such as `bl_space_type` that a class has from a mix-in after the type of Blender: there they count,
    here the properties of the type would hide them."""
    lifted = []
    for name in dir(cls):
        if not name.startswith("bl_") or name.startswith("bl_rna") or name in cls.__dict__:
            continue
        for c in cls.__mro__:
            v = c.__dict__.get(name, Slot)
            if v is not Slot and not isinstance(v, (Slot, Method)):
                type.__setattr__(cls, name, v)
                lifted.append(name)
                break
    type.__setattr__(cls, "_lifted", lifted)


@one("register_class")
def register_class(cls, /):
    """Register a subclass of a Blender type."""
    registrable(cls, "register_class(...):")
    if "bl_rna" in cls.__dict__:
        raise ValueError("register_class(...): already registered as a subclass '%s'" % cls.__name__)
    kind = kind_of(cls)
    if not issubclass(cls, bpy_struct) or kind is None:
        s = getattr(cls, "bl_rna", None)
        if s is None:
            raise ValueError("register_class(...):, missing bl_rna attribute from '%s' instance (may not be registered)" % "type")
        raise ValueError("register_class(...): expected a subclass of a registerable RNA type (%s does not support registration)" % s.identifier)
    for b in cls.__mro__[1:]:
        if "bl_rna" in b.__dict__ and b.__dict__["bl_rna"] in schema.structs.values() and getattr(b, "_registered", False) and "_registered" in b.__dict__:
            raise ValueError("register_class(...): %s's parent class %s is already registered, this is not allowed" % (cls.__name__, b.__name__))
    base = cls.bl_rna
    lift(cls)
    if kind in ("Operator", "Macro"):
        idname = check_operator(cls)
        key = identifier = ops.upper(idname)
        label, text = cls.bl_label, getattr(cls, "bl_description", None) or (cls.__doc__ or "").strip()
        if identifier in ops.registered:
            unregister_class(ops.registered[identifier])
    else:
        key = cls.__dict__.get("bl_idname") or getattr(cls, "bl_idname", None) or cls.__name__
        if not isinstance(key, str):
            key = cls.__name__
        identifier = key if kind not in ("PropertyGroup",) else cls.__name__
        label, text = getattr(cls, "bl_label", None) or identifier, getattr(cls, "bl_description", None) or cls.__doc__ or ""
        needs = {"Panel": ("bl_space_type", "bl_region_type"), "Menu": ("draw",), "Header": ("bl_space_type",)}.get(kind, ())
        for n in needs:
            if getattr(cls, n, None) is None:
                raise AttributeError("expected %s, %s class to have an \"%s\" attribute" % (kind, cls.__name__, n))
        old = found.get((kind, key))
        if old is not None:
            unregister_class(old)
    s = schema.define(identifier, base.identifier, *((identifier, "") if kind in ("Operator", "Macro") else (label, text)))
    s.py_class = cls
    type.__setattr__(cls, "bl_rna", s)
    type.__setattr__(cls, "_registered", True)
    from .properties import define_on
    try:
        for name, d in deferred(cls).items():
            define_on(cls, name, d)
    except Exception:
        type.__delattr__(cls, "bl_rna")
        type.__delattr__(cls, "_registered")
        schema.forget(identifier)
        raise
    if kind in ("Operator", "Macro"):
        # What an operator is called with has a type of its own, so that the class only lists what every operator has.
        of = schema.Struct(identifier, {"n": label, "d": text, "b": "OperatorProperties", "p": []})
        s.translation_context = "Operator"
        of.translation_context = getattr(cls, "bl_translation_context", None) if isinstance(getattr(cls, "bl_translation_context", None), str) else "Operator"
        for name in list(s.own):
            of.add(s.own.pop(name))
            type.__delattr__(cls, name)
        type.__setattr__(cls, "_given", of)
        type.__setattr__(cls, "bl_idname", identifier)
        type.__setattr__(cls, "_call", classmethod(call_macro if kind == "Macro" else call_operator))
        type.__setattr__(cls, "_can", classmethod(can_run))
        ops.registered[identifier] = cls
    else:
        found[kind, key] = cls
        type.__setattr__(cls, "_key", (kind, key))
        if kind == "Panel":
            type.__setattr__(cls, "bl_idname", key)
    if hasattr(cls, "register"):
        cls.register()


@one("unregister_class")
def unregister_class(cls, /):
    """Unload the Python class from blender."""
    registrable(cls, "unregister_class(...):")
    if "_registered" not in cls.__dict__:
        s = cls.__dict__.get("bl_rna")
        if s is not None:
            raise ValueError("unregister_class(...): can't unregister a built-in class '%s'" % cls.__name__)
        raise RuntimeError("unregister_class(...):, missing bl_rna attribute from '%s' instance (may not be registered)" % type(cls).__name__)
    if hasattr(cls, "unregister"):
        cls.unregister()
    s = cls.__dict__["bl_rna"]
    for name in s.own:
        if name in cls.__dict__:
            type.__delattr__(cls, name)
    if s.identifier in ops.registered:
        del ops.registered[s.identifier]
        type.__delattr__(cls, "_call")
        type.__delattr__(cls, "_can")
        type.__delattr__(cls, "_given")
    elif "_key" in cls.__dict__:
        found.pop(cls._key, None)
        type.__delattr__(cls, "_key")
    schema.forget(s.identifier)
    for name in cls.__dict__["_lifted"]:
        if name in cls.__dict__:
            type.__delattr__(cls, name)
    type.__delattr__(cls, "_lifted")
    type.__delattr__(cls, "bl_rna")
    type.__delattr__(cls, "_registered")


# Operators written in Python

_poll_message = [None]


def can_run(cls, where):
    """Whether the operator can run, and why not."""
    from .context import root
    _poll_message[0] = None
    poll = getattr(cls, "poll", None)
    if poll is None or not hasattr(poll, "__func__") and not callable(poll):
        return True, None
    try:
        ok = poll(root)
    except NotImplementedError:
        return True, None
    return bool(ok), _poll_message[0]


class Reports(list):
    pass


def new_operator(cls, kw):
    from .ops import PREFIX
    own = {k: v for k, v in kw.items()}
    self = object.__new__(cls)
    self._id, self._path = 0, ""
    given = {}
    self._data = {"properties": given, "reports": Reports()}
    props = self.properties
    from .rna import checked
    for k, v in own.items():
        p = cls._given.own.get(k)
        if p is None:
            raise TypeError('%s: keyword "%s" unrecognized' % (PREFIX, k))
        if p.type == "COLLECTION":
            for x in v:
                if "name" not in x:
                    raise TypeError('%s %s.%s error converting a member of a collection from a dicts into an RNA collection, failed with: TypeError: '
                                    'Converting a Python list to an RNA collection: keyword "name" missing' % (PREFIX, cls._given.identifier, k))
            given[k] = [dict(x) for x in v]
        elif p.type == "POINTER" and not p.fixed_type.is_id:
            given[k] = dict(v)
        elif hasattr(p, "items_from"):
            from .properties import assign
            assign(props, p, v, PREFIX)
        else:
            v = checked(v, p, PREFIX, cls._given)
            if p.type == "FLOAT":
                from mathutils._base import single
                v = single(v) if p.is_array else single([v])[0]
            given[k] = v
    init = cls.__init__
    if init is not bpy_struct.__init__:
        init(self)
    return self


def report(self, type, message):
    """Report"""
    if not isinstance(type, set):
        raise TypeError("Operator.report(): error with argument 1, \"type\" -  Function.type expected a set, not a %s" % type.__class__.__name__)
    known = {i.identifier for i in struct("Operator").functions["report"].parameters["type"].enum_items} if "report" in struct("Operator").own_functions else set()
    for t in type:
        if known and t not in known:
            raise TypeError("Operator.report(): error with argument 1, \"type\" - enum \"%s\" not found in (%s)" % (t, ", ".join("'%s'" % k for k in sorted(known))))
    self._data.setdefault("reports", Reports()).append((next(iter(type), "INFO"), str(message)))


TITLES = {"DEBUG": "Debug", "INFO": "Info", "OPERATOR": "Operator", "PROPERTY": "Property", "WARNING": "Warning", "ERROR": "Error", "ERROR_INVALID_INPUT": "Invalid Input Error",
          "ERROR_INVALID_CONTEXT": "Invalid Context Error", "ERROR_OUT_OF_MEMORY": "Out Of Memory Error"}
STATUS = {"RUNNING_MODAL", "CANCELLED", "FINISHED", "PASS_THROUGH", "INTERFACE"}


def call_operator(cls, where, undo, kw):
    from .context import root
    ok, why = can_run(cls, where)
    name = ops.lower(cls.bl_rna.identifier)
    if not ok:
        raise RuntimeError("Operator bpy.ops.%s.poll() %s" % (name, why or "failed, context is incorrect"))
    self = new_operator(cls, kw)
    invoke = where.startswith("INVOKE") and hasattr(cls, "invoke") and not invoked_by_name(cls)
    if invoke:
        result = self.invoke(root, None)
        word = "invoke"
    elif hasattr(cls, "execute") and not isinstance(cls.__dict__.get("execute", getattr(cls, "execute")), property):
        result = self.execute(root)
        word = "execute"
    else:
        return {"CANCELLED"}
    if not isinstance(result, (set, frozenset)):
        raise TypeError("Function.result expected a set, not a %s" % type(result).__name__)
    for r in result:
        if r not in STATUS:
            raise TypeError("enum \"%s\" not found in ('RUNNING_MODAL', 'CANCELLED', 'FINISHED', 'PASS_THROUGH', 'INTERFACE')" % (r,))
    errors = [t for k, t in self._data["reports"] if k.startswith("ERROR")]
    for k, t in self._data["reports"]:
        if not k.startswith("ERROR"):
            print("%s: %s" % (TITLES.get(k, "Info"), t))
    if errors:
        raise RuntimeError("".join("Error: %s\n" % t for t in errors))
    if "FINISHED" in result and undo:
        from _blood import call
        call("ops.step", cls.bl_label)
    return set(result)


def invoked_by_name(cls):
    from .rna import Method
    return isinstance(cls.__dict__.get("invoke"), Method)


def call_macro(cls, where, undo, kw):
    result = {"CANCELLED"}
    for step in getattr(cls, "_steps", []):
        result = ops.BPyOpsCallable(ops.upper(step))(where)
        if "FINISHED" not in result:
            return result
    return result


def finish_operator():
    """`report` and the rest of what the class for operators has without a window."""
    cls = class_of(struct("Operator"))
    type.__setattr__(cls, "report", report)
    type.__setattr__(cls, "poll_message_set", classmethod(poll_message_set))
    type.__setattr__(cls, "is_repeat", lambda self: False)
    # The methods in `_bpy_types.py` look the properties up for every attribute, also for those that the look-up needs.
    for name in ("__getattribute__", "__setattr__", "__delattr__"):
        type.__setattr__(cls, name, through_properties(name))


def through_properties(name):
    plain = getattr(bpy_struct, name)

    def f(self, attr, *value):
        given = getattr(type(self), "_given", None) if attr[:1] != "_" else None
        if given is not None and (attr in given.own or attr == "rna_type"):
            return getattr(properties_of(self), name)(attr, *value)
        return plain(self, attr, *value)
    f.__name__ = name
    return f


@getter("Operator.properties")
def properties_of(self):
    given = getattr(type(self), "_given", None)
    if given is None:
        return None
    return make(class_of(given), 0, "", self._data.setdefault("properties", {}))


@getter("Operator.has_reports")
def has_reports(self):
    return bool(self._data.get("reports"))


@getter("Operator.name")
def operator_name(self):
    return type(self)._given.name


@getter("Operator.bl_description")
def operator_description(self):
    return type(self)._given.description


_last = {}


@function("WindowManager.operator_properties_last")
def operator_properties_last(self, operator):
    s = ops.operator_struct(ops.upper(operator))
    return None if s is None else make(class_of(s), 0, "", _last.setdefault(s.identifier, {}))


@getter("Operator.bl_cursor_pending")
def operator_cursor(self):
    return ""


def poll_message_set(cls, message, *args):
    """Set the message to show in the tool-tip when poll fails."""
    if not callable(message) and not isinstance(message, str):
        raise TypeError("poll_message_set(message, ...): expected string or callable, got %s" % type(message).__name__)
    _poll_message[0] = message(*args) if callable(message) else message


# Small functions

VERSION = (5, 3, 1)


def user_base():
    base = os.environ.get("BLENDER_USER_RESOURCES")
    if base:
        return base
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/blood-blender/%d.%d" % VERSION[:2])
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "blood-blender", "%d.%d" % VERSION[:2])


@takes("user_resource", "type", "path create")
def user_resource(type, path="", create=False):
    """Return a user resource path (normally from the users home directory)."""
    names = {"CONFIG": "config", "SCRIPTS": "scripts", "DATAFILES": "datafiles", "AUTOSAVE": "autosave", "EXTENSIONS": "extensions"}
    if type != "AUTOSAVE":
        one_of(type, ("DATAFILES", "CONFIG", "SCRIPTS", "EXTENSIONS"))
    full = os.environ.get("BLENDER_USER_" + type) or os.path.join(user_base(), names[type])
    if path:
        full = os.path.join(full, path)
    if create and not os.path.isdir(full):
        try:
            os.makedirs(full)
        except OSError:
            return ""
    return full


@takes("system_resource", "type", "path")
def system_resource(type, path=""):
    base = os.path.dirname(scripts_folder())
    names = {"DATAFILES": "datafiles", "SCRIPTS": "scripts", "PYTHON": "python", "EXTENSIONS": "extensions"}
    one_of(type, ("DATAFILES", "SCRIPTS", "EXTENSIONS", "PYTHON"))
    full = os.path.join(base, names[type], path) if path else os.path.join(base, names[type])
    return full if os.path.isdir(full) else ""


def scripts_folder():
    import bpy_extras
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(bpy_extras.__file__))))


@takes("resource_path", "type", "major minor")
def resource_path(type, major=VERSION[0], minor=VERSION[1]):
    """Return the base path for storing system files."""
    one_of(type, ("USER", "LOCAL", "SYSTEM", "SYSTEM_LIBS"))
    if type == "USER":
        return os.path.join(os.path.dirname(user_base()), "%d.%d" % (major, minor))
    return os.path.dirname(scripts_folder()) if type == "LOCAL" else ""


def script_paths():
    """Return 2 paths to blender scripts directories."""
    return system_resource("SCRIPTS"), user_resource("SCRIPTS")


@takes("blend_paths", "", "absolute packed local")
def blend_paths(absolute=False, packed=False, local=False):
    """Returns a list of paths to external files referenced by the loaded .blend file."""
    from .data import root
    out = []
    for name in ("images", "fonts", "sounds", "libraries", "volumes"):
        for b in getattr(root, name):
            path = getattr(b, "filepath", "")
            if path and path != "<builtin>":
                if absolute:
                    import bpy
                    path = bpy.path.abspath(path)
                out.append(path)
    return out


@takes("flip_name", "name", "strip_digits", counted=True)
def flip_name(name, strip_digits=False):
    """Flip a name between left/right sides, useful for mirroring bone names."""
    if not isinstance(name, str):
        raise TypeError("a bytes-like object is required, not '%s'" % type(name).__name__)
    n = len(name)
    if n < 3:
        return name
    prefix, suffix, number, replace = name, "", "", ""
    if strip_digits or name[-1:].isdigit():
        dot = name.rfind(".")
        if dot >= 0 and name[dot + 1:dot + 2].isdigit():
            if not strip_digits:
                number = name[dot:]
            prefix = name[:dot]
            n = dot
    seps = "._- "
    if len(prefix) > 1 and prefix[-2] in seps:
        flips = {"l": "r", "r": "l", "L": "R", "R": "L"}
        if prefix[-1] in flips:
            return prefix[:-1] + flips[prefix[-1]] + number
    if len(prefix) > 1 and prefix[1] in seps:
        flips = {"l": "r", "r": "l", "L": "R", "R": "L"}
        if prefix[0] in flips:
            return flips[prefix[0]] + prefix[1:] + number
    if len(prefix) > 5:
        low = prefix.lower()
        for a, b in (("right", "left"), ("left", "right")):
            i = low.find(a)
            if i == 0 or i > 0 and i == len(prefix) - len(a):
                had = prefix[i:i + len(a)]
                new = b
                if had[0].isupper():
                    new = b.upper() if had[1].isupper() else b.capitalize()
                return prefix[:i] + new + prefix[i + len(a):] + number
    return prefix + suffix + replace + number


ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\t": "\\t", "\r": "\\r", "\a": "\\a", "\b": "\\b", "\f": "\\f"}


@one("escape_identifier")
def escape_identifier(string, /):
    """Simple string escaping function used for animation paths."""
    if not isinstance(string, str):
        raise TypeError("expected a string")
    return "".join(ESCAPES.get(c, c) for c in string)


@one("unescape_identifier")
def unescape_identifier(string, /):
    if not isinstance(string, str):
        raise TypeError("expected a string")
    out, i = "", 0
    back = {v[1]: k for k, v in ESCAPES.items()}
    while i < len(string):
        if string[i] == "\\" and string[i + 1:i + 2] in back:
            out += back[string[i + 1]]
            i += 2
            continue
        out += string[i]
        i += 1
    return out


def context_members():
    from .context import NOTHING, members
    return {"buttons": (), "clip": (), "file": (), "image": (), "node": (), "screen": tuple(members) + NOTHING, "sequencer": (), "text": (), "view3d": (), "": ()}


_owner = [""]


def _bl_owner_id_get():
    return _owner[0]


def _bl_owner_id_set(owner, /):
    if owner is not None and not isinstance(owner, str):
        raise ValueError("owner_set(...): expected None or a string, not '%s'" % type(owner).__name__)
    _owner[0] = owner or ""


def _wm_capabilities():
    return {}


def _ghost_backend():
    return "BACKGROUND"


def _driver_secure_code_test(code, /, namespace=None, verbose=False):
    """Test if the script should be considered trusted."""
    import dis
    from .drivers import safe_names
    allowed = set(safe_names()) if namespace is None else set(namespace)
    for n in code.co_names:
        if n not in allowed and not (namespace is None and n in ("frame", "self", "depsgraph")):
            return False
    bad = {"STORE_ATTR", "DELETE_ATTR", "LOAD_ATTR", "IMPORT_NAME", "STORE_GLOBAL", "MAKE_FUNCTION", "LOAD_METHOD"}
    return not any(i.opname in bad for i in dis.get_instructions(code))


# Commands for `--command` (bpy_cli_command.cc)

commands = {}


class CLICommand:
    __slots__ = ("id", "execute")


CLICommand.__name__ = CLICommand.__qualname__ = "PyCapsule"


@takes("register_cli_command", "id execute", types={"id": "str"})
def register_cli_command(id, execute):
    """Register a command, accessible via the (``-c`` / ``--command``) command-line argument."""
    if not id.isidentifier():
        raise ValueError("The command id is not a valid identifier")
    if not callable(execute):
        raise ValueError("The execute argument must be callable")
    c = CLICommand()
    c.id, c.execute = id, execute
    commands[id] = c
    return c


@one("unregister_cli_command")
def unregister_cli_command(handle, /):
    """Unregister a CLI command."""
    if not isinstance(handle, CLICommand):
        raise TypeError("Expected a capsule returned from register_cli_command(...), found a: %s" % type(handle).__name__)
    if commands.get(handle.id) is not handle:
        raise ValueError("The command has already been removed")
    del commands[handle.id]

