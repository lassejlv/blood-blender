# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
SETUP = """
import bpy, os, sys
A = bpy.app
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e)
def ro(n): return t(setattr, A, n, getattr(A, n))
kind = lambda n: (type(getattr(A, n)).__name__, ro(n))
both = lambda n: (getattr(A, n), ro(n))
"""
#: What says how this very program was built is only asked for its type.
BUILT = "portable build_branch build_cflags build_commit_date build_commit_time build_cxxflags build_date build_hash build_linkflags build_platform build_system build_time build_type cachedir".split()
SAME = """autoexec autoexec_fail autoexec_fail_message autoexec_fail_quiet autoexec_override background factory_startup module online_access online_access_override
render_icon_size render_preview_size use_event_simulate use_userpref_skip_save_on_exit version version_cycle version_file version_string""".split()
OPTIONS = """debug debug_depsgraph debug_depsgraph_build debug_depsgraph_eval debug_depsgraph_pretty debug_depsgraph_tag debug_depsgraph_time debug_events debug_freestyle debug_handlers debug_io debug_python
debug_simdata debug_wm""".split()
CASES = {n: "kind(%r)" % n for n in BUILT}
CASES.update({n: "both(%r)" % n for n in SAME})
CASES.update({n: "A.%s; setattr(A, %r, True); A.%s, setattr(A, %r, False), A.%s, t(setattr, A, %r, 3), t(setattr, A, %r, 'x')" % ((n,) * 7) for n in OPTIONS})
CASES.update({n: "x = A.%s; type(x).__name__, isinstance(x.supported, bool), [type(v).__name__ for v in x][:1], sorted(k for k in dir(x) if k[0] != '_' and 'version' in k)[:2], ro(%r)" % (n, n) for n in
              "alembic ffmpeg ocio oiio opensubdiv openvdb sdl usd".split()})
CASES.update({
    "is_job_running": "A.is_job_running('RENDER'), t(A.is_job_running), t(A.is_job_running, 3), t(A.is_job_running, 'X'), ro('is_job_running')",
    "binary_path": "type(A.binary_path).__name__, os.path.isabs(A.binary_path), t(setattr, A, 'binary_path', 3)",
    "build_commit_timestamp": "kind('build_commit_timestamp')",
    "build_options": "sorted(k for k in dir(A.build_options) if k[0] != '_'), all(isinstance(x, bool) for x in A.build_options), type(A.build_options).__name__",
    "count": "A.count((5, 3, 1)), t(A.count)",
    "index": "A.index((5, 3, 1)), t(A.index, 'nope')",
    "debug_value": "A.debug_value; A.debug_value = 3; A.debug_value, setattr(A, 'debug_value', 0), t(setattr, A, 'debug_value', 'x'), t(setattr, A, 'debug_value', 1.5)",
    "driver_namespace": "type(A.driver_namespace).__name__, 'sin' in A.driver_namespace, 'bpy' in A.driver_namespace, 'noise' in A.driver_namespace, ro('driver_namespace'), A.driver_namespace is A.driver_namespace",
    "handlers": "type(A.handlers).__name__, ro('handlers')",
    "translations": "type(A.translations).__name__, ro('translations')",
    "icons": "type(A.icons).__name__, A.icons.__name__, ro('icons')",
    "timers": "type(A.timers).__name__, A.timers.__name__, ro('timers')",
    "help_text": "type(A.help_text()).__name__, len(A.help_text(all=True)) >= len(A.help_text()), t(A.help_text, True), t(A.help_text, x=1), 'Usage' in A.help_text()",
    "memory_usage_undo": "type(A.memory_usage_undo()).__name__, t(A.memory_usage_undo, 1)",
    "n_fields": "A.n_fields, len(A)",
    "n_sequence_fields": "A.n_sequence_fields",
    "n_unnamed_fields": "A.n_unnamed_fields",
    "python_args": "type(A.python_args).__name__, ro('python_args')",
    "tempdir": "type(A.tempdir).__name__, os.path.isdir(A.tempdir), A.tempdir.endswith(os.sep), ro('tempdir')",
})
