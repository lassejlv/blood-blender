# SPDX-License-Identifier: GPL-3.0-or-later
"""An index of Blender's source: every function, the names it uses, and what reaches what.

This is a reader of braces and names, not a compiler. It is right about where a function is and
what it mentions, and it guesses which of several functions with one name is meant (the same file
first, then a public one). That is enough to say which files implement a feature and roughly how
much code that is.
"""
import ast
import bisect
import multiprocessing
import os
import re

C_ROOTS = ("source/blender", "source/creator", "intern")
C_EXT = (".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".mm", ".glsl", ".osl")
PY_ROOTS = ("scripts/startup", "scripts/modules", "scripts/addons_core", "scripts/freestyle",
            "scripts/presets/keyconfig", "intern/cycles/blender/addon")
SKIP_DIRS = {"tests", "test", "__pycache__", "wheels", "gtests"}

TOKEN = re.compile(
    r'//[^\n]*|/\*.*?\*/|R"(\w*)\(.*?\)\1"|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|'
    r"^[ \t]*#[ \t]*(\w*)(?:[^\n\\]|\\.|\\\n)*|[{};]",
    re.S | re.M,
)
COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/|^[ \t]*#(?:[^\n\\]|\\.|\\\n)*", re.S | re.M)
STRING = re.compile(r'"((?:\\.|[^"\\\n])*)"')
IDENT = re.compile(r"[A-Za-z_]\w{2,}")
CALL = re.compile(r"([A-Za-z_]\w{2,})\s*(?:<[\w\s:,*&<>]*>)?\s*\(")
METHOD = re.compile(r"(?:\.|->)\s*([A-Za-z_]\w{2,})\s*(?:<[\w\s:,*&<>]*>)?\s*\(")
ONE_NAME = re.compile(r"[A-Za-z_][\w.]{4,}\Z")
NAMESPACE = re.compile(r'(?:inline\s+)?(?:namespace\b|extern\s*(?:"C(?:\+\+)?")?\s*\Z)')
CLASS = re.compile(r"(?:template\s*<.*>\s*)?(?:typedef\s+)?(?:class|struct|union)\s+(?:[\w:]+\s*\([^)]*\)\s*)?(?:\w+\s+)*?([\w:]+)\s*(?:<[^{]*>)?\s*(?:final\s*)?(?::[^:].*)?\Z", re.S)
NOT_NAMES = {"if", "for", "while", "switch", "return", "sizeof", "alignas", "decltype", "noexcept",
             "requires", "__attribute__", "defined", "catch"}


def function_name(header):
    """The name in front of the first parenthesis that is not inside <>."""
    depth = 0
    for m in re.finditer(r"operator\s*[^\s\w(]+|->|[<>(]", header):
        t = m.group()
        if t == "<":
            depth += 1
        elif t == ">":
            depth = max(0, depth - 1)
        elif t == "(" and depth == 0:
            n = re.search(r"([\w:~]+)\s*\Z", header[: m.start()])
            if n and n.group(1) not in NOT_NAMES:
                return n.group(1)
    n = re.search(r"([\w:~]+)\s*\(", header)
    return n.group(1) if n and n.group(1) not in NOT_NAMES else None


BMESH_OP = re.compile(r'_op_(?:callf|initf|init|call_and_selectf|call_silentf|call_and_selectf)\s*\((?:[^";]*)"\s*(\w+)')


def names_in(code):
    """Identifiers, and strings that are one name (operator ids, shader functions, properties)."""
    code = COMMENT.sub(" ", code)
    strings = {s for s in STRING.findall(code) if ONE_NAME.match(s)}
    bmesh = {"bmo_%s_exec" % n for n in BMESH_OP.findall(code)}
    code = STRING.sub(" ", code)
    methods = set(METHOD.findall(code))
    calls = set(CALL.findall(METHOD.sub(" (", code))) | bmesh
    # A name that is not called can still be a callback, and those have an underscore in Blender.
    return calls, methods - calls, set(IDENT.findall(code)) - calls - methods, strings


def scan_c(args):
    root, path = args
    with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
        src = f.read()
    starts = [0] + [m.end() for m in re.finditer("\n", src)]
    out = []
    stack = []  # (kind, name): N namespace, C class, F function, O anything else
    saved = []
    last = 0
    outer = 0  # entries of the stack that are functions or data

    for m in TOKEN.finditer(src):
        t = m.group()
        c = t[0]
        if m.group(2) is not None:
            d = m.group(2)
            if d.startswith("if"):
                saved.append((list(stack), outer))
            elif d in ("else", "elif", "elifdef", "elifndef") and saved:
                stack, outer = list(saved[-1][0]), saved[-1][1]
            elif d == "endif" and saved:
                saved.pop()
            if outer == 0 and d != "endif":
                last = m.end()
            continue
        if c not in "{};" or len(t) > 1:
            continue
        if c == ";":
            if outer == 0:
                last = m.end()
            continue
        if c == "}":
            if stack:
                kind, name, at, head = stack.pop()
                if kind in "FO":
                    outer -= 1
                    if outer == 0 and name:
                        a = bisect.bisect_right(starts, at)
                        b = bisect.bisect_right(starts, m.start())
                        calls, methods, ids, strings = names_in(src[head: m.end()])
                        cls = [s[1] for s in stack if s[0] == "C"]
                        short = name.split("::")[-1]
                        owner = name.split("::")[-2] if "::" in name else (cls[-1] if cls else "")
                        header = src[head:at]
                        static = path.endswith((".c", ".cc", ".cpp")) and (
                            bool(re.search(r"\bstatic\b", header)) or any(s[:2] == ("N", "own") for s in stack))
                        out.append((short, owner, path, a, b - a + 1, static, kind,
                                    " ".join(ids), " ".join(strings), " ".join(calls), " ".join(methods)))
            if outer == 0:
                last = m.end()
            continue
        # an opening brace
        if outer:
            stack.append(("O", None, m.start(), last))
            outer += 1
            continue
        raw = src[last: m.start()]
        header = re.sub(r"\b(?:CCL|OSL|DEG|BVH)_NAMESPACE_(?:BEGIN|END)\b", " ", COMMENT.sub(" ", raw)).strip()
        head = last + (len(raw) - len(raw.lstrip()))
        if NAMESPACE.match(header):
            # Blender wraps a file's own functions in "namespace some_file_cc" or one without a name.
            n = re.search(r"namespace\s*([\w:]*)\s*\Z", header)
            own = bool(n) and (not n.group(1) or n.group(1).endswith("_cc"))
            stack.append(("N", "own" if own else "", m.start(), head))
        else:
            k = CLASS.match(header)
            if k:
                stack.append(("C", k.group(1).split("::")[-1], m.start(), head))
            else:
                d = re.search(r"([\w:]+)\s*(?:\[[^\]]*\]\s*)*=\s*(?:\w+)?\s*\Z", header)
                if d:
                    stack.append(("O", d.group(1), m.start(), head))
                elif re.match(r"(?:typedef\s+)?enum\b", header):
                    stack.append(("O", None, m.start(), head))
                else:
                    stack.append(("F", function_name(header), m.start(), head))
                outer += 1
        last = m.end()
    return path, src.count("\n") + 1, out


def scan_py(args):
    root, path = args
    with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
        src = f.read()
    out = []
    lines = src.count("\n") + 1
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return path, lines, out
    text = src.split("\n")
    body = []
    for node in tree.body:
        # The toolbar keeps each tool as a function inside a class that is only a group.
        if isinstance(node, ast.ClassDef) and node.name.startswith("_defs_"):
            body += node.body
        else:
            body.append(node)
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            body = "\n".join(text[node.lineno - 1: node.end_lineno])
            ops = {"%s_OT_%s" % (m.upper(), o) for m, o in
                   re.findall(r"\bops\.(\w+)\.(\w+)\s*\(", body)}
            ops |= {"%s_OT_%s" % (m.upper(), o) for m, o in
                    re.findall(r'''\boperator\w*\(\s*["'](\w+)\.(\w+)["']''', body)}
            ids = set()
            for n in ast.walk(node):
                if isinstance(n, ast.Name):
                    ids.add(n.id)
                elif isinstance(n, ast.Attribute):
                    ids.add(n.attr)
            ids.discard(node.name)
            out.append((node.name, "", path, node.lineno, node.end_lineno - node.lineno + 1,
                        False, "P", "", " ".join(ops), " ".join(ids), ""))
    return path, lines, out


class Index:
    def __init__(self, root):
        self.root = root
        c, py = [], []
        for tops, exts, into in ((C_ROOTS, C_EXT, c), (PY_ROOTS, (".py",), py)):
            for top in tops:
                for d, dirs, files in os.walk(os.path.join(root, top)):
                    dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
                    for f in sorted(files):
                        if f.endswith(exts) and not re.search(r"_tests?\.(cc|cpp|hh)$", f):
                            into.append((root, os.path.relpath(os.path.join(d, f), root)))
        with multiprocessing.get_context("fork").Pool() as pool:
            parts = pool.map(scan_c, c, chunksize=16) + pool.map(scan_py, py, chunksize=8)
        self.file_lines = {p: n for p, n, _ in parts}
        self.fns = [f for _, _, out in parts for f in out]
        self.by_name = {}
        self.by_class = {}
        self.by_file = {}
        self.by_string = {}
        for i, f in enumerate(self.fns):
            self.by_name.setdefault(f[0], []).append(i)
            if f[1]:
                self.by_class.setdefault(f[1], []).append(i)
            self.by_file.setdefault(f[2], []).append(i)
            for s in f[8].split():
                self.by_string.setdefault(s, []).append(i)
        self.mentions = None

    def resolve(self, name, path, called=True, method=False):
        """The functions a name in this file most likely means."""
        found = self.by_name.get(name)
        if not found:
            return ()
        if not called:
            found = [i for i in found if "_" in name and not self.fns[i][1]]
        here = [i for i in found if self.fns[i][2] == path]
        if here:
            return here if len(here) <= 8 else ()
        py = path.endswith(".py")
        out = [i for i in found if not self.fns[i][5] and (self.fns[i][6] == "P") == py]
        # A method can be called on anything, so its name alone says little.
        plain = [i for i in out if not self.fns[i][1]]
        out = out if method else plain or out
        if len(out) == 1 and not method:
            return out
        # Several have this name, or it is called on an object: only a close one is a safe guess.
        for near in (os.path.dirname(path) + "/", "/".join(path.split("/")[:3]) + "/"):
            close = [i for i in out if self.fns[i][2].startswith(near)]
            if close:
                return close if len(close) <= 2 else ()
        return ()

    def edges(self):
        """callers to callees, plus the operators each function names"""
        self.callees = []
        self.ops_used = []
        for f in self.fns:
            path = f[2]
            to, ops = set(), set()
            names = f[7].split()
            for n in f[9].split() + names + f[8].split():
                if "_OT_" in n:
                    ops.add(n)
            for n in f[9].split():
                if "_OT_" not in n:
                    to.update(self.resolve(n, path))
            for n in f[10].split():
                to.update(self.resolve(n, path, method=True))
            for n in names + f[8].split():
                if "_OT_" not in n:
                    to.update(self.resolve(n, path, called=False))
            if path.startswith("intern/cycles") or path.endswith("node_shader_tree.cc"):
                for n in names + f[9].split():
                    if n in self.by_class and len(self.by_class[n]) <= 40 and n.endswith("Node"):
                        to.update(self.by_class[n])
            self.callees.append(to)
            self.ops_used.append(ops)

    def mentioning(self, name, under=None, limit=60):
        """Functions and tables that name this constant."""
        if self.mentions is None:
            self.mentions = {}
            for i, f in enumerate(self.fns):
                for n in f[7].split() + f[9].split():
                    if n.isupper() or n[0] == "e" or n[0].isupper():
                        self.mentions.setdefault(n, []).append(i)
        out = [i for i in self.mentions.get(name, ()) if "makesrna" not in self.fns[i][2]
               and "/versioning_" not in self.fns[i][2]]
        if under:
            out = [i for i in out if self.fns[i][2].startswith(under)]
        return out if len(out) <= limit else []


def components(callees, roots):
    """Tarjan without recursion, over what the roots reach. Callees come before callers."""
    index, low, on, comp = {}, {}, set(), {}
    order, stack, n = [], [], 0
    for r in roots:
        if r in index:
            continue
        work = [(r, iter(sorted(callees[r])))]
        index[r] = low[r] = n
        n += 1
        stack.append(r)
        on.add(r)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = n
                    n += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(callees[w]))))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    group = []
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp[w] = len(order)
                        group.append(w)
                        if w == v:
                            break
                    order.append(group)
    return order, comp


def reach(index, entry_roots, doors):
    """For every function, the set of entries that reach it, as a bit mask.

    doors are the functions and tables a feature is registered with. Blender gets to them through
    a list of all features, which would make everything reach everything, so nobody else goes in.
    """
    for f, to in enumerate(index.callees):
        to -= doors
    mask = {}
    for bit, roots in enumerate(entry_roots):
        for r in roots:
            mask[r] = mask.get(r, 0) | (1 << bit)
    order, comp = components(index.callees, sorted(mask))
    masks = [0] * len(order)
    for c in range(len(order) - 1, -1, -1):
        m = masks[c]
        for f in order[c]:
            m |= mask.get(f, 0)
        masks[c] = m
        for f in order[c]:
            for t in index.callees[f]:
                if comp[t] != c:
                    masks[comp[t]] |= m
    return {f: masks[c] for f, c in comp.items()}
