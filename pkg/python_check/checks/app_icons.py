# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
SETUP = """
import bpy, os, struct, tempfile
I = bpy.app.icons
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e).replace(tempfile.gettempdir(), "T")
d = tempfile.mkdtemp(); p = os.path.join(d, "i.dat")
def put(b): open(p, "wb").write(b); return p
co = bytes((0, 0, 255, 0, 255, 255)); col = bytes(range(12))
"""
CASES = {
    "new_triangles": """
type(I.new_triangles((128, 128), co, col)).__name__, I.new_triangles((128, 128), co, col) != I.new_triangles((128, 128), co, col)
t(I.new_triangles, (128, 128), co, col[:-1]), t(I.new_triangles, (128, 128), co[:-1], col), I.new_triangles((300, 1), co, col) > 0, t(I.new_triangles, (1,), co, col), t(I.new_triangles), t(I.new_triangles, (1, 1), "ab", col), t(I.new_triangles, (1, 1), co, 3), t(I.new_triangles, 3, co, col), t(I.new_triangles, range=(9, 9), coords=co, colors=col) != 0
""",
    "new_triangles_from_file": """
type(t(I.new_triangles_from_file, put(b"VCO\\0" + bytes((128, 128, 0, 0)) + co + col))).__name__, t(I.new_triangles_from_file, put(b"VCX\\0" + bytes((128, 128, 0, 0)) + co + col)), t(I.new_triangles_from_file, put(b"VC")), t(I.new_triangles_from_file, "/nope/x.dat"), t(I.new_triangles_from_file), t(I.new_triangles_from_file, 3)
""",
    "release": """
i = I.new_triangles((128, 128), co, col); I.release(i), t(I.release, i), t(I.release, 1234567), t(I.release, "x"), t(I.release)
""",
}
