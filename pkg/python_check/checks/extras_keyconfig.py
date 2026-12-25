# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
from bpy_extras import keyconfig_utils as M
K = [("Object Mode", {"space_type": "EMPTY", "region_type": "WINDOW"}, {"items": [("object.delete", {"type": "F7", "value": "PRESS", "ctrl": True}, {"properties": [("use_global", True)]}), ("mesh.primitive_cube_add", {"type": "F8", "value": "PRESS"}, None)]})]
wm = C.window_manager
def keys(): return [(k.name, k.space_type, k.region_type, k.is_modal, [(i.idname, i.type, i.value, i.ctrl, i.shift) for i in k.keymap_items]) for k in wm.keyconfigs.addon.keymaps if k.name != "Asset Browser Main"] if wm.keyconfigs.addon else None
""")
CASES = {
    "addon_keymap_register": """
M.addon_keymap_register(K), keys()
""",
    "addon_keymap_unregister": """
M.addon_keymap_register(K); r = M.addon_keymap_unregister(K); r, keys()
""",
    "keyconfig_test": """
said(M.keyconfig_test, wm.keyconfigs.new("Q"))
""",
}
