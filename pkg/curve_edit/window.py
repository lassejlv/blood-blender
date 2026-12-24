# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs an operator that needs a window in the real Blender, on a screen that only exists in memory.

A case holds what oracle.py says, and instead of props:
    clipboard  what is on the clipboard before
    mouse      places in the world, on the first object: the button goes down at the first one and up at the last
    point      [spline, point] of the first object that the mouse is on, instead of mouse
    typed      what is typed into the popup of the operator
    calls      the properties the port gets, one call after the other. Blender does not see them.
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
    for item in answer["out"].values():
        for key in ("values", "matrices"):
            if key in item:
                item[key] = w.array(item[key])
    return answer


def steps(case):
    """What happens in the window. Each yield lets Blender handle its events."""
    import oracle
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    from mathutils import Quaternion, Vector

    context = bpy.context
    window = context.window
    area = max(context.screen.areas, key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == "WINDOW")
    in_view = {"window": window, "area": area, "region": region}
    feature = case["feature"][3:]

    def place(co):
        p = location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector(co))
        return int(region.x + p[0]), int(region.y + p[1])

    with context.temp_override(**in_view):
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob)
        oracle.prepare(case)
        r3d = area.spaces.active.region_3d
        r3d.view_perspective = "ORTHO"
        r3d.view_rotation = Quaternion(case.get("view", (1, 0, 0, 0)))
        r3d.view_location = case.get("center", (2, 0, 0))
        r3d.view_distance = 14
        bpy.ops.object.mode_set(mode="EDIT")
        context.window_manager.clipboard = case.get("clipboard", "")
        for op, props in case.get("before", ()):
            oracle.call(op, props)
    yield
    with context.temp_override(**in_view):
        # Leaving edit mode writes the text back, which makes it comparable.
        bpy.ops.object.mode_set(mode="OBJECT")
        before = oracle.everything(oracle.Plain()), context.window_manager.clipboard
        bpy.ops.object.mode_set(mode="EDIT")
        ob = context.view_layer.objects.active
        places = [ob.matrix_world @ Vector(p) for p in case.get("mouse", ())]
        if "point" in case:
            s = ob.data.splines[case["point"][0]]
            p = (s.bezier_points if s.type == "BEZIER" else s.points)[case["point"][1]]
            places = [ob.matrix_world @ p.co.to_3d()]
        places = [place(p) for p in places]
    if places:
        x, y = places[0]
        window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
        yield
        yield
    module, name = feature.split(".")
    operator = getattr(getattr(bpy.ops, module), name)
    if feature == "font.unlink":
        found = None
        properties = next(a for a in context.screen.areas if a.type == "PROPERTIES")
        inside = next(r for r in properties.regions if r.type == "WINDOW")
        with context.temp_override(window=window, area=properties, region=inside):
            properties.spaces.active.context = "DATA"
        yield
        x, top = inside.x + int(inside.width * .62), inside.y + inside.height
        # The Font panel starts closed. Its button for the regular font is the first one under the title that takes the operator.
        for value in ("PRESS", "RELEASE"):
            window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=top - FONT_PANEL)
            yield
            window.event_simulate(type="A", value=value, x=x, y=top - FONT_PANEL)
            yield
        for down in range(FONT_PANEL + 12, FONT_PANEL + 80, 8):
            window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=top - down)
            yield
            yield
            with context.temp_override(window=window, area=properties, region=inside):
                try:
                    found = operator()
                    break
                except RuntimeError:
                    pass
        answer = found or {"nothing to unlink"}
    else:
        with context.temp_override(**in_view):
            answer = operator("INVOKE_DEFAULT" if places or "typed" in case else "EXEC_DEFAULT", **case.get("props", {}))
    yield
    for x, y in places[:1] + places[1:] if len(places) > 1 else ():
        window.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
        yield
    if places:
        window.event_simulate(type="LEFTMOUSE", value="RELEASE", x=places[-1][0], y=places[-1][1])
        yield
    for letter in case.get("typed", ""):
        for value in ("PRESS", "RELEASE"):
            window.event_simulate(type=letter.upper() if letter.isalpha() else NUMBERS[int(letter)], value=value,
                                  x=100, y=100, **({"unicode": letter} if value == "PRESS" else {}))
        yield
    if "typed" in case:
        for value in ("PRESS", "RELEASE"):
            window.event_simulate(type="RET", value=value, x=100, y=100)
        yield
    if not answer & {"FINISHED", "RUNNING_MODAL"}:
        raise RuntimeError("the operator answered %s" % sorted(answer))
    with context.temp_override(**in_view):
        bpy.ops.object.mode_set(mode="OBJECT")
        context.view_layer.update()
        out = oracle.everything(oracle.Plain())
    clipboard = context.window_manager.clipboard
    changed = (out, clipboard) != before
    if feature == "font.text_copy":
        import items
        out["clipboard"] = items.text(clipboard.split("\n"))
    return {"out": out, "changed": changed}


# How far below the top of the Properties editor the title of the Font panel is, on a screen of 1920 by 1080.
FONT_PANEL = 334
NUMBERS = ("ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE")


def main():
    (case, paths), answer = json.loads(sys.argv[-2]), Path(sys.argv[-1])
    sys.path[:0] = [str(Path(__file__).resolve().parent), *paths]
    bpy.context.preferences.view.show_splash = False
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
