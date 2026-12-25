# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_operator.cc and bpy_operator_function.cc.
"""Operators: those of the program, and those that scripts register."""
import json
import os

from _blood import call

from . import schema


def _table(name):
    with open(os.path.join(os.path.dirname(__file__), name), encoding="utf-8") as f:
        return json.load(f)


#: The operators that Blender builds from others: their names, and their steps with what each is told.
MACROS = _table("macros.json")
_flags = _table("options.json")
#: The options of Blender's operators, by operator, and which of their properties are not saved with a preset.
OPTIONS = {n: frozenset(k.split()) for k, names in _flags["options"].items() for n in names}
NOT_SAVED = _flags["not saved"]

CONTEXTS = ("INVOKE_DEFAULT", "INVOKE_REGION_WIN", "INVOKE_REGION_CHANNELS", "INVOKE_REGION_PREVIEW", "INVOKE_AREA", "INVOKE_SCREEN",
            "EXEC_DEFAULT", "EXEC_REGION_WIN", "EXEC_REGION_CHANNELS", "EXEC_REGION_PREVIEW", "EXEC_AREA", "EXEC_SCREEN")
#: Operators that scripts registered, by `MESH_OT_name`.
registered = {}
_known = None
_structs = {}


def known():
    global _known
    if _known is None:
        _known = {upper(n) for n in call("ops.all") if not n.startswith("data.")}
        # A combined operator is there when all its steps are.
        _known.update([n for n, m in MACROS.items() if all(step in _known for step, _ in m["steps"])])
    return _known


def upper(name):
    """`mesh.primitive_cube_add` as `MESH_OT_primitive_cube_add`."""
    if "." not in name:
        return name
    a, _, b = name.partition(".")
    return a.upper() + "_OT_" + b


def lower(name):
    a, sep, b = name.partition("_OT_")
    return a.lower() + "." + b if sep else name


def dir():
    return sorted(known() | set(registered))


def struct_names():
    """What `bpy.types` has of them: those that scripts registered."""
    return sorted(registered)


UNITS = {"distance": ("DISTANCE", "LENGTH"), "angle": ("ANGLE", "ROTATION"), "translation": ("TRANSLATION", "LENGTH"), "euler": ("EULER", "ROTATION"),
         "xyz": ("XYZ", "NONE"), "color": ("COLOR", "NONE"), "matrix": ("MATRIX", "NONE"), "factor": ("FACTOR", "NONE"), "direction": ("DIRECTION", "NONE"),
         "quaternion": ("QUATERNION", "NONE"), "percentage": ("PERCENTAGE", "NONE"), "time": ("TIME", "TIME"), "xyz_length": ("XYZ_LENGTH", "LENGTH"),
         "axisangle": ("AXISANGLE", "ROTATION"), "acceleration": ("ACCELERATION", "ACCELERATION"), "file_path": ("FILE_PATH", "NONE")}


def raw_property(p):
    """A property of an operator in the form of the table in rna.json."""
    t = p["type"]
    r = {"id": p["id"], "n": p["name"], "d": p["description"]}
    if p["hidden"]:
        r["h"] = 1
    v = p["default"]
    if isinstance(t, list) and t[0] == "array":
        n, of = t[1], t[2]
        dims = [n]
        while isinstance(of, list) and of[0] == "array":
            dims.append(of[1])
            n *= of[1]
            of = of[2]
        r["a"] = n
        if len(dims) > 1:
            r["ad"] = dims
        t = of
        from .rna import flat
        v = flat(v)
    kind = t if isinstance(t, str) else t[0]
    r["t"] = {"bool": "BOOLEAN", "int": "INT", "float": "FLOAT", "str": "STRING", "enum": "ENUM", "flags": "ENUM", "ptr": "POINTER", "struct": "POINTER", "list": "COLLECTION", "any": "STRING"}[kind]
    sub = UNITS.get(p["unit"])
    if sub:
        r["st"] = sub[0]
        if sub[1] != "NONE":
            r["u"] = sub[1]
    if kind in ("enum", "flags"):
        r["e"] = [[i[0], i[1], i[2], "NONE", k] for k, i in enumerate(t[1])]
        if kind == "flags":
            r["fl"] = 1
            v = sorted(v)
    elif kind in ("int", "float"):
        big = 2147483647 if kind == "int" else 3.4028234663852886e+38
        low = -2147483648 if kind == "int" else -big
        lo, hi = (x if y is None else y for x, y in zip((low, big), p["limits"][:2]))
        slo, shi = (x if y is None else y for x, y in zip((lo, hi), p["limits"][2:]))
        r["l"] = [int(x) if kind == "int" else x for x in (lo, hi, slo, shi)] + [1 if kind == "int" else 3.0] + ([3] if kind == "float" else [])
    if kind == "list" and p["id"].endswith("matrix"):
        # `pkg/core` has no rows for a matrix that was not given. Blender shows zeros.
        del r["t"]
        r.update({"t": "FLOAT", "a": 9, "ad": [3, 3], "st": "MATRIX", "v": [0.0] * 9, "l": [-3.4028234663852886e+38, 3.4028234663852886e+38] * 2 + [3.0, 3]})
        return r
    if r["t"] in ("POINTER", "COLLECTION"):
        r["f"] = "ID" if kind == "ptr" else "PropertyGroup"
    else:
        r["v"] = v
    return r


def operator_struct(name):
    """The type of an operator, or nothing."""
    if "_OT_" not in name:
        return None
    cls = registered.get(name)
    if cls is not None:
        return cls._given
    s = _structs.get(name)
    if s is None and name in MACROS and name in known():
        steps = [step for step, _ in MACROS[name]["steps"]]
        props = [{"id": step, "n": operator_struct(step).name, "d": operator_struct(step).description, "t": "POINTER", "f": step, "ro": 1, "live": 1} for step in steps]
        s = _structs[name] = schema.define(name, "OperatorProperties", MACROS[name]["name"], MACROS[name]["description"], {"p": props})
    elif s is None and name in known():
        info = call("ops.info", lower(name))
        s = _structs[name] = schema.define(name, "OperatorProperties", info["name"], info["description"], {"p": [raw_property(p) for p in info["props"]]})
        for p in s.load().values():
            p.is_skip_save = p.identifier in NOT_SAVED.get(name, ())
    return s


def get_rna_type(name):
    s = operator_struct(upper(name))
    if s is None:
        raise KeyError('get_rna_type("%s") not found' % name)
    return s


def parse(args, with_undo=True):
    where, undo = "EXEC_DEFAULT", False
    had, had_undo = False, False
    for a in args:
        if not had and isinstance(a, str):
            if had_undo:
                raise ValueError("string arg must come before the boolean")
            where, had = a, True
        elif with_undo and not had_undo and isinstance(a, int):
            undo, had_undo = bool(a), True
        else:
            raise ValueError("1-2 args execution context is supported")
    return where, undo


#: Operators that need nothing of a document: what they do, here.
SPECIAL = {}


#: What scripts want to hear about an operator: before it, after it, and when it failed.
EVENTS = {"wm.save_mainfile": ("save_pre", "save_post", "save_post_fail"), "wm.save_as_mainfile": ("save_pre", "save_post", "save_post_fail"),
          "wm.open_mainfile": ("load_pre", "load_post", "load_post_fail"), "wm.read_homefile": ("load_pre", "load_post", "load_post_fail"),
          "wm.revert_mainfile": ("load_pre", "load_post", "load_post_fail"), "ed.undo": ("undo_pre", "undo_post", None), "ed.redo": ("redo_pre", "redo_post", None)}


def around(name, given):
    """Calls the handlers for the start of an operator, and answers what to call at its end."""
    from .app import handlers
    if name == "render.render":
        scene = call("scene.current")
        for n in ("render_init", "render_pre"):
            handlers._run(n, scene)

        def rendered(ok):
            for n in (("render_post",) + ("render_write",) * bool(given.get("write_still")) + ("render_complete",) if ok else ("render_cancel",)):
                handlers._run(n, scene)
        return rendered
    if name not in EVENTS:
        return lambda ok: None
    before, after, failed = EVENTS[name]
    path = given.get("filepath") or call("doc.filepath")

    def subject():
        return call("scene.current") if after in ("undo_post", "redo_post") else path
    handlers._run(before, subject())

    def done(ok):
        if ok and before == "load_pre":
            handlers._forget()
        if ok or failed:
            handlers._run(after if ok else failed, subject())
    return done


def forget():
    """Another document is open, or an older state of this one: what Python kept about the last one is wrong."""
    from . import properties as props, rna
    props._live.clear()
    rna.blocks.clear()
    rna._extra.clear()
    rna._kept.clear()


def undo_push(message="Add an undo step *function may be moved*"):
    from .data import _File
    call("ops.step", message)
    _File.stepped = True
    return {"FINISHED"}


def read_factory_settings(use_factory_startup_app_template_only=False, app_template="Template", use_empty=False):
    return BPyOpFunction("WM_OT_read_homefile")(use_empty=use_empty)


def render(**kw):
    """`render.render` with the settings of the scene, which the operator of this program takes as arguments. Cycles'
    own settings are those that its add-on registers."""
    from .context import root
    from .rna import checked
    s = operator_struct("RENDER_OT_render")
    scene = root.scene
    given = {k: v for k, v in kw.items() if s.find(k) is not None}
    for k in kw:
        if k not in ("animation", "write_still", "use_viewport", "layer", "scene", "use_sequencer_scene", "frame_start", "frame_end") and k not in s.own:
            raise TypeError('%s: keyword "%s" unrecognized' % (PREFIX, k))
    cycles = getattr(scene, "cycles", None) if scene.render.engine == "CYCLES" else None
    for source in (scene.render, scene.view_settings, cycles):
        for name, p in s.own.items():
            if source is None or name in kw or source.bl_rna.find(name) is None or p.type in ("POINTER", "COLLECTION"):
                continue
            try:
                given[name] = checked(getattr(source, name), p, "", s)
            except (TypeError, ValueError):
                pass
    if cycles is None and "samples" not in kw:
        given["samples"] = scene.eevee.taa_render_samples
    return BPyOpFunction("RENDER_OT_render")._run(given)


SPECIAL["ED_OT_undo_push"] = undo_push
_structs["ED_OT_undo_push"] = schema.define("ED_OT_undo_push", "OperatorProperties", "Undo Push", "Add an undo state (internal use only)", {"p": [
    {"id": "message", "t": "STRING", "n": "Undo Message", "v": "Add an undo step *function may be moved*"}]})
SPECIAL["RENDER_OT_render"] = render
SPECIAL["WM_OT_read_factory_settings"] = read_factory_settings


class BPyOpFunction:
    """A callable operator: `bpy.ops.mesh.primitive_cube_add`."""
    __slots__ = ("_name",)
    __module__ = "builtins"

    def __init__(self, name):
        self._name = name

    def poll(self, *args):
        """Test if the operator can be executed in the current context."""
        where, _ = parse(args, False)
        self._check(where, "Calling operator \"bpy.ops.%s.poll\" error, expected a string enum in (%s)")
        if self._name in registered:
            return registered[self._name]._can(where)[0]
        if self._name not in known():
            raise AttributeError('Polling operator "bpy.ops.%s" error, could not be found' % lower(self._name))
        return not refusal(self._name)

    def _check(self, where, text):
        if where not in CONTEXTS:
            raise TypeError(text % (lower(self._name), ", ".join("'%s'" % c for c in CONTEXTS)))

    def __call__(self, *args, **kw):
        where, undo = parse(args)
        name = lower(self._name)
        if self._name in SPECIAL:
            return SPECIAL[self._name](**kw)
        return self._run(kw, where, undo)

    def _run(self, kw, where="EXEC_DEFAULT", undo=None):
        name = lower(self._name)
        cls = registered.get(self._name)
        if cls is None and self._name not in known():
            raise AttributeError('Calling operator "bpy.ops.%s" error, could not be found' % name)
        self._check(where, "Calling operator \"bpy.ops.%s\" error, expected a string enum in (%s)")
        if cls is not None:
            return cls._call(where, undo, kw)
        why = refusal(self._name)
        if why:
            raise RuntimeError("Operator bpy.ops.%s.poll() failed, context is incorrect" % name + (": " + why if why else ""))
        given = convert(operator_struct(self._name), kw)
        if self._name in MACROS:
            return run_macro(self._name, given)
        if name in ("object.mode_set", "object.editmode_toggle", "object.mode_set_with_submode"):
            from .bones import leaving
            leaving()
        after = around(name, given)
        status, reports = call("ops.call", name, given)
        if name in ("ed.undo", "ed.redo", "ed.undo_history", "wm.open_mainfile", "wm.read_homefile", "wm.revert_mainfile"):
            forget()
        if name in ("wm.open_mainfile", "wm.read_homefile", "wm.revert_mainfile"):
            from . import kept
            from .data import file_changed
            kept.clear(bool(given.get("use_empty")))
            file_changed(name, given)
        after(status == "FINISHED")
        for level, text in reports:
            print("%s: %s" % (level, text))
        return {status}

    def get_rna_type(self):
        """Get the RNA type definition for this operator."""
        s = operator_struct(self._name)
        if s is None:
            raise KeyError('get_rna_type("%s") not found' % self._name)
        return s

    def idname(self):
        """The full operator name such as `OBJECT_OT_select_all`."""
        return self._name

    def idname_py(self):
        return lower(self._name)

    @property
    def bl_options(self):
        cls = registered.get(self._name)
        if cls is not None:
            return set(getattr(cls, "bl_options", {"REGISTER"}))
        if operator_struct(self._name) is None:
            raise KeyError('get_bl_options("%s") not found' % self._name)
        if self._name in OPTIONS:
            return set(OPTIONS[self._name])
        return {"REGISTER", "UNDO"} if call("ops.info", lower(self._name))["undo"] else {"REGISTER"}

    @property
    def __doc__(self):
        s = operator_struct(self._name)
        return "" if s is None else as_string(self._name) + "\n" + s.description

    def __repr__(self):
        if operator_struct(self._name) is None:
            return "<function bpy.ops.%s at 0x%x>" % (lower(self._name), id(self))
        return as_string(self._name)

    def __str__(self):
        return "<function bpy.ops.%s at 0x%x>" % (lower(self._name), id(self))

    def __eq__(self, other):
        return isinstance(other, BPyOpFunction) and self._name == other._name

    def __hash__(self):
        return hash(self._name)


def refusal(name):
    """Why an operator cannot run now, or nothing."""
    if name not in MACROS:
        return call("ops.poll", lower(name))
    return next((why for why in (refusal(step) for step, _ in MACROS[name]["steps"]) if why), "")


def run_macro(name, given):
    """`wm_macro_exec`: the steps one after the other, until one does not finish."""
    done = {"CANCELLED"}
    for step, told in MACROS[name]["steps"]:
        # Not every setting that Blender turns off for a step is one that this port has.
        own = operator_struct(step).own
        result = BPyOpFunction(step)._run({**{k: v for k, v in told.items() if k in own}, **given.get(step, {})})
        if "FINISHED" not in result:
            break
        done = {"FINISHED"}
    return done


PREFIX = "Converting py args to operator properties:"


MACRO_STEPS = {step for m in MACROS.values() for step, _ in m["steps"]}


def convert(s, kw):
    """The arguments of a call as plain values, checked."""
    from .rna import checked
    given = {}
    for k, v in kw.items():
        p = s.find(k)
        if p is None or p.identifier.startswith("bl_") or p.identifier in ("rna_type", "layout", "name", "properties", "has_reports", "options", "macros"):
            if p is None or p.identifier not in s.own:
                raise TypeError('%s: keyword "%s" unrecognized' % (PREFIX, k))
        if p.identifier in MACRO_STEPS:
            if not isinstance(v, dict):
                raise TypeError("%s %s.%s expected a %s type, not %s" % (PREFIX, s.identifier, k, k, type(v).__name__))
            given[k] = convert(p.fixed_type, v)
            continue
        if p.type == "COLLECTION" or p.type == "POINTER" and p.fixed_type.identifier == "PropertyGroup":
            given[k] = [dict(x) for x in v] if isinstance(v, (list, tuple)) else v
            continue
        v = checked(v, p, PREFIX, s)
        if p.type == "FLOAT" and p.is_array and p.subtype == "MATRIX":
            n = 4 if len(v) == 16 else 3
            v = [v[i:i + n] for i in range(0, n * n, n)]
        elif p.is_enum_flag:
            v = sorted(v)
        given[k] = v
    return given


def as_string(name, all_args=True):
    from .rna import class_of, make
    s = operator_struct(name)
    fresh = make(class_of(s), 0, "", {})
    return "bpy.ops.%s(%s)" % (lower(name), ", ".join("%s=%s" % (p.identifier, value_text(fresh, p)) for p in s.own.values() if not p.identifier.startswith("bl_")))


def value_text(obj, p):
    """`RNA_property_as_string`."""
    v = getattr(obj, p.identifier)
    if p.type == "STRING":
        return '"%s"' % escape(v)
    if p.type == "ENUM":
        if p.is_enum_flag:
            return "{%s}" % ", ".join("'%s'" % i.identifier for i in p.enum_items if i.identifier in v) if v else "set()"
        return "'%s'" % v if v else "'<UNKNOWN ENUM>'"
    if p.type == "POINTER":
        return struct_text(v)
    if p.type == "COLLECTION":
        return "[%s]" % ", ".join(struct_text(x) for x in v)
    return number_text(v)


def number_text(v):
    if isinstance(v, float):
        return "%g" % v
    if isinstance(v, (bool, int)):
        return str(v)
    v = [number_text(x) for x in v]
    return "(%s%s)" % (", ".join(v), ", " if len(v) == 1 else "")


def struct_text(v):
    from .rna import class_of
    if v is None:
        return "None"
    if v.bl_rna.is_id:
        return repr(v)
    names = [p.identifier for p in v.bl_rna.properties if p.identifier != "rna_type"]
    if "name" in names[:1] and isinstance(v, class_of(schema.struct("PropertyGroup"))):
        names.append("name")
    return "{%s}" % ", ".join('"%s":%s' % (n, value_text(v, v.bl_rna.find(n))) for n in names)


def escape(text):
    return "".join({"\\": "\\\\", '"': '\\"', "\t": "\\t", "\n": "\\n", "\r": "\\r", "\a": "\\a", "\b": "\\b", "\f": "\\f"}.get(c, c) for c in text)


def create_function(module, func):
    return BPyOpFunction(module.upper() + "_OT_" + func)


def poll(name, context="EXEC_DEFAULT"):
    return BPyOpFunction(upper(name)).poll(context)


def macro_define(cls, operator):
    cls._steps = getattr(cls, "_steps", []) + [operator]
    from .rna import make, class_of
    return make(class_of(schema.struct("OperatorMacro")), 0, "", {})
