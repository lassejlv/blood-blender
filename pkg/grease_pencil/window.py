# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator that needs a window in the real Blender, on a screen that only exists in memory. The cases are those of
oracle.py with "events": [type, value, x, y, modifiers], in pixels from the bottom left of the 3D view.
"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import bpy


def run(case, w):
    """In the Blender that parity started, which has no window. A busy machine can make a Blender lose an event of the mouse, so a
    brush only counts once two Blenders agree about it.
    """
    answer = two_alike(case) if "kind" in case else ask(case)
    for item in answer["out"].values():
        put(item, w)
    return answer


def two_alike(case):
    answers, trouble = [], None
    for _ in range(5):
        try:
            answer = ask(case)
        except RuntimeError as e:
            trouble = e
            continue
        if answer in answers:
            return answer
        answers.append(answer)
    raise trouble or RuntimeError("no two of five Blenders agree")


def ask(case):
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "answer.json"
        command = [bpy.app.binary_path, "--factory-startup", "--window-geometry", "0", "0", "1920", "1080", "--enable-event-simulate", "-t", "2",
                   "--python-exit-code", "1", "-P", str(Path(__file__).resolve()), "--", json.dumps([case, sys.path[:4]]), str(out)]
        env = {**os.environ, "XDG_RUNTIME_DIR": folder}
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24 -dpi 96", *command]
        if "luck" in case:
            env["LD_PRELOAD"] = str(Path(folder) / "luck.so")
            subprocess.run([shutil.which("cc") or "clang-19", "-shared", "-fPIC", "-o", env["LD_PRELOAD"], str(Path(__file__).with_name("luck.c"))], check=True)
        ran = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        if not out.exists():
            raise RuntimeError(ran.stdout.decode(errors="replace")[-900:])
        return json.loads(out.read_text())


def fill(case, w):
    return run({**case, "feature": "op.grease_pencil.fill"}, w)


def lucky(case, w):
    """Draws a recorded stroke with random settings, from random numbers that are known."""
    return run({**case, "feature": "op.grease_pencil.brush_stroke"}, w)


def brush(case, w):
    """Lets a brush of the mode `kind` go over the strokes."""
    return run({**case, "feature": "op.grease_pencil." + {"sculpt": "sculpt_paint", "vertex": "vertex_brush_stroke", "weight": "weight_brush_stroke"}[case["kind"]]}, w)


MODE = {"draw": "PAINT_GREASE_PENCIL", "sculpt": "SCULPT_GREASE_PENCIL", "vertex": "VERTEX_GREASE_PENCIL", "weight": "WEIGHT_GREASE_PENCIL"}


def put(item, w):
    """Puts the numbers of an answer where parity looks for them."""
    if item["kind"] == "curves":
        item["offsets"] = w.array(item["offsets"], "i32")
        item["positions"] = w.array(item["positions"])
        for a in item["attributes"].values():
            a["data"] = w.array(a["data"], a.pop("as"))
        return
    for key in ("values", "matrices"):
        if key in item:
            item[key] = w.array(item[key])


class Kept:
    """Takes the place of the writer: the numbers go to the other Blender as they are."""

    def array(self, values, kind="f32"):
        import numpy

        return Numbers(numpy.asarray(values).ravel().tolist(), kind)


class Numbers(list):
    def __init__(self, values, kind):
        super().__init__(values)
        self.kind = kind


def steps(case):
    """What happens in the window. Each yield lets Blender handle its events."""
    import drivers
    import oracle

    with open(case["shapes"]) as f:
        shapes = json.load(f)
    oracle.open_view(case)
    yield
    obs = oracle.prepare(case, shapes)
    window = bpy.context.window_manager.windows[0]
    with drivers.window_override():
        oracle.enter({"mode": MODE[case.get("kind", "draw")], **case}, obs)
        region = bpy.context.region
        before = oracle.everything(oracle.Plain())
    # The window settles.
    for _ in range(10):
        yield
    module, name = case["feature"][3:].split(".")
    if "line" in case:
        # Something else in Blender takes the first number.
        ctypes.CDLL(None).start_luck(ctypes.c_uint(case["luck"] - 1))
        with drivers.window_override():
            oracle.call(case["feature"][3:], {"stroke": oracle.record(case, shapes)})
    for i, (kind, value, x, y, *more) in enumerate(case.get("events", ())):
        x, y = region.x + x, region.y + y
        window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y, **{m: True for m in more})
        yield
        if i == 0:
            if "luck" in case:
                ctypes.CDLL(None).start_luck(ctypes.c_uint(case["luck"]))
            if case.get("kind"):
                # The keymap starts the brush: an operator that a script starts gets an event without pressure.
                window.event_simulate(type=kind, value=value, x=x, y=y, **{m: True for m in more})
                yield
                continue
            with drivers.window_override():
                answer = getattr(getattr(bpy.ops, module), name)("INVOKE_DEFAULT", **case.get("props", {}))
            if not answer & {"FINISHED", "RUNNING_MODAL"}:
                raise RuntimeError("the operator answered %s" % sorted(answer))
        elif kind != "MOUSEMOVE":
            window.event_simulate(type=kind, value=value, x=x, y=y, **{m: True for m in more})
        yield
    yield
    if "kind" in case and not any(o.bl_idname.lower() == "grease_pencil_ot_" + name for o in bpy.context.window_manager.operators):
        raise RuntimeError("the brush never started")
    with drivers.window_override():
        out = oracle.leave(Kept())
    for item in out.values():
        for a in item.get("attributes", {}).values():
            a["as"] = a["data"].kind
    with drivers.window_override():
        return {"out": out, "changed": oracle.everything(oracle.Plain()) != before}


def main():
    (case, paths), answer = json.loads(sys.argv[-2]), Path(sys.argv[-1])
    sys.path[:0] = [str(Path(__file__).resolve().parent), *paths]
    bpy.context.preferences.view.show_splash = False
    doing = steps(case)

    def tick():
        try:
            next(doing)
            return 0.02
        except StopIteration as end:
            answer.write_text(json.dumps(end.value))
        except Exception:
            traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)

    bpy.app.timers.register(tick, first_interval=0.5, persistent=True)


if __name__ == "__main__":
    main()
