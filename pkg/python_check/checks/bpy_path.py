# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = """
import bpy, os, tempfile
P = bpy.path
top = tempfile.mkdtemp()
os.makedirs(top + "/pack/Sub"); [open(top + "/" + n, "w").close() for n in ("one.py", "two.txt", "pack/__init__.py", "pack/Sub/File.TXT", "_three.py", "bad-name.py")]
cut = lambda x: x.replace(top, "TOP") if isinstance(x, str) else [cut(y) for y in x]
"""
CASES = {
    "abspath": """
P.abspath("//a/b"), P.abspath("/x/y"), P.abspath("//a", start="/s"), P.abspath(b"//a", start=b"/s")
P.abspath("//../a", start="/s/t")
P.abspath(3)
""",
    "basename": """
P.basename("/a/b.c"), P.basename("//b.c"), P.basename("//"), P.basename("a/"), P.basename(b"//b")
""",
    "clean_name": """
P.clean_name("a b/c"), P.clean_name("a.b", replace="-"), P.clean_name("æøå!?"), P.clean_name("")
P.clean_name("a b", replace="xy")
""",
    "display_name": """
P.display_name("foo_bar.py"), P.display_name("foo_bar.py", has_ext=False), P.display_name("FooBar"), P.display_name("_foo_bar-x"), P.display_name("foo_colon_bar", title_case=False)
P.display_name("UPPER_case.blend"), P.display_name("a_plus_b"), P.display_name("a_slash_b")
""",
    "display_name_from_filepath": """
P.display_name_from_filepath("/a/foo_bar.blend"), P.display_name_from_filepath("x")
""",
    "display_name_to_filepath": """
P.display_name_to_filepath("Foo: Bar/x"), P.display_name_to_filepath("A+B")
""",
    "ensure_ext": """
P.ensure_ext("a", ".b"), P.ensure_ext("a.B", ".b"), P.ensure_ext("a.B", ".b", case_sensitive=True), P.ensure_ext("a.tar", ".tar.gz"), P.ensure_ext("", ".x")
""",
    "extensions_audio": "sorted(P.extensions_audio), type(P.extensions_audio).__name__",
    "extensions_image": "sorted(P.extensions_image)",
    "extensions_movie": "sorted(P.extensions_movie)",
    "is_autoexec": """
P.is_autoexec("/tmp/", skip_overrides=True), P.is_autoexec(b"/tmp/", skip_overrides=True), P.is_autoexec("/tmp/x.blend", skip_overrides=True, strip_filename=True, canonicalize=True)
P.is_autoexec("")
P.is_autoexec(3)
P.is_autoexec("/a", True)
""",
    "is_subdir": """
P.is_subdir("/a/b", "/a"), P.is_subdir("/a", "/a/b"), P.is_subdir("/ab", "/a"), P.is_subdir("/a/../b", "/a")
""",
    "module_names": """
sorted(cut(x) for x in P.module_names(top))
sorted(cut(x) for x in P.module_names(top, recursive=True, package="p"))
""",
    "native_pathsep": """
P.native_pathsep("a/b\\\\c"), P.native_pathsep("//a/b"), P.native_pathsep(b"a/b")
""",
    "reduce_dirs": """
sorted(P.reduce_dirs(["/a", "/a/b", "/c", "/c/", "/d/e", "/d/e/f"]))
""",
    "relpath": """
P.relpath("/a/b", start="/a"), P.relpath("/a/b", start="/a/c/d"), P.relpath("//x"), P.relpath(b"/a/b", start=b"/a")
P.relpath("/a/b")
""",
    "resolve_ncase": """
cut(P.resolve_ncase(top + "/PACK/sub/file.txt")), cut(P.resolve_ncase(top + "/none/x")), cut(P.resolve_ncase(top + "/pack/")), P.resolve_ncase("")
""",
}
