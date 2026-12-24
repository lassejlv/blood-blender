# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/clicks.txt: which character a click puts the cursor in front of. Needs a window:

    xvfb-run -s "-screen 0 1280x800x24" blender --factory-startup --enable-event-simulate \\
        --python pkg/curves/tools/clicks.py
"""
import os
import random
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from text_lib import *
from bpy_extras.view3d_utils import region_2d_to_location_3d
from mathutils import Quaternion

# the splash screen would take the first clicks
bpy.context.preferences.view.show_splash = False
w = start("clicks.txt")
LOREM = "Sphinx of black quartz, judge my vow. Well-known pack my box."


def scene_of(name, body, **kw):
    for o in list(bpy.data.objects):
        if o.type == "FONT" or o.type == "MESH":
            bpy.data.objects.remove(o)
    ob = make(name, body, **kw)
    ob.select_set(True)
    window = bpy.context.window_manager.windows[0]
    area = next(a for a in window.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    space = area.spaces.active
    space.show_region_header = space.show_region_toolbar = space.show_gizmo = False
    space.show_region_ui = space.show_region_tool_header = False
    r3 = space.region_3d
    with bpy.context.temp_override(window=window, area=area, region=region):
        bpy.ops.object.mode_set(mode="EDIT")
    r3.view_perspective, r3.view_rotation = "ORTHO", Quaternion((1, 0, 0, 0))
    r3.view_location, r3.view_distance = (2.5, -1.5, 0), 16
    return ob, window, area, region, r3


def run():
    for name, body, kw in [
            ("click_lines", "One\nTwo lines\n\n  and a longer\nend ", dict(align_x="CENTER", size=1.2)),
            ("click_wrapped", LOREM, dict(boxes=[(0.4, 0, 6, 9)], align_x="JUSTIFY", styles=[(0, 0, [0, 1, 12, 8, 0][i // 13]) for i in range(61)])),
            ("click_boxes", LOREM, dict(boxes=[(-3, 1, 4, 2), (3, 0, 4, 3), (-2, -4, 7, 2)], space_line=1.2)),
            ("click_scaled", LOREM, dict(boxes=[(0, 0, 5, 1.6)], overflow="SCALE", align_y="CENTER")),
            ("click_marks", "e\u0301x\u0323\u0308 y\u0301", dict(shear=0.2, size=2)),
            ("click_curved", "Around\nit goes", dict(path=path("POLY", [(0, 0, 0), (2, 1.5, 0), (4, 0.5, 0.4), (7, 2, 0)], False), size=0.8)),
            ("click_empty", "", {})]:
        ob, window, area, region, r3 = scene_of(name, body, **kw)
        for _ in range(4):
            yield
        ef = edit_font(ob)
        r = random.Random(name)
        points, found = [], []
        for k in range(150 if body else 3):
            x, y = r.randrange(20, region.width - 20), r.randrange(20, region.height - 20)
            if k % 3:
                x, y = region.width // 2 + r.randrange(-260, 260), region.height // 2 + r.randrange(-160, 160)
            at = dict(x=region.x + x, y=region.y + y)
            ef.pos = 0
            for kind, value in (("MOUSEMOVE", "NOTHING"), ("LEFTMOUSE", "PRESS"), ("LEFTMOUSE", "RELEASE")):
                window.event_simulate(type=kind, value=value, **at)
                yield
            yield
            p = region_2d_to_location_3d(region, r3, (x, y), (0, 0, 0))
            points += [p.x, p.y]
            found.append(edit_font(ob).pos)
        w.f("points", points)
        w.i("found", found)
        print(name, len(set(found)), "different places", flush=True)
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.object.mode_set(mode="OBJECT")
        yield
    w.close()


steps = run()


def tick():
    try:
        next(steps)
        return 0.001
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    sys.stdout.flush()
    os._exit(0)


bpy.app.timers.register(tick, first_interval=1)
