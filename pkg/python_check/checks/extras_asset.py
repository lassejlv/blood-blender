# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene.py"), encoding="utf-8").read())
FRESH = True
SETUP = on("""
from bpy_extras import asset_utils as M
class Space:
    def __init__(self, type, mode): self.type, self.browse_mode = type, mode
class File: asset_data = "data"
class Ctx:
    def __init__(self, s, f=None): self.space_data, self.active_file = s, f
A, F, V = Space("FILE_BROWSER", "ASSETS"), Space("FILE_BROWSER", "FILES"), Space("VIEW_3D", "")
""")
CASES = {
    "SpaceAssetInfo": """
[M.SpaceAssetInfo.is_asset_browser(s) for s in (A, F, V, None)], [M.SpaceAssetInfo.is_asset_browser_poll(Ctx(s)) for s in (A, F, V, None)]
M.SpaceAssetInfo.is_asset_browser_poll(C)
""",
    "AssetBrowserPanel": """
M.AssetBrowserPanel.bl_space_type, [(M.AssetBrowserPanel.poll(Ctx(s)), M.AssetBrowserPanel.asset_browser_panel_poll(Ctx(s))) for s in (A, F, V, None)]
""",
    "AssetMetaDataPanel": """
M.AssetMetaDataPanel.bl_space_type, M.AssetMetaDataPanel.bl_region_type, [bool(M.AssetMetaDataPanel.poll(Ctx(s, f))) for s in (A, F) for f in (None, File())]
""",
}
