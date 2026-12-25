# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
from bpy_extras import image_utils as M
d = os.path.join(tempfile.gettempdir(), "blood_image_check"); os.makedirs(os.path.join(d, "Sub"), exist_ok=True)
i = D.images.new("Made", 4, 3); i.pixels = [((k * 37) % 255) / 255 for k in range(48)]; i.filepath_raw = os.path.join(d, "Sub", "Pic.png"); i.file_format = "PNG"; i.save(); D.images.remove(i)
def told(i): return i and (i.name, tuple(i.size), i.source, os.path.basename(i.filepath), i.has_data, i.users, i.channels)
""")
CASES = {
    "load_image": """
told(M.load_image(os.path.join(d, "Sub", "Pic.png")))
told(M.load_image("Pic.png", d)), told(M.load_image("Pic.png", d, recursive=True))
told(M.load_image("pic.PNG", os.path.join(d, "Sub"))), told(M.load_image("pic.PNG", os.path.join(d, "Sub"), ncase_cmp=False))
told(M.load_image("nope.png", d, place_holder=True))
M.load_image("nope.png", d)
a = M.load_image(os.path.join(d, "Sub", "Pic.png")); b = M.load_image(os.path.join(d, "Sub", "Pic.png"), check_existing=True); c = M.load_image(os.path.join(d, "Sub", "Pic.png")); a == b, a == c, len(D.images)
told(M.load_image("x", d, convert_callback=lambda p: os.path.join(d, "Sub", "Pic.png")))
""",
}
ALL = CASES["load_image"]
