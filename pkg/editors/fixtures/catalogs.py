# SPDX-License-Identifier: GPL-3.0-or-later
r"""Records what Blender does with asset catalogs. Only an asset browser in a window has them.

BLENDER_USER_RESOURCES=$(mktemp -d) xvfb-run -a -s "-screen 0 1280x800x24" \
    ~/blender/blender --factory-startup -P catalogs.py -- catalogs.json
"""
import json
import os
import re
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


def area():
    return max(bpy.context.window_manager.windows[0].screen.areas, key=lambda a: a.width * a.height)


def ids_of(text):
    return {m[1]: m[0] for m in re.findall(r"^([0-9a-f-]{36}):([^:\n]*)", text, re.M)}


def record():
    found = {}
    with open(os.path.join(HERE, "../parity.json"), encoding="utf-8") as f:
        checks = [c for c in json.load(f)["checks"] if c["feature"].startswith("op.asset.catalog")]
    number = 0
    for check in checks:
        for case in check["cases"]:
            case = {**check.get("case", {}), **case, "feature": check["feature"]}
            number += 1
            folder = os.path.join(ROOT, str(number))
            os.mkdir(folder)
            path = os.path.join(folder, "blender_assets.cats.txt")
            known = {}

            def write(text):
                known.update(ids_of(text))
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)

            def read():
                if not os.path.exists(path):
                    return ""
                with open(path, encoding="utf-8") as f:
                    return f.read()

            if "file" in case:
                write(case["file"])
            area().ui_type = "VIEW_3D"
            yield
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "scene.blend"))
            yield
            area().ui_type = "ASSETS"
            yield
            yield
            area().spaces.active.params.asset_library_reference = "LOCAL"
            for _ in range(4):
                yield

            def step(s):
                name, props = s[0], dict(s[1]) if len(s) > 1 and isinstance(s[1], dict) else {}
                if name == "disk":
                    write(s[1])
                    return None
                if "path" in props:
                    props["catalog_id"] = known.get(props.pop("path"), "00000000-0000-0000-0000-000000000001")
                window = bpy.context.window_manager.windows[0]
                a = area()
                with bpy.context.temp_override(window=window, area=a, region=next(r for r in a.regions if r.type == "WINDOW")):
                    try:
                        status = sorted(getattr(bpy.ops.asset, name)(**props))[0]
                    except RuntimeError:
                        status = "ERROR"
                known.update(ids_of(read()))
                return status

            for s in case.get("steps", []):
                step(s)
                yield
            status = [step([check["feature"].split(".")[-1], case.get("props", {})]) for _ in range(case.get("times", 1))]
            yield
            active = area().spaces.active.params.catalog_id
            step(["catalogs_save"])
            yield
            text = read()
            given = ids_of(case.get("file", "") + "\n" + "\n".join(s[1] for s in case.get("steps", []) if s[0] == "disk"))
            back = {v: k for k, v in ids_of(text).items()}
            lines = [line if line[:36] in given.values() or not re.match(r"[0-9a-f-]{36}:", line) else "new" + line[36:] for line in text.split("\n")]
            found[oracle.key_of(case)] = {"out": {"file": items.text(lines), "active": items.text([back.get(active, "")]), "status": items.text(status),
                                                  "kept": items.text([str(os.path.exists(path + "~"))])}, "changed": "FINISHED" in status}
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
