# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
SETUP = """
import bpy, gc, os, tempfile, warnings
from bpy.utils import previews as V
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e).replace(tempfile.gettempdir(), "T")
d = tempfile.mkdtemp(); p = os.path.join(d, "i.png")
i = bpy.data.images.new("I", 64, 32, alpha=True); i.pixels = [v for y in range(32) for x in range(64) for v in (x / 64, y / 32, .5, 1)]; i.filepath_raw = p; i.file_format = "PNG"; i.save()
"""
CASES = {
    "new": """
c = V.new(); type(c).__name__, len(c), repr(c).split("[")[1], isinstance(c, dict), type(c) is V.ImagePreviewCollection; V.remove(c)
""",
    "ImagePreviewCollection": """
c = V.new(); a = c.new("a"); type(a).__name__, a.icon_id > 0, a.is_icon_custom, a.is_image_custom, a.icon_size[:], a.image_size[:], list(c), "a" in c, c["a"] == a
t(c.new, "a"), t(c.load, "a", p, "IMAGE"), t(c.load, "z", p, "NOPE"), t(c.load, 3, p, "IMAGE"), t(c.new), t(c.load)
b = c.load("b", p, "IMAGE"); b.image_size[:], b.icon_size[:], len(b.image_pixels), len(b.icon_pixels), b.icon_id != a.icon_id, sorted(c), len(c)
b.image_pixels_float[:8], b.image_pixels_float[-4:], b.icon_pixels_float[:], b.icon_pixels[:3]
a.icon_size = (2, 2); a.icon_pixels_float = [.25] * 16; a.icon_size[:], a.icon_pixels[:4], len(a.icon_pixels_float), a.is_icon_custom
q = c.load("q", os.path.join(d, "none.png"), "IMAGE"); q.image_size[:], q.icon_size[:]
c.pop("a") == a, "a" in c, repr(c).split("[")[1]
c.clear(), len(c)
c.close(), t(c.new, "x")
""",
    "remove": """
c = V.new(); x = c.new("x"); V.remove(c), len(c), t(V.remove, c)[0], t(V.remove, 3), t(V.remove)
""",
}
