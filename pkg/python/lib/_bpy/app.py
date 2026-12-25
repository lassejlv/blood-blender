# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_app.cc, bpy_app_handlers.cc, bpy_app_timers.cc, bpy_app_icons.cc,
# bpy_app_translations.cc and the tables of what Blender was built with.
"""`bpy.app`: the program, and what scripts want to hear about."""
import os
import sys
import tempfile
import types

from . import schema
from .native import one, takes


class Info(tuple):
    """What the C API calls a struct sequence: a tuple whose items have names."""
    __slots__ = ()
    _names = ()

    def __getattr__(self, name):
        try:
            return self[type(self)._names.index(name)]
        except ValueError:
            raise AttributeError("'%s' object has no attribute '%s'" % (type(self).__name__, name)) from None

    def __repr__(self):
        return "%s(%s)" % (type(self).__name__, ", ".join("%s=%r" % x for x in zip(type(self)._names, self)))


def info(name, **values):
    cls = type(name, (Info,), {"_names": tuple(values), "__module__": "builtins", "__slots__": (), "__dir__": lambda self: sorted(set(dir(tuple)) | set(values)),
                               "n_fields": len(values), "n_sequence_fields": len(values), "n_unnamed_fields": 0})
    return cls(values.values())


# Handlers

HANDLERS = ("frame_change_pre", "frame_change_post", "render_pre", "render_post", "render_write", "render_stats", "render_init", "render_complete", "render_cancel",
            "load_pre", "load_post", "load_post_fail", "save_pre", "save_post", "save_post_fail", "undo_pre", "undo_post", "redo_pre", "redo_post", "depsgraph_update_pre",
            "depsgraph_update_post", "version_update", "load_factory_preferences_post", "load_factory_startup_post", "xr_session_start_pre", "annotation_pre", "annotation_post",
            "object_bake_pre", "object_bake_complete", "object_bake_cancel", "composite_pre", "composite_post", "composite_cancel", "blend_import_pre", "blend_import_post",
            "exit_pre", "translation_update_post", "animation_playback_pre", "animation_playback_post")


class persistent:
    """Function decorator for callback functions not to be removed when loading new files."""

    def __new__(cls, function):
        if not callable(function):
            raise ValueError("persistent expected a function")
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
            if name.startswith(("depsgraph", "frame_change", "render_", "undo", "redo")) and given[1] is None:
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

_TEXT = {}


class Translations(Info):
    """This object contains some data/methods regarding internationalization in Blender."""
    __slots__ = ()
    _messages = {}
    _names = ("contexts", "contexts_C_to_py")

    @property
    def locale(self):
        return "en_US"

    @property
    def locales(self):
        return tuple(sorted(LOCALES))

    def register(self, module_name, translations_dict):
        """Registers an addon's UI translations."""
        if not isinstance(translations_dict, dict):
            raise TypeError("register() argument 2 must be dict, not %s" % type(translations_dict).__name__)
        if module_name in self._messages:
            raise ValueError("bpy.app.translations.register: translations message cache already contains some data for addon '%s'" % module_name)
        self._messages[module_name] = translations_dict

    def unregister(self, module_name):
        if self._messages.pop(module_name, None) is None:
            raise ValueError("bpy.app.translations.unregister: translations message cache does not contain any data for addon '%s'" % module_name)

    def __getattribute__(self, name):
        # The same function each time, as Blender's module gives.
        if name.startswith("pgettext"):
            return _TEXT.setdefault(name, object.__getattribute__(self, name))
        return object.__getattribute__(self, name)

    @staticmethod
    def _find(msgid, msgctxt):
        if not isinstance(msgid, str):
            raise TypeError("pgettext() argument 1 must be str, not %s" % type(msgid).__name__)
        return msgid

    def pgettext(self, msgid, msgctxt=None):
        """Try to translate the given msgid (with optional msgctxt)."""
        return self._find(msgid, msgctxt)

    pgettext_n = pgettext_iface = pgettext_tip = pgettext_rpt = pgettext_data = pgettext

    @staticmethod
    def locale_explode(locale):
        """Return all components and their combinations of the given ISO locale string."""
        base, _, variant = locale.partition("@")
        language, _, country = base.partition("_")
        return (language, country or None, variant or None, language + "_" + country if country else language + "_" + country if country else None,
                language + "@" + variant if variant else None)


LOCALES = ("ab", "ar_EG", "be", "bg_BG", "ca_AD", "cs_CZ", "da", "de_CH", "de_DE", "el_GR", "en_GB", "en_US", "eo", "es", "eu_EU", "fa_IR", "fi_FI", "fr_FR", "ha", "he_IL", "hi_IN",
           "hr_HR", "hu_HU", "id_ID", "it_IT", "ja_JP", "ka", "km", "ko_KR", "ky_KG", "lt", "ne_NP", "nl_NL", "pl_PL", "pt_BR", "pt_PT", "ro_RO", "ru_RU", "sk_SK", "sl", "sr_RS",
           "sr_RS@latin", "sv_SE", "sw", "ta", "th_TH", "tr_TR", "uk_UA", "ur", "vi_VN", "zh_HANS", "zh_HANT")
CONTEXTS = schema.CONTEXTS
translations = Translations((info("contexts", **{k: v[0] for k, v in CONTEXTS.items()}), types.MappingProxyType({v[1]: k for k, v in CONTEXTS.items()})))

build = {"bullet": False, "codec_avi": False, "codec_ffmpeg": False, "codec_sndfile": False, "compositor_cpu": True, "cycles": True, "cycles_osl": False, "freestyle": False,
         "gameengine": False, "image_cineon": False, "image_dds": False, "image_hdr": True, "image_openexr": True, "image_openjpeg": False, "image_tiff": False, "image_webp": False,
         "input_ndof": False, "audaspace": False, "international": False, "openal": False, "opensubdiv": True, "sdl": False, "coreaudio": False, "jack": False, "pulseaudio": False,
         "pipewire": False, "wasapi": False, "libmv": False, "mod_oceansim": False, "mod_remesh": True, "player": False, "io_wavefront_obj": True, "io_ply": True, "io_stl": True,
         "io_fbx": False, "io_gpencil": False, "opencolorio": False, "openmp": False, "openvdb": False, "alembic": False, "usd": False, "fluid": False, "xr_openxr": False,
         "potrace": False, "pugixml": False, "haru": False, "experimental_features": False}


def missing(name):
    return info(name, supported=False, version=(0, 0, 0), version_string="Unknown")


class app(Info):
    """This object contains application values that remain unchanged during runtime."""
    __slots__ = ()
    _options = {"debug": False, "debug_depsgraph": False, "debug_depsgraph_build": False, "debug_depsgraph_eval": False, "debug_depsgraph_tag": False,
                "debug_depsgraph_time": False, "debug_depsgraph_pretty": False, "debug_events": False, "debug_handlers": False, "debug_ffmpeg": False, "debug_freestyle": False,
                "debug_gpumem": False, "debug_io": False, "debug_python": False, "debug_simdata": False, "debug_ghost": False, "debug_wm": False, "debug_value": 0}
    _names = ("version", "version_file", "version_string", "version_cycle", "background", "factory_startup", "module", "portable", "build_date", "build_time", "build_commit_timestamp",
              "build_commit_date", "build_commit_time", "build_hash", "build_branch", "build_platform", "build_type", "build_cflags", "build_cxxflags", "build_linkflags", "build_system",
              "alembic", "usd", "ffmpeg", "ocio", "oiio", "opensubdiv", "openvdb", "sdl", "build_options", "handlers", "translations", "cachedir")

    @property
    def binary_path(self):
        return _paths["binary"]

    @binary_path.setter
    def binary_path(self, value):
        _paths["binary"] = os.fspath(value)

    @property
    def tempdir(self):
        d = os.environ.get("TMPDIR") or tempfile.gettempdir()
        return d if d.endswith(os.sep) else d + os.sep

    @property
    def driver_namespace(self):
        from .drivers import namespace
        return namespace()

    @property
    def render_icon_size(self):
        return 32

    @property
    def render_preview_size(self):
        return 128

    @property
    def online_access(self):
        return False

    @property
    def online_access_override(self):
        return False

    @property
    def python_args(self):
        return ()

    @property
    def autoexec_fail(self):
        return False

    @property
    def autoexec_fail_quiet(self):
        return False

    @property
    def autoexec_fail_message(self):
        return ""

    @property
    def use_event_simulate(self):
        return False

    @property
    def use_userpref_skip_save_on_exit(self):
        return False

    @property
    def is_job_running(self):
        return _is_job_running

    @staticmethod
    def help_text(*, all=False):
        return "Usage: blood-blender [args ...] [file] [args ...]\n"

    @staticmethod
    def memory_usage_undo():
        """Get undo memory usage information."""
        return 0

    @property
    def icons(self):
        return icons

    @property
    def timers(self):
        return timers

    def __getattr__(self, name):
        if name in self._options:
            return self._options[name]
        return Info.__getattr__(self, name)

    def __setattr__(self, name, value):
        if name in self._options:
            if name == "debug_value":
                if not isinstance(value, int):
                    raise TypeError("bpy.app.debug_value can only be set to a whole number")
            elif not isinstance(value, bool) and value not in (0, 1):
                raise TypeError("bpy.app.%s can only be True/False" % name)
            self._options[name] = value
        elif isinstance(getattr(app, name, None), property):
            object.__setattr__(self, name, value)
        elif name in self._names:
            raise AttributeError("readonly attribute")
        else:
            raise AttributeError("'app' object has no attribute '%s'" % name)

    def __dir__(self):
        return sorted(set(dir(tuple)) | set(self._names) | set(self._options) | {k for k in vars(app) if not k.startswith("_")})


def _is_job_running(job_type):
    """Check whether a job of the given type is running."""
    return False


app.is_job_running = staticmethod(_is_job_running)
_paths = {"binary": sys.argv[0] if sys.argv else ""}
module = app((
    (5, 3, 1), (5, 3, 21), "5.3.1", "release", True, "--factory-startup" in sys.argv, False, False, b"2026-12-08", b"01:31:17", 0, b"", b"", b"blood", b"main",
    b"Darwin" if sys.platform == "darwin" else b"Linux", b"Release", b"", b"", b"", b"Blood", missing("alembic"), missing("usd"),
    info("ffmpeg", supported=False, avcodec_version=None, avcodec_version_string="Unknown"), info("ocio", supported=True, version=(0, 0, 0), version_string="Unknown"),
    info("oiio", supported=False, version=(0, 0, 0), version_string="Unknown"), info("opensubdiv", supported=True, version=(0, 0, 0), version_string="0, 0, 0"), missing("openvdb"),
    info("sdl", supported=False, version=None, version_string="Unknown", available=None), info("build_options", **build), handlers, translations,
    os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/Library/Caches" if sys.platform == "darwin" else "~/.cache"), "blender"),
))
sys.modules["bpy.app.timers"] = timers
sys.modules["bpy.app.icons"] = icons
