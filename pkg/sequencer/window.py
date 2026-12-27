# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator that needs a window in the real Blender, on a screen that only exists in memory.

A case holds what oracle.py says, and besides:
    view       the half of the editor the operator works in, "SEQUENCER" or "PREVIEW",
    zoom       how many pixels of the window one pixel of the picture gets in the preview before,
    clipboard  what is on the clipboard before,
    mouse      places in that view, in frames and rows or in pixels from the middle of the picture: the button goes
               down at the first one and up at the last,
    row        the row whose name is under the mouse, instead of mouse,
    typed      what is typed into the name,
    given      the properties the port gets. Blender does not see them.
The preview has 1518 by 902 pixels on this screen, and in the port without a window.
"""
import json
import os
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import bpy


def run(case, w):
    """In the Blender that parity started, which has no window."""
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "answer.json"
        command = [bpy.app.binary_path, "--factory-startup", "--enable-event-simulate", "-t", "2", "--python-exit-code", "1",
                   "-P", str(Path(__file__).resolve()), "--", json.dumps([case, sys.path[:4]]), str(out)]
        if sys.platform == "linux":
            command = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24 -dpi 96", *command]
        ran = subprocess.run(command, env={**os.environ, "XDG_RUNTIME_DIR": folder}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        if not out.exists():
            raise RuntimeError(ran.stdout.decode(errors="replace")[-900:])
        answer = json.loads(out.read_text())
    for item in answer.values():
        if "values" in item:
            item["values"] = w.array(item["values"])
    return answer


class Plain:
    """Takes the place of the writer: lists go through JSON."""

    def array(self, values, kind="f32"):
        return [float(x) for x in values]


def steps(case):
    """What happens in the window. Each yield lets Blender handle its events."""
    import items
    import oracle

    context = bpy.context
    window = context.window
    kind = case.get("view", "SEQUENCER")
    scene, editor, made = oracle.make(case)
    area = max(context.screen.areas, key=lambda a: a.width * a.height)
    with oracle.editing(kind):
        area.spaces.active.show_region_ui = False
    yield
    yield
    region = next(r for r in area.regions if r.type == ("WINDOW" if kind == "SEQUENCER" else "PREVIEW"))
    names = next(r for r in area.regions if r.type == "CHANNELS")

    def call(op):
        with oracle.editing((op + [{}, {}])[2].get("view", kind)):
            module, name = op[0].split(".")
            return getattr(getattr(bpy.ops, module), name)(**(op + [{}])[1])

    for op in case.get("ops", []):
        call(op)
        yield
    if "zoom" in case:
        call(["sequencer.view_zoom_ratio", {"ratio": case["zoom"]}])
        yield
    context.window_manager.clipboard = case.get("clipboard", "")

    def place(p):
        x, y = region.view2d.view_to_region(*p, clip=False)
        return int(region.x + x), int(region.y + y)

    def move(x, y):
        window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)

    places = [place(p) for p in case.get("mouse", ())]
    if "row" in case:
        places = [(names.x + names.width // 3, place((0, case["row"] + 0.5))[1])]
    if places:
        move(*places[0])
        yield
        yield
    module, name = case["feature"][3:].split(".")
    where = names if "row" in case else region
    with context.temp_override(window=window, area=area, region=where):
        answer = getattr(getattr(bpy.ops, module), name)("INVOKE_DEFAULT" if places else "EXEC_DEFAULT", **case.get("props", {}))
    yield
    yield
    for x, y in places[1:]:
        # A drag begins at the place of the click, so it takes two.
        for part in (0.5, 1.0):
            move(int(places[0][0] + (x - places[0][0]) * part), int(places[0][1] + (y - places[0][1]) * part))
            yield
    if "RUNNING_MODAL" in answer:
        window.event_simulate(type="LEFTMOUSE", value="RELEASE", x=places[-1][0], y=places[-1][1])
        yield
    for letter in case.get("typed", ""):
        for value in ("PRESS", "RELEASE"):
            window.event_simulate(type=letter.upper(), value=value, x=places[0][0], y=places[0][1], **({"unicode": letter} if value == "PRESS" else {}))
        yield
    if "typed" in case:
        for value in ("PRESS", "RELEASE"):
            window.event_simulate(type="RET", value=value, x=places[0][0], y=places[0][1])
        yield
        yield
    if not answer & {"FINISHED", "RUNNING_MODAL", "PASS_THROUGH"}:
        raise RuntimeError("the operator answered %s" % sorted(answer))
    for op in case.get("after", []):
        call(op)
        yield
    out = {}
    if "strips" in case["read"]:
        out.update(oracle.told_strips(editor, scene, Plain()))
    if "media" in case["read"]:
        out.update(oracle.told_media(editor, scene, Plain()))
    if "rows" in case["read"]:
        out["rows"] = items.text([c.name for c in editor.channels])
    if "preview" in case["read"]:
        v, w, h = region.view2d, region.width, region.height
        assert (w, h) == (1518, 902)
        (a, b), (c, d) = v.region_to_view(0, 0), v.region_to_view(100, 100)
        middle = v.region_to_view((w - 1) / 2, (h - 1) / 2)
        size = 100 / (c - a) * w / (w - 1)
        out["preview"] = items.values([size, *middle], Plain())
    return out


def main():
    (case, paths), answer = json.loads(sys.argv[-2]), Path(sys.argv[-1])
    sys.path[:0] = [str(Path(__file__).resolve().parent), *paths]
    bpy.context.preferences.view.show_splash = False
    bpy.context.preferences.view.smooth_view = 0
    doing = steps(case)

    def tick():
        try:
            next(doing)
            return 0.05
        except StopIteration as end:
            answer.write_text(json.dumps(end.value))
        except Exception:
            traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)

    bpy.app.timers.register(tick, first_interval=0.5)


if __name__ == "__main__":
    main()
