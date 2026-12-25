# SPDX-License-Identifier: GPL-3.0-or-later
"""What the console and the text editor ask of Python: `pkg/editors/scripts.blood`.

The console itself is Blender's `scripts/modules/_console_python.py`, without the parts that touch
the space: those are operators of the program. Each function prints its answer as JSON.
"""
import contextlib
import io
import json
import sys
import traceback
import types

_console = None


class _Stdin(contextlib.redirect_stdout.__base__):
    _stream = "stdin"


@contextlib.contextmanager
def _main(module):
    old = sys.modules.get("__main__")
    sys.modules["__main__"] = module
    try:
        yield
    finally:
        sys.modules["__main__"] = old


def _get():
    """`get_console`: names stay from one line to the next."""
    global _console
    if _console is None:
        import _console_python
        import bpy
        from code import InteractiveConsole
        module = types.ModuleType("__main__")
        names = module.__dict__
        names.update(__builtins__=sys.modules["builtins"], bpy=bpy, C=bpy.context, D=bpy.data)
        _console_python.replace_help(names)
        _console = InteractiveConsole(locals=names, filename="<blender_console>")
        _console.push("from mathutils import *")
        _console.push("from math import *")
        _console._bpy_main_mod = module
    return _console


def execute(line):
    """Runs a line. Answers whether more lines are to come, what it printed and what went wrong."""
    console = _get()
    out, err, more = io.StringIO(), io.StringIO(), False
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), _Stdin(None), _main(console._bpy_main_mod):
        try:
            more = console.push(line if line.strip() else "\n")
        except SystemExit as ex:
            err.write("{!r}\n".format(ex))
            console.resetbuffer()
        except BaseException:
            err.write(traceback.format_exc())
    sys.last_traceback = None
    print(json.dumps([more, out.getvalue(), err.getvalue()]))


def complete(line, cursor):
    """Completes a name. Answers the line, the cursor, the names there are and what went wrong."""
    from _bl_console_utils.autocomplete import intellisense
    console = _get()
    answer = [line, cursor, "", ""]
    with _Stdin(None), _main(console._bpy_main_mod):
        try:
            answer[:3] = intellisense.expand(line=line, cursor=cursor, namespace=console.locals, private=False)
        except BaseException:
            answer[3] = traceback.format_exc()
    print(json.dumps(answer))


def version():
    print(json.dumps(sys.version.strip().replace("\n", " ")))


def run(path, text):
    """Runs a text. Answers what it printed, the traceback, and where in it things went wrong."""
    out, error, at = io.StringIO(), "", None
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            exec(compile(text, path, "exec"), sys.modules["__main__"].__dict__)
        except SystemExit:
            # As in Blender, a text cannot end the program.
            pass
        except SyntaxError as e:
            error = "".join(traceback.format_exception_only(e))
            if e.filename == path:
                at = [e.lineno or 1, e.offset or 1, e.end_lineno or e.lineno or 1, e.end_offset or e.offset or 1]
        except BaseException as e:
            tb = e.__traceback__.tb_next
            error = "".join(traceback.format_exception(type(e), e, tb))
            while tb:
                if tb.tb_frame.f_code.co_filename == path:
                    at = [tb.tb_lineno, 0, tb.tb_lineno, 0]
                tb = tb.tb_next
    print(json.dumps([out.getvalue(), error, at]))
