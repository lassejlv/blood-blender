# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_app.cc, bpy_app_handlers.cc, bpy_app_timers.cc, bpy_app_icons.cc,
# bpy_app_translations.cc and the tables of what Blender was built with.
"""`bpy.app`: the program, and what scripts want to hear about."""
import operator
import os
import sys
import tempfile
import types

from . import schema
from .native import fixed, one, takes


class Info(tuple):
    """What the C API calls a struct sequence: a tuple whose items have names."""
    __slots__ = ()
    _names = ()

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        cls.n_fields = cls.n_sequence_fields = len(cls._names)
        cls.n_unnamed_fields = 0

    def __getattr__(self, name):
        try:
            return self[type(self)._names.index(name)]
        except ValueError:
            raise AttributeError("'%s' object has no attribute '%s'" % (type(self).__name__, name)) from None

    def __setattr__(self, name, value):
        if name in type(self)._names:
            raise AttributeError("readonly attribute")
        object.__setattr__(self, name, value)

    def count(self, *args):
        if len(args) != 1:
            raise TypeError("%s.count() takes exactly one argument (%d given)" % (type(self).__name__, len(args)))
        return tuple.count(self, args[0])

    def __dir__(self):
        return sorted(set(dir(type(self))) - {"_names"} | set(type(self)._names))

    def __repr__(self):
        return "%s(%s)" % (type(self).__name__, ", ".join("%s=%r" % x for x in zip(type(self)._names, self)))


def info(name, **values):
    return type(name, (Info,), {"_names": tuple(values), "__module__": "builtins", "__slots__": ()})(values.values())


# Handlers

HANDLERS = ("frame_change_pre", "frame_change_post", "render_pre", "render_post", "render_write", "render_stats", "render_init", "render_complete", "render_cancel",
            "load_pre", "load_post", "load_post_fail", "save_pre", "save_post", "save_post_fail", "undo_pre", "undo_post", "redo_pre", "redo_post", "depsgraph_update_pre",
            "depsgraph_update_post", "version_update", "load_factory_preferences_post", "load_factory_startup_post", "xr_session_start_pre", "annotation_pre", "annotation_post",
            "object_bake_pre", "object_bake_complete", "object_bake_cancel", "composite_pre", "composite_post", "composite_cancel", "animation_playback_pre", "animation_playback_post",
            "translation_update_post", "_extension_repos_update_pre", "_extension_repos_update_post", "_extension_repos_sync", "_extension_repos_files_clear", "blend_import_pre",
            "blend_import_post", "exit_pre")


class persistent:
    """Function decorator for callback functions not to be removed when loading new files."""

    def __new__(cls, *args):
        if len(args) != 1:
            raise TypeError("bpy.app.handlers.persistent() takes exactly 1 argument (%d given)" % len(args))
        function = args[0]
        if not isinstance(function, types.FunctionType):
            raise ValueError("bpy.app.handlers.persistent expected a function")
        function._bpy_persistent = None
        return function


class Handlers(Info):
    __slots__ = ()
    _names = HANDLERS + ("persistent",)

    def _run(self, name, *args):
        from .objects import depsgraph
        for f in list(getattr(self, name)):
            n = f.__code__.co_argcount if hasattr(f, "__code__") else 2
            given = (args + (None, None))[:2]
            if name in ("frame_change_post", "depsgraph_update_post") and given[1] is None:
                given = given[0], depsgraph()
            try:
                f(*given[:n] if not (f.__code__.co_flags & 4 if hasattr(f, "__code__") else False) else given)
            except Exception:
                import traceback
                traceback.print_exc()

    def _forget(self):
        """What loading a file does: only persistent functions stay."""
        for name in HANDLERS:
            own = getattr(self, name)
            own[:] = [f for f in own if hasattr(f, "_bpy_persistent")]


Handlers.__name__ = "handlers"
handlers = Handlers([[] for _ in HANDLERS] + [persistent])


# Timers

class _Timer:
    __slots__ = ("function", "first", "at", "persistent")


_timers = {}
timers = types.ModuleType("bpy.app.timers")


@takes("register", "function", "first_interval persistent")
def register(function, first_interval=0, persistent=False):
    """Add a new function that will be called after the specified amount of seconds."""
    from time import monotonic
    if not callable(function):
        raise TypeError("function is not callable")
    if not isinstance(first_interval, (int, float)):
        raise TypeError("must be real number, not %s" % type(first_interval).__name__)
    t = _Timer()
    t.function, t.at, t.persistent = function, monotonic() + first_interval, persistent
    _timers[id(function) if not hasattr(function, "__self__") else hash(function)] = t


def _timer_key(function):
    return id(function) if not hasattr(function, "__self__") else hash(function)


@one("bpy.app.timers.unregister")
def unregister(function, /):
    """Unregister timer."""
    if _timers.pop(_timer_key(function), None) is None:
        raise ValueError("function is not registered")


@one("bpy.app.timers.is_registered")
def is_registered(function, /):
    """Check if this function is registered as a timer."""
    return _timer_key(function) in _timers


def run_timers():
    """Runs what is due, and answers the seconds until the next one, or nothing."""
    from time import monotonic
    now = monotonic()
    for key, t in list(_timers.items()):
        if t.at > now or key not in _timers:
            continue
        try:
            again = t.function()
        except Exception:
            import traceback
            traceback.print_exc()
            again = None
        if again is None:
            _timers.pop(key, None)
        elif isinstance(again, (int, float)):
            t.at = now + again
        else:
            _timers.pop(key, None)
    return min((t.at for t in _timers.values()), default=None)


timers.register, timers.unregister, timers.is_registered = register, unregister, is_registered


# Icons

icons = types.ModuleType("bpy.app.icons")
_icons = {}


class Icon:
    """Triangles of an icon."""
    __module__ = "bpy_types"


@takes("new_triangles", "range coords colors", types={"coords": "bytes", "colors": "bytes"})
def new_triangles(range, coords, colors):
    """Create a new icon from triangle geometry."""
    if not isinstance(range, (tuple, list)):
        raise TypeError("new_triangles() argument 1 must be 2-item sequence, not %s" % type(range).__name__)
    if len(range) != 2:
        raise TypeError("new_triangles() argument 1 must be sequence of length 2, not %d" % len(range))
    if len(coords) % 6:
        raise ValueError("coords must be multiple of 6")
    if len(colors) != 2 * len(coords):
        raise ValueError("colors must be twice size of coords")
    return _new_icon()


@takes("new_triangles_from_file", "filepath")
def new_triangles_from_file(filepath):
    """Create a new icon from triangle geometry."""
    try:
        path = os.fspath(filepath)
    except TypeError:
        raise TypeError("bad argument type for built-in operation") from None
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        data = b""
    # A head of eight bytes, then six for the corners and twelve for the colors of each triangle.
    if len(data) < 8 or data[:4] != b"VCO\0" or (len(data) - 8) % 18:
        raise ValueError("Unable to load from file")
    return _new_icon()


def _new_icon():
    n = max(_icons, default=1000) + 1
    _icons[n] = Icon()
    return n


@takes("release", "icon_id")
def release(icon_id):
    """Release the icon."""
    if not hasattr(icon_id, "__index__"):
        raise TypeError("'%s' object cannot be interpreted as an integer" % type(icon_id).__name__)
    if _icons.pop(icon_id, None) is None:
        raise ValueError("invalid icon_id")


icons.new_triangles, icons.new_triangles_from_file, icons.release = new_triangles, new_triangles_from_file, release


# Translations

class bpy_app_translations(Info):
    """This object contains some data/methods regarding internationalization in Blender."""
    __slots__ = ()
    _messages = {}
    _names = ("contexts", "contexts_C_to_py")

    @fixed
    def locale(self):
        return "en_US"

    @fixed
    def locales(self):
        return LOCALES

    def __getattribute__(self, name):
        # The same function each time, as Blender's module gives.
        return FUNCTIONS[name] if name in FUNCTIONS else object.__getattribute__(self, name)


FUNCTIONS = {}


def _function(name, required, types=None):
    def add(f):
        FUNCTIONS[name] = takes("bpy.app.translations." + name, required, types=types)(f)
        return f
    return add


@_function("register", "module_name translations_dict", {"module_name": "str", "translations_dict": "dict"})
def _register(module_name, translations_dict):
    """Registers an addon's UI translations."""
    known = bpy_app_translations._messages
    if module_name in known:
        raise ValueError("bpy.app.translations.register: translations message cache already contains some data for addon '%s'" % module_name)
    known[module_name] = translations_dict


@_function("unregister", "module_name", {"module_name": "str"})
def _unregister(module_name):
    """Unregisters an addon's UI translations."""
    if bpy_app_translations._messages.pop(module_name, None) is None:
        print("bpy.app.translations.unregister: translations message cache does not contain any data for addon '%s'" % module_name)


def _pgettext(name, strict):
    where = "bpy.app.translations." + name

    def translate(*args, **kw):
        """Try to translate the given msgid (with optional msgctxt)."""
        if len(args) + len(kw) > 2:
            raise TypeError("%s() takes at most 2 arguments (%d given)" % (where, len(args) + len(kw)))
        given = dict(zip(("msgid", "msgctxt"), args), **kw)
        if "msgid" not in given:
            raise TypeError("%s() missing required argument 'msgid' (pos 1)" % where)
        if strict:
            if not isinstance(given["msgid"], str):
                raise TypeError("%s() argument 1 must be str, not %s" % (where, type(given["msgid"]).__name__))
            if not isinstance(given.get("msgctxt"), (str, type(None))):
                raise TypeError("%s() argument 2 must be str or None, not %s" % (where, type(given["msgctxt"]).__name__))
        return given["msgid"]
    translate.__name__ = name
    FUNCTIONS[name] = translate


for _n in ("pgettext", "pgettext_iface", "pgettext_tip", "pgettext_rpt", "pgettext_data", "pgettext_n"):
    _pgettext(_n, _n != "pgettext_n")


@_function("locale_explode", "locale", {"locale": "str"})
def _locale_explode(locale):
    """Return all components and their combinations of the given ISO locale string."""
    base, _, variant = locale.partition("@")
    language, _, country = base.partition("_")
    return (language, country or None, variant or None, language + "_" + country if country else None, language + "@" + variant if variant else None)


LOCALES = ("ab", "ar_EG", "az", "eu_EU", "be", "bg_BG", "ca_AD", "zh_HANS", "zh_HANT", "hr", "cs_CZ", "da", "nl_NL", "en_GB", "en_US", "eo", "fi_FI", "fr_FR", "ka", "de_DE", "el_GR", "he_IL",
           "hi_IN", "hu_HU", "id_ID", "it_IT", "ja_JP", "ko_KR", "ky_KG", "lt", "ml", "nb", "fa_IR", "pl_PL", "pt_BR", "pt_PT", "ro_RO", "ru_RU", "sr_RS", "sr_RS@latin", "sk_SK", "sl", "es", "sw",
           "sv_SE", "ta", "th_TH", "tr_TR", "uk_UA", "ur", "vi_VN")
CONTEXTS = schema.CONTEXTS
translations = bpy_app_translations((info("contexts", **{k: v[0] for k, v in CONTEXTS.items()}), types.MappingProxyType({v[1]: k for k, v in CONTEXTS.items()})))

build = {"bullet": False, "codec_avi": False, "codec_ffmpeg": False, "codec_sndfile": False, "compositor_cpu": True, "cycles": True, "cycles_osl": False, "freestyle": False,
         "image_cineon": False, "image_dds": False, "image_hdr": True, "image_openexr": True, "image_openjpeg": False, "image_tiff": False, "image_webp": False,
         "input_ndof": False, "audaspace": False, "international": False, "openal": False, "opensubdiv": True, "sdl": False, "coreaudio": False, "jack": False, "pulseaudio": False,
         "wasapi": False, "libmv": False, "mod_oceansim": False, "mod_remesh": True, "io_wavefront_obj": True, "io_ply": True, "io_stl": True, "io_spz": False, "opentimelineio": False,
         "io_fbx": False, "io_gpencil": False, "opencolorio": False, "openmp": False, "openvdb": False, "alembic": False, "usd": False, "fluid": False, "xr_openxr": False,
         "potrace": False, "pugixml": False, "haru": False, "experimental_features": False}


def missing(name):
    return info(name, supported=False, version=(0, 0, 0), version_string="Unknown")


class app(Info):
    """This object contains application values that remain unchanged during runtime."""
    __slots__ = ()
    _c_name = "bpy.app"
    _names = ("version", "version_file", "version_string", "version_cycle", "background", "factory_startup", "module", "portable", "build_date", "build_time", "build_commit_timestamp",
              "build_commit_date", "build_commit_time", "build_hash", "build_branch", "build_platform", "build_type", "build_cflags", "build_cxxflags", "build_linkflags", "build_system",
              "alembic", "usd", "ffmpeg", "ocio", "oiio", "opensubdiv", "openvdb", "sdl", "build_options", "handlers", "translations", "icons", "timers")

    @property
    def binary_path(self):
        return os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""

    @binary_path.setter
    def binary_path(self, value):
        raise AttributeError("bpy.app.binary_path is only writable when built as a Python module")

    @fixed
    def tempdir(self):
        d = os.environ.get("TMPDIR") or tempfile.gettempdir()
        return d if d.endswith(os.sep) else d + os.sep

    @fixed
    def cachedir(self):
        base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/Library/Caches" if sys.platform == "darwin" else "~/.cache")
        return os.path.join(base, "blood-blender") + os.sep

    @fixed
    def driver_namespace(self):
        from .drivers import namespace
        return namespace()

    render_icon_size = fixed(lambda self: 32)
    render_preview_size = fixed(lambda self: 128)
    online_access = fixed(lambda self: False)
    online_access_override = fixed(lambda self: False)
    python_args = fixed(lambda self: ())
    autoexec = fixed(lambda self: False)
    autoexec_override = fixed(lambda self: None)
    autoexec_fail = fixed(lambda self: False)
    autoexec_fail_quiet = fixed(lambda self: False)
    autoexec_fail_message = fixed(lambda self: "")

    def __setattr__(self, name, value):
        if name == "is_job_running":
            raise AttributeError("'bpy.app' object attribute 'is_job_running' is read-only")
        Info.__setattr__(self, name, value)


def option(name, start=False):
    values = {"now": start}

    def write(self, value):
        values["now"] = bool(value)
    return property(lambda self: values["now"], write)


def _debug_value(self, value, _now=[0]):
    try:
        _now[0] = operator.index(value)
    except TypeError as e:
        raise TypeError("bpy.app.debug_value can only be set to a whole number, %s(%s)" % (type(e).__name__, e)) from None


for _n in ("debug", "debug_depsgraph", "debug_depsgraph_build", "debug_depsgraph_eval", "debug_depsgraph_tag", "debug_depsgraph_time", "debug_depsgraph_pretty", "debug_events", "debug_handlers",
           "debug_freestyle", "debug_io", "debug_python", "debug_simdata", "debug_wm", "use_event_simulate"):
    setattr(app, _n, option(_n))
app.use_userpref_skip_save_on_exit = option("use_userpref_skip_save_on_exit", True)
app.debug_value = property(lambda self: _debug_value.__defaults__[0][0], _debug_value)


@takes("help_text", "", "all")
def _help_text(all=False):
    """Return the help text as a string."""
    return "Usage: blood-blender [args ...] [file] [args ...]\n"


def _memory_usage_undo(*args):
    """Get undo memory usage information."""
    if args:
        raise TypeError("memory_usage_undo() takes no arguments (%d given)" % len(args))
    return 0


app.help_text, app.memory_usage_undo = staticmethod(_help_text), staticmethod(_memory_usage_undo)


JOBS = ("RENDER", "RENDER_PREVIEW", "OBJECT_BAKE", "COMPOSITE", "SHADER_COMPILATION")


@takes("is_job_running", "job_type")
def _is_job_running(job_type):
    """Check whether a job of the given type is running."""
    if not isinstance(job_type, str):
        raise TypeError("expected a string enum, not %s" % type(job_type).__name__)
    if job_type not in JOBS:
        raise ValueError("enum identifier: '%s' not found in (%s)" % (job_type, ", ".join("'%s'" % j for j in JOBS)))
    return False


app.is_job_running = staticmethod(_is_job_running)
module = app((
    (5, 3, 1), (5, 3, 31), "5.3.1", "release", True, True, False, False, b"2026-12-08", b"01:31:17", 0, b"", b"", b"blood", b"main",
    b"Darwin" if sys.platform == "darwin" else b"Linux", b"Release", b"", b"", b"", b"Blood", missing("alembic"), missing("usd"),
    info("ffmpeg", supported=False, avcodec_version=None, avcodec_version_string="Unknown"), info("ocio", supported=True, version=(0, 0, 0), version_string="Unknown"),
    info("oiio", supported=False, version=(0, 0, 0), version_string="Unknown"), info("opensubdiv", supported=True, version=(0, 0, 0), version_string="0, 0, 0"), missing("openvdb"),
    info("sdl", supported=False, version=None, version_string="Unknown", available=None), info("build_options", **build), handlers, translations, icons, timers,
))
sys.modules["bpy.app.timers"] = timers
sys.modules["bpy.app.icons"] = icons
