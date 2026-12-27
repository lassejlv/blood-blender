# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
CLEAN = True
SETUP = """
import bpy, os, sys, tempfile, types
U = bpy.utils; d = tempfile.mkdtemp(); base = os.path.dirname(os.path.dirname(os.path.dirname(U.__file__))); user = U.script_path_user()
def t(f, *a, **k):
    try: return n(f(*a, **k))
    except Exception as e: return type(e).__name__, n(str(e))
def n(x):
    if isinstance(x, str):
        for a, b in ((d, "TMP"), (user, "USER") if user else ("?", "?"), (base, "SYS"), (U.resource_path("USER"), "HOME"), (os.path.dirname(base), "LOCAL")): x = x.replace(a, b)
        return x
    return type(x)(n(y) for y in x) if isinstance(x, (list, tuple)) else x
os.makedirs(os.path.join(d, "presets", "mine")); open(os.path.join(d, "presets", "mine", "my_one.py"), "w").write("")
os.makedirs(os.path.join(d, "pack")); open(os.path.join(d, "mod_a.py"), "w").write("X = 1\\ndef register(): print('reg a')\\ndef unregister(): pass\\n"); open(os.path.join(d, "pack", "__init__.py"), "w").write("")
open(os.path.join(d, "pack", "sub.py"), "w").write("log = []\\ndef register(): log.append(1)\\ndef unregister(): log.append(2)\\n"); open(os.path.join(d, "go.py"), "w").write("Y = __file__\\n")
class A(bpy.types.PropertyGroup): pass
class B(bpy.types.PropertyGroup): pass
"""
CASES = {
    "app_template_paths": "t(lambda: list(U.app_template_paths())), t(lambda: list(U.app_template_paths(path='x')))",
    "blend_paths": """
i = bpy.data.images.new("I", 4, 4); i.filepath = "//a/b.png"; i.source = "FILE"; t(U.blend_paths), t(U.blend_paths, absolute=True)[-1:] != [], t(U.blend_paths, packed=True), t(U.blend_paths, local=True), t(U.blend_paths, 1)
""",
    "escape_identifier": "[U.escape_identifier(x) for x in ('a', 'a\"b', 'a\\\\b', 'a\\nb\\tc', '\\x07', 'é')], t(U.escape_identifier), t(U.escape_identifier, 3)",
    "unescape_identifier": "[U.unescape_identifier(x) for x in ('a', 'a\\\\\"b', 'a\\\\\\\\b', 'a\\\\nb\\\\tc', '\\\\x', 'é', 'a\\\\')], t(U.unescape_identifier), t(U.unescape_identifier, 3)",
    "execfile": "m = U.execfile(os.path.join(d, 'go.py')); type(m).__name__, m.__name__, n(m.Y), t(U.execfile, '/nope.py')",
    "expose_bundled_modules": "type(U.expose_bundled_modules).__name__, U.expose_bundled_modules.__code__.co_argcount",
    "extension_path_user": "t(U.extension_path_user, 'bl_ext.user_default.x'), t(U.extension_path_user, 'bl_ext.user_default.x', path='y'), t(U.extension_path_user, 'other'), t(U.extension_path_user, 'bl_ext.a')",
    "flip_name": "[U.flip_name(x) for x in ('a.L', 'a.R', 'left_a', 'Right', 'a_l', 'a.L.001', 'mid', '', 'L_x', 'a-LEFT')], U.flip_name('a.L.001', strip_digits=True), t(U.flip_name), t(U.flip_name, 3), t(U.flip_name, 'a', True)",
    "is_path_builtin": "U.is_path_builtin(base), U.is_path_builtin(os.path.join(base, 'startup', 'x.py')), U.is_path_builtin(d)",
    "is_path_extension": "U.is_path_extension(base), U.is_path_extension(d), U.is_path_extension(U.user_resource('EXTENSIONS', path='user_default/x'))",
    "keyconfig_init": "type(U.keyconfig_init).__name__",
    "keyconfig_set": "t(U.keyconfig_set, os.path.join(base, 'presets', 'keyconfig', 'Blender.py')), bpy.context.window_manager.keyconfigs.active.name",
    "load_scripts": "type(U.load_scripts).__name__, U.load_scripts.__kwdefaults__",
    "load_scripts_extensions": "type(U.load_scripts_extensions).__name__, U.load_scripts_extensions.__kwdefaults__",
    "make_rna_paths": "U.make_rna_paths('Object', 'type', 'MESH'), U.make_rna_paths('Object', '', ''), U.make_rna_paths('Object', 'type', ''), U.make_rna_paths('', '', '')",
    "manual_language_code": "U.manual_language_code(), U.manual_language_code(default='xx')",
    "manual_map": "x = list(U.manual_map()); len(x), x[0][0], len(x[0][1]) > 100",
    "modules_from_path": "r = []; ms = U.modules_from_path(d, set()); sorted(m.__name__ for m in ms)",
    "preset_find": "t(U.preset_find, 'my_one', 'x'), t(U.preset_find, 'Blender', 'keyconfig'), t(U.preset_find, 'Blender', 'keyconfig', display_name=True), t(U.preset_find, '', 'keyconfig')",
    "preset_paths": "t(U.preset_paths, 'keyconfig'), t(U.preset_paths, 'nope')",
    "refresh_script_paths": "U.refresh_script_paths(), base in sys.path, [n(x) for x in sys.path if x.startswith(base)]",
    "register_class": "U.register_class(A), A.is_registered, t(U.register_class, A), t(U.register_class, 3), t(U.register_class)",
    "unregister_class": "U.register_class(A), U.unregister_class(A), A.is_registered, t(U.unregister_class, A), t(U.unregister_class, 3), t(U.unregister_class)",
    "register_classes_factory": "r, u = U.register_classes_factory((A, B)); r(), A.is_registered, B.is_registered, u(), A.is_registered, B.is_registered",
    "register_submodule_factory": """
sys.path.append(d); r, u = U.register_submodule_factory("pack", ["sub"]); r(), sys.modules["pack.sub"].log[:], u(), "pack.sub" in sys.modules
""",
    "register_cli_command": "h = U.register_cli_command('mine', lambda a: 0); type(h).__name__, t(U.register_cli_command, 3, print), t(U.register_cli_command, 'x', 3), t(U.register_cli_command, 'a b', print), t(U.register_cli_command)",
    "unregister_cli_command": "h = U.register_cli_command('mine', lambda a: 0); U.unregister_cli_command(h), t(U.unregister_cli_command, h), t(U.unregister_cli_command, 3), t(U.unregister_cli_command)",
    "register_manual_map": "f = lambda: ('p/', (('a', 'b'),)); U.register_manual_map(f), list(U.manual_map())[-1], len(list(U.manual_map())), U.unregister_manual_map(f)",
    "unregister_manual_map": "f = lambda: ('p/', ()); U.register_manual_map(f), U.unregister_manual_map(f), t(U.unregister_manual_map, f), len(list(U.manual_map()))",
    "register_preset_path": "U.register_preset_path(d), t(U.preset_paths, 'mine'), t(U.preset_find, 'my_one', 'mine'), U.unregister_preset_path(d)",
    "unregister_preset_path": "U.register_preset_path(d), U.unregister_preset_path(d), t(U.preset_paths, 'mine'), t(U.unregister_preset_path, d)",
    "register_tool": """
T = type("T", (bpy.types.WorkSpaceTool,), dict(bl_space_type="VIEW_3D", bl_context_mode="OBJECT", bl_idname="my." + os.path.basename(d), bl_label="Mine", bl_icon="ops.generic.select_circle")); U.register_tool(T, separator=True), T._bl_tool.idname == T.bl_idname, T._bl_tool.label, U.unregister_tool(T)
""",
    "unregister_tool": """
T = type("T", (bpy.types.WorkSpaceTool,), dict(bl_space_type="VIEW_3D", bl_context_mode="OBJECT", bl_idname="my." + os.path.basename(d), bl_label="Mine")); U.register_tool(T), U.unregister_tool(T), hasattr(T, "_bl_tool")
""",
    "resource_path": "type(U.resource_path('USER')).__name__, U.resource_path('USER', major=1, minor=2).endswith('1.2'), t(U.resource_path, 'X'), t(U.resource_path), t(U.resource_path, 3), os.path.basename(U.resource_path('SYSTEM')) in ('', '5.3')",
    "script_path_user": "type(U.script_path_user()).__name__",
    "script_paths": "t(U.script_paths), t(U.script_paths, subdir='startup'), t(U.script_paths, subdir='nope'), t(U.script_paths, check_all=True)[-1:], t(U.script_paths, 'x')",
    "script_paths_pref": "t(U.script_paths_pref)",
    "script_paths_system_environment": "t(U.script_paths_system_environment)",
    "smpte_from_frame": "[U.smpte_from_frame(x) for x in (0, 1, 25, 24.5, -30, 100000)], U.smpte_from_frame(30, fps=30, fps_base=1.001)",
    "smpte_from_seconds": "[U.smpte_from_seconds(x) for x in (0, .5, 61.25, -3.1, 4000)], U.smpte_from_seconds(1.5, fps=10), t(U.smpte_from_seconds, 'x')",
    "time_from_frame": "[U.time_from_frame(x) for x in (0, 24, 12.5)], U.time_from_frame(3, fps=30, fps_base=2)",
    "time_to_frame": "import datetime; [U.time_to_frame(x) for x in (0, 1.5, datetime.timedelta(seconds=3))], U.time_to_frame(3, fps=30, fps_base=2)",
    "system_resource": "[t(U.system_resource, x) for x in ('SCRIPTS', 'X')], t(U.system_resource, 'SCRIPTS', path='modules'), t(U.system_resource, 'SCRIPTS', path='nope'), t(U.system_resource)",
    "user_resource": "[type(t(U.user_resource, x)).__name__ for x in ('DATAFILES', 'CONFIG', 'SCRIPTS', 'EXTENSIONS')], t(U.user_resource, 'X'), t(U.user_resource, 'SCRIPTS', path='a/b')",
    "units": "U.units.__name__, U.units is sys.modules['bpy.utils.units']",
}
