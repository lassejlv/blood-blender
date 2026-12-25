# SPDX-License-Identifier: GPL-3.0-or-later
"""Records what the operators of Blender's file browser do. It only has a folder to show in a window.

BLENDER_USER_RESOURCES=$(mktemp -d) xvfb-run -a -s "-screen 0 1280x800x24" \
    ~/blender/blender --factory-startup --enable-event-simulate -P files.py -- files.json
"""
import json
import os
import shutil
import sys
import tempfile
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(HERE, "../../../tools/parity/oracle")]
import oracle  # noqa: E402
import items  # noqa: E402

OUT = sys.argv[sys.argv.index("--") + 1]
ROOT = tempfile.mkdtemp()
rows = {}


def window():
    return bpy.context.window_manager.windows[0]


def area():
    return max((a for a in window().screen.areas), key=lambda a: a.width * a.height)


def space():
    return area().spaces.active


def override():
    a = area()
    return bpy.context.temp_override(window=window(), area=a, region=next(r for r in a.regions if r.type == "WINDOW"))


def make_tree(tree):
    for name in os.listdir(ROOT):
        path = os.path.join(ROOT, name)
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    for i, (name, body) in enumerate(tree.items()):
        path = os.path.join(ROOT, name)
        if name.endswith("/"):
            os.makedirs(path, exist_ok=True)
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        os.utime(path, (1000000000 + 100 * i, 1000000000 + 100 * i))


def mouse(x, y, kind, value, **mods):
    window().event_simulate(type=kind, value=value, x=int(x), y=int(y), **mods)


def spot(row):
    region = next(r for r in area().regions if r.type == "WINDOW")
    return region.x + 60, region.y + region.height - rows["top"] - rows["step"] * row


def short(path):
    return path.replace(ROOT, "~")


def tell():
    p = space().params
    with override():
        selected = sorted(f.relative_path for f in bpy.context.selected_files or [])
        active = bpy.context.active_file
    disk = sorted(short(os.path.join(at, n)) + ("/" if n in folders else "")
                  for at, folders, files in os.walk(ROOT) for n in folders + files)
    return {
        "browser": items.text(["directory " + short(p.directory.decode()), "filename " + p.filename, "hidden %s" % p.show_hidden,
                               "active " + (active.relative_path if active else ""), "bookmark %d" % space().bookmarks_active]),
        "selected": items.text(selected), "disk": items.text(disk),
        "bookmarks": items.text([short(b.path) for b in space().bookmarks])}


def click(name, order, mods):
    x, y = spot(order.index(name) if name in order else len(order) + 3)
    mouse(x, y, "MOUSEMOVE", "NOTHING")
    yield
    held = {m: True for m in mods}
    mouse(x, y, "LEFTMOUSE", "PRESS", **held)
    mouse(x, y, "LEFTMOUSE", "RELEASE", **held)
    yield
    yield


def step(s):
    if s[0] == "click":
        yield from click(s[1], s[2], s[3:])
        return None
    if s[0] == "set":
        items.set_props(space().params, s[1])
        yield
        yield
        return None
    if s[0] == "bookmark":
        space().bookmarks_active = s[1]
        return None
    props = {k: v.replace("//", ROOT + "/") if isinstance(v, str) else v for k, v in s[1].items()}
    if "rows" in props:
        a, b = props.pop("rows")
        region = next(r for r in area().regions if r.type == "WINDOW")
        (x, y0), (_, y1) = spot(a), spot(b)
        props.update(xmin=int(x - region.x), xmax=int(x - region.x + 50), ymin=int(y1 - region.y), ymax=int(y0 - region.y))
    with override():
        try:
            status = sorted(getattr(bpy.ops.file, s[0])(**props))[0]
        except RuntimeError:
            status = "ERROR"
    yield
    yield
    return status


def calibrate():
    """Finds the rows of the list by clicking down from the top."""
    make_tree({"f%d" % i: "" for i in range(6)})
    yield from step(["select_bookmark", {"dir": "//"}])
    rows.update(top=0, step=1)
    seen = {}
    for down in range(2, 140, 4):
        x, y = spot(down)
        mouse(x, y, "MOUSEMOVE", "NOTHING")
        yield
        mouse(x, y, "LEFTMOUSE", "PRESS")
        mouse(x, y, "LEFTMOUSE", "RELEASE")
        yield
        yield
        with override():
            f = bpy.context.active_file
        if f:
            seen.setdefault(f.relative_path, []).append(down)
    middle = [sum(seen["f%d" % i]) / len(seen["f%d" % i]) for i in range(4)]
    rows.update(step=(middle[3] - middle[0]) / 3, top=middle[0])
    print("rows", rows, seen)


def record():
    area().ui_type = "FILES"
    yield
    yield
    yield from calibrate()
    found = {}
    with open(os.path.join(HERE, "../parity.json"), encoding="utf-8") as f:
        checks = [c for c in json.load(f)["checks"] if c["feature"].startswith("op.file.")]
    for check in checks:
        for case in check["cases"]:
            case = {**check.get("case", {}), **case, "feature": check["feature"]}
            make_tree(case.get("tree", {}))
            items.set_props(space().params, dict(show_hidden=False, filter_search="", use_filter=False, filter_glob="",
                                                 sort_method="FILE_SORT_ALPHA", use_sort_invert=False, filename=""))
            while len(space().bookmarks):
                yield from step(["bookmark_delete", {"index": 0}])
            space().bookmarks_active = -1
            yield from step(["select_bookmark", {"dir": "//" + case.get("start", "")}])
            yield from step(["select_all", {"action": "DESELECT"}])
            space().params.filename = ""
            for s in case.get("steps", []):
                yield from step(s)
            before = tell()
            status = []
            for _ in range(case.get("times", 1)):
                last = ["click", *case["click"]] if "click" in case else [check["feature"].split(".")[-1], case.get("props", {})]
                status.append((yield from step(last)) or "FINISHED")
            out = tell()
            changed = before != out
            out["status"] = items.text(status)
            found[oracle.key_of(case)] = {"out": out, "changed": changed}
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join("%s: %s" % (json.dumps(k, ensure_ascii=False), json.dumps(v, ensure_ascii=False)) for k, v in found.items()) + "\n}\n")


def run():
    try:
        yield from record()
    except Exception:
        import traceback
        traceback.print_exc()
    shutil.rmtree(ROOT)
    bpy.ops.wm.quit_blender()
    yield


going = run()


def tick():
    next(going, None)
    return 0.06


bpy.app.timers.register(tick, first_interval=1.0)
