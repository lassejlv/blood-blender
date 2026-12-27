# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs jobs for the program that Python is loaded into. `run` is called from host.c."""
import sys


def run(job):
    return globals()["job_" + job.pop("job")](**job)


_started = False


def start():
    """What Blender does before the first script: loads `bpy`, and with it the add-ons that are always on."""
    global _started
    if _started:
        return
    _started = True
    import importlib.util
    import bpy
    import addon_utils
    for path in addon_utils.paths():
        bpy.utils._sys_path_ensure_append(path)
    if importlib.util.find_spec("cycles"):
        addon_utils.enable("cycles", persistent=True, refresh_handled=True)
    from _bpy import keymaps
    keymaps.READY = True


def job_script(folder, path, text, argv, capture):
    import ast
    import io
    import traceback

    sys.argv[:] = argv
    module = type(sys)("__main__")
    module.__file__ = path
    module.__builtins__ = __builtins__
    out = io.StringIO()
    old = sys.modules.get("__main__"), sys.stdout, sys.stderr
    sys.modules["__main__"] = module
    if capture:
        sys.stdout = sys.stderr = out
    error, status, value = "", 0, ""
    try:
        start()
        tree = ast.parse(text, path)
        last = None
        if capture and tree.body and isinstance(tree.body[-1], ast.Expr):
            last = ast.Expression(tree.body.pop().value)
        exec(compile(tree, path, "exec"), module.__dict__)
        if last:
            result = eval(compile(last, path, "eval"), module.__dict__)
            value = "" if result is None else repr(result)
    except SystemExit as e:
        status = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
        if status == 1 and not isinstance(e.code, int):
            error = str(e.code)
    except BaseException as e:
        status = 1
        # Without the lines of this file.
        tb = e.__traceback__
        while tb and tb.tb_frame.f_code.co_filename == __file__:
            tb = tb.tb_next
        error = "".join(traceback.format_exception(type(e), e, tb))
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        sys.modules["__main__"], sys.stdout, sys.stderr = old
    return [out.getvalue(), error, status, value]
