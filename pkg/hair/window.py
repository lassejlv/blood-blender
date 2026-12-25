# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs the brushes of hair sculpt mode, and operators that follow the mouse, in the real Blender, on a screen that only
exists in memory.

A case holds what oracle.py says, and:
    view     a name in views.json, which has the size of the region and the matrices of the view
    brush    properties of the brush, those of curves_sculpt_settings under "settings"
    tool     the brush, when the feature does not name it
    stroke   where the mouse goes and the brush paints, in pixels of the region from the lower left corner
    before   operators that run first, with their properties
    random   the number that Blender gets where it asks for a random one, see fixed_random.c. The port gets seed, which is
             what Blender makes of it: the first number of a Mersenne Twister.
    keys     keys that are held from the moment the button is down, for the pen
    toggle   "SMOOTH" or "INVERT" for a stroke with Shift or Ctrl held
"python3 pkg/hair/window.py" writes views.json.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIEWS = {"front": ("ORTHO", (0.7071068, 0.7071068, 0, 0), (0, 0, 1), 6), "side": ("ORTHO", (0.8, 0.5, 0.2, 0.27), (0.2, 0.1, 0.8), 7),
         "deep": ("PERSP", (0.8, 0.5, 0.2, 0.27), (0.2, 0.1, 0.8), 7)}


CLIP = (0.5, 40)


def start(program, args, folder, random=None):
    command = [program, "--factory-startup", "--enable-event-simulate", "-t", "2", "--python-exit-code", "1", "-P", str(Path(__file__).resolve()), "--", *args]
    if sys.platform == "linux":
        command = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24 -dpi 96", *command]
    env = {**os.environ, "XDG_RUNTIME_DIR": folder}
    if random is not None:
        library = os.path.join(folder, "fixed_random.so")
        subprocess.run(["cc", "-shared", "-fPIC", "-o", library, str(HERE / "fixed_random.c")], check=True)
        env.update(FIXED_RANDOM=str(random), LD_PRELOAD=library)
    return subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)


def run(case, w):
    """In the Blender that parity started, which has no window."""
    import bpy
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "answer.json"
        ran = start(bpy.app.binary_path, [json.dumps([case, sys.path[:4]]), str(out)], folder, case.get("random"))
        if not out.exists():
            raise RuntimeError(ran.stdout.decode(errors="replace")[-900:])
        answer = json.loads(out.read_text())
    return answer


def look(context, name):
    """The view of a name, and the region that shows it."""
    from mathutils import Quaternion
    area = max(context.screen.areas, key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == "WINDOW")
    r3d = area.spaces.active.region_3d
    kind, rotation, place, distance = VIEWS[name]
    r3d.view_perspective = kind
    r3d.view_rotation = Quaternion(rotation).normalized()
    r3d.view_location = place
    r3d.view_distance = distance
    # The line under the mouse starts and ends this far away, which decides how exact it is.
    area.spaces.active.clip_start, area.spaces.active.clip_end = CLIP
    return {"window": context.window, "area": area, "region": region}


def matrices(region, r3d):
    return {"width": region.width, "height": region.height, "perspective": r3d.is_perspective, "clip_start": CLIP[0], "clip_end": CLIP[1], "window": [x for row in r3d.window_matrix for x in row],
            "view": [x for row in r3d.view_matrix for x in row]}


def write_views():
    import bpy
    out = {}
    for name in VIEWS:
        at = look(bpy.context, name)
        yield
        yield
        out[name] = matrices(at["region"], at["area"].spaces.active.region_3d)
    return out


def the_brush(context, case):
    brush = context.tool_settings.curves_sculpt.brush
    # Otherwise they come from the settings that all brushes share.
    brush.use_unified_size = brush.use_unified_strength = False
    brush.size = 100
    brush.strength = 1
    brush.stroke_method = "DOTS"
    brush.curve_distance_falloff_preset = "SMOOTH"
    brush.use_pressure_size = brush.use_pressure_strength = False
    own = {"add_amount": 1, "points_per_curve": 8, "curve_length": 0.3, "curve_radius": 0.01, "use_length_interpolate": False, "use_radius_interpolate": False,
           "use_shape_interpolate": False, "use_point_count_interpolate": False, "density_mode": "AUTO", "density_add_attempts": 100, "minimum_distance": 0.1}
    for k, v in own.items():
        setattr(brush.curves_sculpt_settings, k, v)
    brush.use_frontface = False
    brush.curves_sculpt_brush_type = case.get("tool", "COMB") if case["feature"].startswith("op.") else case["feature"].split(".")[-1]
    for key, value in case.get("brush", {}).items():
        if key == "settings":
            for k, v in value.items():
                setattr(brush.curves_sculpt_settings, k, v)
        else:
            setattr(brush, key, value)
    return brush


def catcher(run):
    """An operator that waits for the button to go down and calls run then. Blender gives an operator that Python starts the
    event that came last, and the pen wants that to be the button. A simulated button does not reach the key maps."""
    import bpy

    class HAIR_OT_catch(bpy.types.Operator):
        bl_idname = "hair.catch"
        bl_label = "Catch"

        def invoke(self, context, event):
            context.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}

        def modal(self, context, event):
            if event.type == "LEFTMOUSE" and event.value == "PRESS":
                run()
                return {"FINISHED"}
            return {"RUNNING_MODAL"}

    bpy.utils.register_class(HAIR_OT_catch)


def paint(case):
    """What happens in the window. Each yield lets Blender handle its events."""
    import bpy
    import items
    import oracle
    context = bpy.context
    feature = case["feature"]
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    at = look(context, case["view"])
    with context.temp_override(**at):
        with open(case["shapes"]) as f:
            shapes = json.load(f)
        for spec in case.get("meshes", ()):
            oracle.add_mesh(spec)
        obs = [oracle.add(spec, shapes) for spec in case["objects"]]
        context.view_layer.objects.active = obs[0]
        for ob in obs if case["mode"] == "EDIT" else obs[:1]:
            ob.select_set(True)
        bpy.ops.object.mode_set(mode=case["mode"])
        for op, props in case.get("before", ()):
            module, name = op.split(".")
            getattr(getattr(bpy.ops, module), name)(**props)
    pen = feature == "op.curves.pen"
    if pen:
        catcher(lambda: bpy.ops.curves.pen("INVOKE_DEFAULT", **case["props"]))
    yield
    yield
    with open(case["views"]) as f:
        want = json.load(f)[case["view"]]
    if matrices(at["region"], at["area"].spaces.active.region_3d) != want:
        raise RuntimeError("the view is not that of views.json")
    context.scene.cursor.location = case.get("cursor", (0, 0, 0))
    for key, value in case.get("paint", {}).items():
        setattr(context.scene.tool_settings.curve_paint_settings, key, value)
    if case["mode"] == "SCULPT_CURVES":
        brush = the_brush(context, case)
    yield
    before = oracle.everything(oracle.Plain(), case.get("forget_unused"))
    places = [(at["region"].x + x, at["region"].y + y) for x, y in case["stroke"]]
    mouse = lambda kind, value, p: context.window.event_simulate(type=kind, value=value, x=p[0], y=p[1])
    mouse("MOUSEMOVE", "NOTHING", places[0])
    yield
    yield
    with context.temp_override(**at):
        painting = feature.startswith("brush.") or feature.endswith("brush_stroke")
        if pen:
            answer = bpy.ops.hair.catch("INVOKE_DEFAULT")
        elif not painting:
            module, name = feature[3:].split(".")
            answer = getattr(getattr(bpy.ops, module), name)("INVOKE_DEFAULT", **case.get("props", {}))
        toggle = case.get("toggle")
        if painting:
            answer = bpy.ops.sculpt_curves.brush_stroke("INVOKE_DEFAULT", mode="INVERT" if toggle == "INVERT" else "NORMAL", brush_toggle="SMOOTH" if toggle == "SMOOTH" else "None")
    if not answer & {"RUNNING_MODAL", "FINISHED"}:
        raise RuntimeError("the operator answered %s" % sorted(answer))
    yield
    drawing = pen or feature == "op.curves.draw"
    if drawing:
        mouse("LEFTMOUSE", "PRESS", places[0])
        yield
    for key in case.get("keys", ()):
        mouse(key, "PRESS", places[0])
        yield
    for p in places[1:]:
        mouse("MOUSEMOVE", "NOTHING", p)
        yield
    if "RUNNING_MODAL" in answer:
        if not painting and not drawing:
            mouse("LEFTMOUSE", "PRESS", places[-1])
            yield
        mouse("LEFTMOUSE", "RELEASE", places[-1])
    yield
    yield
    out = oracle.everything(oracle.Plain(), case.get("forget_unused"))
    changed = out != before
    if feature.endswith("min_distance_edit"):
        distance = brush.curves_sculpt_settings.minimum_distance
        out["minimum distance"] = items.values([distance], oracle.Plain(), 1)
        changed = distance != case["brush"]["settings"]["minimum_distance"]
    return {"out": out, "changed": changed}


def main():
    import bpy
    task, answer = json.loads(sys.argv[-2]), Path(sys.argv[-1])
    if task:
        case, paths = task
        sys.path[:0] = [str(HERE), *paths]
    bpy.context.preferences.view.show_splash = False
    doing = paint(case) if task else write_views()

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
    if "--" in sys.argv:
        main()
    else:
        with tempfile.TemporaryDirectory() as folder:
            print(start(os.environ.get("BLENDER") or shutil.which("blender") or os.path.expanduser("~/blender/blender"), ["null", str(HERE / "views.json")], folder).stdout.decode()[-300:])
