# SPDX-License-Identifier: GPL-3.0-or-later
"""xvfb-run -a -s '-screen 0 1360x840x24' blender --factory-startup --enable-event-simulate -P app/fixtures/sculpt.py"""
import json
import os
import sys
import traceback

import bpy


def steps():
    c = bpy.context
    w = c.window
    for name in ["Sculpting", "Layout", "Modeling", "Sculpting"]:
        w.workspace = bpy.data.workspaces[name]
        yield
        yield
        print(json.dumps([name, c.active_object.mode]))
    area = next(a for a in c.screen.areas if a.type == "VIEW_3D")
    x, y = area.x + area.width // 2, area.y + area.height // 2
    brush = c.tool_settings.sculpt.brush
    unified = c.tool_settings.sculpt.unified_paint_settings

    def report():
        size = unified.size if brush.use_unified_size else brush.size
        strength = unified.strength if brush.use_unified_strength else brush.strength
        print(json.dumps([brush.name, size, strength]))

    report()
    for shift, dx, dy, key in [(False, 20, 50, "LEFTMOUSE"), (True, 33, 0, "RET"), (False, -10, 0, "ESC")]:
        w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
        yield
        for value in ["PRESS", "RELEASE"]:
            w.event_simulate(type="F", value=value, x=x, y=y, shift=shift)
            yield
        w.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x + dx, y=y + dy)
        yield
        report()
        for value in ["PRESS", "RELEASE"]:
            w.event_simulate(type=key, value=value, x=x + dx, y=y + dy)
            yield
        report()


def tick():
    try:
        next(run)
        return 0.12
    except StopIteration:
        sys.stdout.flush()
        os._exit(0)
    except Exception:
        traceback.print_exc()
        os._exit(1)


if __name__ == "__main__":
    bpy.context.preferences.view.show_splash = False
    run = steps()
    bpy.app.timers.register(tick, first_interval=0.5)
