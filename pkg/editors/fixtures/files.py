# SPDX-License-Identifier: GPL-3.0-or-later
r"""Records what the operators of Blender's file browser do. It only has a folder to show in a window.

D=$(mktemp -d); mkdir $D/config; printf '[Bookmarks]\n[Recent]\n/usr/\n/etc/\n' > $D/config/bookmarks.txt
HOME=$D XDG_CURRENT_DESKTOP=GNOME BLENDER_USER_RESOURCES=$D xvfb-run -a -s "-screen 0 1280x800x24" \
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
ROOT = tempfile.mkdtemp(dir=os.environ["HOME"])
TRASH = os.path.join(os.environ["HOME"], ".local/share/Trash")
rows = {}
BASE = dict(show_hidden=False, filter_search="", use_filter=False, filter_glob="", sort_method="FILE_SORT_ALPHA",
            use_sort_invert=False, filename="", display_type="LIST_VERTICAL", recursion_level="NONE")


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
    shutil.rmtree(TRASH, ignore_errors=True)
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


def real(v):
    return ROOT + v[1:] if isinstance(v, str) and v.startswith("//") else v


def short(path):
    return path.replace(ROOT, "~")


def in_view(name):
    """Whether the row of a file is on screen, from how far the list is scrolled."""
    region = next(r for r in area().regions if r.type == "WINDOW")
    names = sorted((n for n in os.listdir(space().params.directory.decode()) if space().params.show_hidden or not n.startswith(".")),
                   key=lambda n: (not os.path.isdir(os.path.join(space().params.directory.decode(), n)), n))
    if name not in names:
        return False
    at = rows["top"] + rows["step"] * names.index(name) + region.view2d.region_to_view(0, region.height)[1] - rows["zero"]
    return 0 < at < region.height


def tell():
    p = space().params
    with override():
        selected = sorted(f.relative_path for f in bpy.context.selected_files or [])
        active = bpy.context.active_file
    disk = sorted(short(os.path.join(at, n)) + ("/" if n in folders else "")
                  for at, folders, files in os.walk(ROOT) for n in folders + files)
    return {
        "browser": items.text(["directory " + short(p.directory.decode()), "filename " + p.filename, "hidden %s" % p.show_hidden,
                               "active " + (active.relative_path if active else ""), "filter " + p.filter_search, "sort %s %s" % (p.sort_method, p.use_sort_invert),
                               "waits %s" % (space().active_operator is not None), "in view %s" % in_view(active.relative_path if active else ""), "bookmark %d" % space().bookmarks_active]),
        "selected": items.text(selected), "disk": items.text(disk),
        "trash": items.text(sorted(os.listdir(TRASH + "/files")) if os.path.isdir(TRASH) else []),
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
    if s[0] == "recent":
        return None
    if s[0] == "gone":
        shutil.rmtree(os.path.join(ROOT, s[1]))
        return None
    if s[0] == "put":
        with open(os.path.join(ROOT, s[1]), "w", encoding="utf-8"):
            pass
        yield from step(["refresh", {}])
        return None
    if s[0] == "ask":
        bpy.context.preferences.view.filebrowser_display_type = "SCREEN"
        with override():
            (bpy.ops.wm.save_as_mainfile if "save" in s else bpy.ops.image.open)("INVOKE_DEFAULT")
        for _ in range(8):
            yield
        yield from step(["select_bookmark", {"dir": "//"}])
        items.set_props(space().params, dict(BASE, filename=s[1]))
        yield
        yield
        return None
    if s[0] in ("mouse_execute", "sort_column_ui_context"):
        x, y = spot(s[1]["row"])
        region = next(r for r in area().regions if r.type == "WINDOW")
        x = {"Name": x, "Date Modified": region.x + region.width - 160, "Size": region.x + region.width - 40}[s[1].get("column", "Name")]
        mouse(x, y, "MOUSEMOVE", "NOTHING")
        yield
        yield
        with override():
            getattr(bpy.ops.file, s[0])("INVOKE_DEFAULT")
        yield
        yield
        return None
    if s[0] == "scroll":
        with override():
            bpy.ops.view2d.scroll_up(deltay=100000)
        yield
        return None
    if s[0] == "type":
        for letter in real(s[1]):
            window().event_simulate(type="A", value="PRESS", unicode=letter)
            window().event_simulate(type="A", value="RELEASE")
            yield
        window().event_simulate(type="RET", value="PRESS")
        window().event_simulate(type="RET", value="RELEASE")
        yield
        yield
        yield
        return None
    if s[0] == "bookmark":
        space().bookmarks_active = s[1]
        return None
    props = {k: real(v) for k, v in s[1].items()}
    if "rows" in props:
        a, b = props.pop("rows")
        region = next(r for r in area().regions if r.type == "WINDOW")
        (x, y0), (_, y1) = spot(a), spot(b)
        props.update(xmin=int(x - region.x), xmax=int(x - region.x + 50), ymin=int(y1 - region.y), ymax=int(y0 - region.y))
    with override():
        try:
            status = sorted(getattr(bpy.ops.file, s[0])("INVOKE_DEFAULT" if s[0] == "select_walk" else "EXEC_DEFAULT", **props))[0]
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
    region = next(r for r in area().regions if r.type == "WINDOW")
    rows["zero"] = region.view2d.region_to_view(0, region.height)[1]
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
            if space().active_operator:
                yield from step(["cancel", {}])
            items.set_props(space().params, BASE)
            while len(space().bookmarks):
                yield from step(["bookmark_delete", {"index": 0}])
            space().bookmarks_active = -1
            yield from step(["select_bookmark", {"dir": "//" + case.get("start", "")}])
            yield from step(["refresh", {}])
            yield from step(["select_all", {"action": "DESELECT"}])
            space().params.filename = ""
            for s in case.get("steps", []):
                yield from step(s)
            before = tell()
            status = []
            for _ in range(case.get("times", 1)):
                last = ["click", *case["click"]] if "click" in case else [check["feature"].split(".")[-1], case.get("props", {})]
                status.append((yield from step(last)) or "FINISHED")
            if "type" in case:
                yield from step(["type", case["type"]])
            out = tell()
            if check["feature"] == "op.file.reset_recent":
                before["recent"], out["recent"] = items.text(["/usr/", "/etc/"]), items.text([b.path for b in space().recent_folders])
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
