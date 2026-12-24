# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the feature list: asks the real Blender what it has, reads its source for the rest.

    ~/blender/5.3/python/bin/python3.13 build.py [--blender ~/blender/blender] [--source ~/blender-src] [--out DIR]

Writes one JSON object per line, sorted by key, so a change shows as a small diff:
    features.jsonl   what counts
    excluded.jsonl   what does not, and by which rule (rules.py)
    structs.jsonl    the properties of data that several features share, by RNA name
    modules.jsonl    shared source modules, how many features need each
    summary.json     counts and versions
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy

import rules
import source

HERE = os.path.dirname(os.path.abspath(__file__))
OWN = 3  # A function that at most this many features reach belongs to them, and is not shared.
C_CALLBACK = re.compile(r"\bot->(exec|invoke|modal|ui)\s*=\s*([\w:]+|\[)")
DOORS = {"operator", "node", "modifier", "constraint", "fmodifier", "effect", "editor", "tool"}
WINDOW_OWN = re.compile(r"^(?:GPU_offscreen|GPU_framebuffer|DRW_draw|ED_view3d_draw_offscreen|ED_view3d_depth_override)")


def blender(args, script, *rest):
    cmd = [args.blender, "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", os.path.join(HERE, script), "--", *rest]
    return subprocess.run(cmd, capture_output=True, text=True)


def read_blender(args, tmp):
    raw = os.path.join(tmp, "raw.json")
    run = blender(args, "extract.py", raw)
    if run.returncode or not os.path.exists(raw):
        sys.exit("extract.py failed inside Blender:\n" + (run.stdout + run.stderr)[-4000:])
    found, polling, skip = os.path.join(tmp, "contexts.json"), os.path.join(tmp, "polling"), []
    while not os.path.exists(found):
        run = blender(args, "contexts.py", found, polling, *skip)
        with open(polling) as f:
            last = f.read().strip()
        if not os.path.exists(found):
            if not last or last in skip:
                sys.exit("contexts.py failed inside Blender:\n" + (run.stdout + run.stderr)[-4000:])
            skip.append(last)
    with open(raw, encoding="utf-8") as f:
        raw = json.load(f)
    with open(found, encoding="utf-8") as f:
        return raw, json.load(f), skip


class Source:
    """Answers the questions rules.py has about the source: where is it, is it used, is it shown."""

    def __init__(self, root, raw):
        self.root = root
        self.index = source.Index(root)
        self.index.edges()
        self.ops = {o["rna"]: o["id"] for o in raw["operators"]}
        self.text = {}
        self.enum_consts = {}
        started = set()
        for f in self.index.fns:
            if f[6] == "P":
                continue
            for s in f[8].split():
                if "_OT_" in s and s != f[0]:
                    started.add(s)
        shown = {}
        scripts = []
        for top in source.PY_ROOTS:
            for d, dirs, files in os.walk(os.path.join(root, top)):
                dirs.sort()
                scripts += [os.path.join(d, f) for f in sorted(files) if f.endswith(".py")]
        for path in scripts:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
            rel = os.path.relpath(path, root)
            text = re.sub(r"bl_idname\s*=\s*[\"'][\w.]+[\"']", "", text)
            for a, b in re.findall(r"[\"'](\w+)\.(\w+)[\"']", text) + re.findall(r"\bops\.(\w+)\.(\w+)", text):
                started.add("%s_OT_%s" % (a.upper(), b))
            for s in set(re.findall(r"[\"'](\w+)[\"']", text)):
                shown.setdefault(s, set()).add(rel)
        self.started, self.shown_in = started, shown
        self.notices = {m for path in self.under("source/blender/nodes/") for m in self.deprecated_nodes(path)}

    def read(self, path):
        if path not in self.text:
            try:
                with open(os.path.join(self.root, path), encoding="utf-8", errors="replace") as f:
                    self.text[path] = f.read()
            except OSError:
                self.text[path] = ""
        return self.text[path]

    def under(self, prefix):
        return [p for p in self.index.file_lines if p.startswith(prefix)]

    def deprecated_nodes(self, path):
        text = self.read(path)
        if "deprecation_notice =" not in text:
            return []
        return re.findall(r'node_type_base\(&ntype,\s*"(\w+)"', text)

    def node_deprecated(self, idname):
        return idname in self.notices

    def in_cycles(self, idname):
        return 'is_type("%s"_ustr)' % idname in self.read("intern/cycles/blender/shader.cpp")

    def op_id(self, rna):
        return self.ops.get(rna) or "%s.%s" % (rna.split("_OT_")[0].lower(), rna.split("_OT_")[1])

    def started_somewhere(self, o):
        return o["rna"] in self.started

    def shown(self, prop):
        """Is a setting drawn by a panel, in Python or by one of the C++ templates?"""
        if any(p.startswith(("scripts/startup/bl_ui/", "intern/cycles/blender/addon/ui")) for p in self.shown_in.get(prop, ())):
            return True
        return any(self.index.fns[i][2].startswith("source/blender/editors/")
                   for i in self.index.by_string.get(prop, ()))

    def python(self, path, name):
        path = "scripts/" + path.split("scripts/", 1)[-1]
        path = path.replace("scripts/addons_core/cycles/", "intern/cycles/blender/addon/")
        here = self.index.by_file.get(path, [])
        return [i for i in here if self.index.fns[i][0] == name] or here

    def operator(self, o):
        """Where an operator is defined and what it can do without a window."""
        ix = self.index
        if o.get("python"):
            calls = o["calls"]
            return {"roots": self.python(o["python"]["file"], o["python"]["class"]), "exec": "execute" in calls,
                    "invoke": "invoke" in calls, "modal": "modal" in calls}
        roots = [i for i in ix.by_name.get(o["rna"], ()) if ix.fns[i][6] == "F"]
        if not roots:
            roots = [i for i in ix.by_string.get(o["rna"], ()) if re.search(r"_ot_|_OT_|^WM_|operatortypes|^ED_", ix.fns[i][0])][:1]
        if not roots:
            for path in self.under("source/blender/nodes/"):
                if '"%s"' % o["rna"] in self.read(path) and path.endswith(".hh"):
                    return {"roots": ix.by_file.get(path, []), "template": True, "exec": True}
            return {"roots": [], "exec": False}
        f = ix.fns[roots[0]]
        body = "\n".join(self.read(f[2]).split("\n")[f[3] - 2: f[3] + f[4]])
        for i in ix.callees[roots[0]]:  # Some share a helper that fills in the callbacks.
            g = ix.fns[i]
            if g[2] == f[2] and "wmOperatorType" in g[9].split() + g[7].split():
                body += "\n".join(self.read(g[2]).split("\n")[g[3] - 2: g[3] + g[4]])
        calls = {}
        for k, name in C_CALLBACK.findall(body):
            calls.setdefault(k, name)
        by_name = any("idname" in ix.fns[t][k].split() for c in calls.values() for i in ix.resolve(c, f[2])
                      for t in {i, *ix.callees[i]} for k in (7, 8, 9) if t == i or ix.fns[t][2].rsplit("/", 1)[0] == f[2].rsplit("/", 1)[0])
        code = {"roots": roots, "exec": "exec" in calls, "invoke": "invoke" in calls, "modal": "modal" in calls}
        real = sorted((k, n) for k, n in calls.items() if k != "ui")
        if any(k != "invoke" for k, _ in real) and all(n != "[" for _, n in real) and not by_name:
            code["callbacks"] = (f[2], tuple(real))
        return code

    def node(self, idname):
        ix = self.index
        roots = [i for i in ix.by_string.get(idname, ()) if re.search(r"register|^node_type|_type$", ix.fns[i][0])
                 and "/nodes/" in ix.fns[i][2]]
        # Cycles translates each node in one long chain of ifs.
        path = "intern/cycles/blender/shader.cpp"
        m = re.search(r'is_type\("%s"_ustr\)\) \{(.*?)\n  \}' % idname, self.read(path), re.S)
        if m:
            for name in sorted(set(re.findall(r"create_node<(\w+)>", m.group(1)))):
                roots += ix.by_class.get(name, [])
        if not roots:  # The texture nodes come out of a macro.
            for path in self.under("source/blender/nodes/"):
                if re.search(r'"%s"|\b%s\b' % (idname, idname), self.read(path)) and "/nodes/node_" in path:
                    return self.index.by_file.get(path, [])
        return roots

    def constants(self, file):
        """In Blender's RNA files: the C name behind each identifier of an enum."""
        if file not in self.enum_consts:
            found = {}
            text = re.sub(r"/\*.*?\*/|//[^\n]*", " ", self.read("source/blender/makesrna/intern/" + file), flags=re.S)
            for c, ident in re.findall(r'\{\s*(?:int\(|\(int\))?\s*([A-Za-z_][\w:]*)\)?\s*,\s*"(\w+)"\s*,', text):
                found.setdefault(ident, []).append(c)
            self.enum_consts[file] = found
        return self.enum_consts[file]

    PREFIX = {
        "strip": ("STRIP_TYPE_",), "strip_modifier": ("eSeqModifierType_",), "fmodifier": ("FMODIFIER_",),
        "force": ("PFIELD_",), "format": ("R_IMF_IMTYPE_",), "mode": ("CTX_MODE_",), "light": ("LA_",),
        "brush.sculpt": ("SCULPT_BRUSH",), "brush.vertex": ("VPAINT_BRUSH",), "brush.weight": ("WPAINT_BRUSH",),
        "brush.image": ("IMAGE_PAINT_BRUSH",), "brush.gpencil": ("GPAINT_BRUSH",),
        "brush.gpencil_sculpt": ("GPSCULPT_BRUSH",), "brush.gpencil_vertex": ("GPVERTEX_BRUSH",),
        "brush.gpencil_weight": ("GPWEIGHT_BRUSH",), "brush.curves_sculpt": ("CURVES_SCULPT_BRUSH",),
        "object": ("OB_",), "rigid_constraint": ("RBC_TYPE_",), "boid_rule": ("eBoidRuleType_",), "texture": ("TEX_",),
        "lightprobe": ("LIGHTPROBE_TYPE",), "camera": ("CAM_",),
    }

    def constant(self, file, ident, kind):
        found = self.constants(file).get(ident, [])
        want = self.PREFIX.get(kind)
        if want:
            found = [c for c in found if c.split("::")[-1].startswith(want)] or found
        out = []
        for c in dict.fromkeys(found):
            out += self.index.mentioning(c.split("::")[-1], limit=150)
            if out:
                break
        if kind not in {"constraint", "fmodifier", "effect"}:
            return out
        # These have a table of callbacks each. Bones solve their constraints elsewhere.
        return [i for i in out if self.index.fns[i][6] == "O" and self.index.fns[i][4] < 40
                or self.index.fns[i][2].startswith(("source/blender/ikplugin/", "source/blender/blenkernel/intern/armature"))]

    def modifier(self, ident, file="rna_modifier.cc", table="modifierType_"):
        for c in self.constants(file).get(ident, []):
            name = re.sub("^e(?:Modifier|ShaderFx)Type_", "", c.split("::")[-1])
            out = self.index.by_name.get(table + name)
            if out:
                return out
        return []

    CODEC = {"JPEG": "jpeg", "TARGA": "targa", "TARGA_RAW": "targa", "HDR": "hdr", "JPEG2000": "jp2", "CINEON": "cineon",
             "DPX": "dpx", "OPEN_EXR": "openexr/openexr_api", "OPEN_EXR_MULTILAYER": "openexr/openexr_api"}

    def codec(self, ident):
        name = self.CODEC.get(ident, ident.lower())
        return self.files("imbuf/intern/format_" + name, "imbuf/intern/" + name, "imbuf/intern/cineon/" + name)

    def linestyle(self, name):
        kind, rest = name.replace("LineStyle", "").split("Modifier_")
        ix = self.index
        words = {re.sub("^(2D)(.*)$", r"\2\1", rest).replace("_", "").lower(), "" if kind == "Geometry" else kind.lower()}
        out = [i for i in ix.by_name.get("apply_%s_modifiers" % kind.lower(), ())]
        for i in ix.by_file.get("scripts/freestyle/modules/parameter_editor.py", []):
            if all(w in ix.fns[i][0].lower() for w in words):
                out.append(i)
        return out or self.files("freestyle/intern/stroke/BasicStrokeShaders")

    def like(self, prefix, word):
        """The functions in these files with this word in their name."""
        return [i for i in self.files(prefix) if word in self.index.fns[i][0].lower()]

    def named(self, *names):
        return [i for n in names for i in self.index.by_name.get(n, ())]

    def files(self, *prefixes):
        out = []
        for p in prefixes:
            for top in ("", "source/blender/"):
                for path in self.under(top + p):
                    out += self.index.by_file.get(path, [])
        return out

    def editor(self, space):
        ix = self.index
        for c in self.constants("rna_space.cc").get(space, []):
            for i in ix.mentioning(c, limit=10 ** 6):
                if "spacetype" in ix.fns[i][0]:
                    return [i]
        return []

    def tool(self, t):
        ix = self.index
        path = "scripts/startup/bl_ui/space_toolsystem_toolbar.py"
        names = []
        if t["gizmo"]:
            names = list(ix.by_name.get(t["gizmo"], ()))
        lines = self.read(path).split("\n")
        for n, line in enumerate(lines):
            if '"%s"' % t["id"] in line:
                names += [i for i in ix.by_file.get(path, ()) if ix.fns[i][3] <= n + 1 < ix.fns[i][3] + ix.fns[i][4]]
        return names or self.named("generate_from_brushes")

    def setting(self, name, rna, cycles):
        ix = self.index
        if cycles:
            out = [i for i in ix.by_string.get(name, ()) if ix.fns[i][2].startswith("intern/cycles/")]
            return out or [i for p in self.under("intern/cycles/blender/addon/") for i in ix.by_file[p]
                           if name in ix.fns[i][9].split() and not p.endswith("ui.py")]
        for path in self.under("source/blender/makesrna/intern/"):
            text = self.read(path)
            at = text.find('RNA_def_struct(brna, "%s"' % rna)
            if at < 0 and rna in {"SceneEEVEE", "ViewLayer", "BakeSettings", "RenderSettings"}:
                at = 0 if path.endswith("rna_scene.cc") else -1
            if at < 0:
                continue
            m = re.search(r'RNA_def_property\(\s*srna, "%s".*?;\s*RNA_def_property_\w+_sdna\(\s*prop,\s*nullptr,\s*"([\w.\[\]]+)"(?:,\s*([\w:]+))?\)' % name, text[at:], re.S)
            if m:
                flag = m.group(2)
                if flag and flag != "nullptr" and not flag.isdigit():
                    out = ix.mentioning(flag.split("::")[-1])
                    if out:
                        return out
                member = m.group(1).split(".")[-1].split("[")[0]
                out = [i for i, f in enumerate(ix.fns) if "makesrna" not in f[2] and "versioning" not in f[2]
                       and member in f[7].split()] if len(member) > 3 else []
                if len(out) > 25:
                    out = [i for i in out if ix.fns[i][2].startswith((
                        "source/blender/render/", "source/blender/imbuf/", "source/blender/draw/engines/", "intern/cycles/"))]
                return out if len(out) <= 40 else []
        return []

    def python_module(self, m):
        n = m["id"]
        if m["python"] and "scripts/modules" in "scripts/" + m["python"].split("scripts/")[-1]:
            return self.files("scripts/" + m["python"].split("scripts/")[-1])
        last = n.split(".")[-1]
        top = {"mathutils": "python/mathutils/", "bmesh": "python/bmesh/", "gpu": "python/gpu/", "imbuf": "python/generic/imbuf",
               "idprop": "python/generic/idprop", "blf": "python/generic/blf", "bl_math": "python/generic/bl_math",
               "freestyle": "freestyle/intern/python/"}
        head = n.split(".")[0]
        if head in top:
            base = top[head]
            if last == head:
                return self.files(base)
            return self.files(base + head + "_" + last, base + "gpu_py_" + last, base + "bmesh_py_" + last, base + "bmesh_" + last) or self.files(base)
        return self.files("python/intern/bpy_app_" + last, "python/intern/bpy_" + last) or self.files("python/intern/bpy.cc")


def module_of(path):
    path = re.sub(r"^source/", "", path)
    path = re.sub(r"^blender/", "", path)
    return re.sub(r"/(?:intern|include)/", "/", os.path.splitext(path)[0])


def measure(out, src):
    """Size, files and dependencies of every entry, from what its functions reach."""
    ix = src.index
    keys = sorted(out.entries)
    entries = [out.entries[k] for k in keys]
    doors = {f for e in entries if e["kind"] in DOORS for f in e.get("_roots", ())}
    for e in entries:
        if e["kind"] == "engine":
            e["_roots"] = [f for f in e["_roots"] if f not in doors]
    masks = source.reach(ix, [sorted(set(e.get("_roots", ()))) for e in entries], doors)
    fns = sorted(masks)
    width = (len(keys) + 7) // 8
    share = numpy.array([masks[f].bit_count() for f in fns], dtype=numpy.float64)
    lines = numpy.array([ix.fns[f][4] for f in fns], dtype=numpy.float64)
    size = numpy.zeros(len(keys))
    for a in range(0, len(fns), 4096):
        part = fns[a: a + 4096]
        bits = numpy.frombuffer(b"".join(masks[f].to_bytes(width, "little") for f in part), dtype=numpy.uint8)
        bits = numpy.unpackbits(bits.reshape(len(part), width), axis=1, bitorder="little")[:, : len(keys)]
        size += (lines[a: a + 4096] / share[a: a + 4096]) @ bits

    own = [[] for _ in keys]
    modules = {}
    for f in fns:
        m = masks[f]
        name = module_of(ix.fns[f][2])
        rec = modules.setdefault(name, [0, 0, 0])
        rec[0] |= m
        rec[1] += ix.fns[f][4]
        rec[2] += 1
        if m.bit_count() <= OWN:
            while m:
                low = m & -m
                own[low.bit_length() - 1].append(f)
                m ^= low
    everywhere = {n for n, r in modules.items() if r[0].bit_count() > len(keys) * 0.3}
    calls = {n: 0 for n in modules}
    for k, e in enumerate(entries):
        roots = set(e.pop("_roots", ()))
        needs = set(e.pop("_needs", ()))
        mine = set(own[k]) | roots
        files, shared = {}, {}
        for f in mine:
            path = ix.fns[f][2]
            files[path] = files.get(path, 0) + ix.fns[f][4]
            for o in ix.ops_used[f]:
                needs.add("op." + src.op_id(o))
            for t in ix.callees[f]:
                if t in mine or t not in masks:
                    continue
                name = module_of(ix.fns[t][2])
                shared[name] = shared.get(name, 0) + 1
        home = {ix.fns[f][2] for f in roots}
        order = sorted(files, key=lambda p: (p not in home, -files[p], p))
        e["source"] = order[:12]
        e["symbols"] = sorted({ix.fns[f][0] for f in roots})[:6]
        e["lines"] = int(round(float(size[k])))
        e["size"] = "S" if e["lines"] < 100 else "M" if e["lines"] < 400 else "L" if e["lines"] < 1500 else "XL"
        mods = [n for n in sorted(shared, key=lambda n: (-shared[n], n)) if n not in everywhere and modules[n][1] >= 40]
        for n in mods:
            calls[n] += 1
        e["depends"] = [k2 for k2 in sorted(needs) if k2 in out.entries and k2 != e["key"]] + ["src:" + n for n in mods[:16]]
        if not e["source"]:
            e["lines"], e["size"] = 0, "?"
        # Drawing into a buffer of its own is what a check without a GPU cannot do.
        e["_gpu"] = any(WINDOW_OWN.match(ix.fns[t][0]) for f in mine
                        if "/nodes/" not in ix.fns[f][2] and "background" not in ix.fns[f][7].split() for t in ix.callees[f])
    table = [{"module": n, "features": r[0].bit_count(), "direct": calls[n], "lines": r[1], "functions": r[2],
              **({"everywhere": True} if n in everywhere else {})}
             for n, r in modules.items() if r[0].bit_count() > OWN]
    table.sort(key=lambda r: (-r["features"], r["module"]))
    return table


WINDOW_KINDS = {"editor", "mode", "tool", "keymap", "template", "interface"}
EEVEE_ONLY = {"node.ShaderNodeShaderToRGB", "node.ShaderNodeEeveeSpecular"}


def headless(out, contexts, crashed):
    """Can a check run this in a Blender without a window or a GPU?"""
    for e in out.entries.values():
        code = e.pop("_run", None)
        gpu = e.pop("_gpu")
        why = ""
        if e["kind"] == "operator":
            i = e["key"][3:]
            if i in contexts:
                e["context"] = contexts[i]
            if not code.get("exec"):
                why = "only runs from mouse and keyboard events"
            elif i in crashed:
                why = "its poll crashes Blender without a window"
            elif gpu:
                why = "draws on the GPU"
            elif i not in contexts:
                e["prepare"] = "not allowed in a plain scene: the check has to build what it works on"
        elif e["kind"] in WINDOW_KINDS:
            why = "part of the window"
        elif e["key"] in {"engine.BLENDER_EEVEE", "engine.BLENDER_WORKBENCH", "engine.HYDRA_STORM"} or e["key"].startswith(
                ("setting.eevee.", "setting.raytracing.", "setting.layer_eevee.", "setting.display.", "setting.shading.", "lightprobe.")):
            why = "draws on the GPU"
        elif e["kind"] == "effect" or e["key"] in EEVEE_ONLY:
            why = "draws on the GPU"
        elif e["kind"] == "python" and re.match(r"python\.(?:gpu|blf|gpu_extras)\b", e["key"]):
            why = "draws on the GPU"
        e["headless"] = not why
        if why:
            e["needs"] = why


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")


def tally(rows, field):
    out = {}
    for r in rows:
        out[r[field]] = out.get(r[field], 0) + 1
    return dict(sorted(out.items()))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--blender", default=os.path.expanduser("~/blender/blender"))
    p.add_argument("--source", default=os.path.expanduser("~/blender-src"))
    p.add_argument("--out", default=os.path.join(HERE, "data"))
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        raw, contexts, crashed = read_blender(args, tmp)
    src = Source(args.source, raw)
    out = rules.build(raw, src)
    modules = measure(out, src)
    headless(out, contexts, crashed)
    rows = [out.entries[k] for k in sorted(out.entries)]
    gone = sorted(out.excluded, key=lambda r: (r["key"], r["rule"]))
    os.makedirs(args.out, exist_ok=True)
    write(os.path.join(args.out, "features.jsonl"), rows)
    write(os.path.join(args.out, "excluded.jsonl"), gone)
    write(os.path.join(args.out, "modules.jsonl"), modules)
    used = {r.get("rna") for r in rows if not r.get("props")}
    write(os.path.join(args.out, "structs.jsonl"),
          [{"struct": k, "props": v} for k, v in sorted(raw["structs"].items()) if k in used])
    summary = {
        "blender": raw["version"], "hash": raw["hash"], "total": len(rows), "excluded": len(gone),
        "headless": sum(r["headless"] for r in rows), "lines": sum(r["lines"] for r in rows),
        "without_source": sum(not r["source"] for r in rows),
        "by_area": tally(rows, "area"), "by_kind": tally(rows, "kind"), "by_size": tally(rows, "size"),
        "excluded_by_rule": tally(gone, "rule"), "rules": rules.RULES,
    }
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("%d features, %d left out, %d can be checked without a window" % (len(rows), len(gone), summary["headless"]))


if __name__ == "__main__":
    main()
