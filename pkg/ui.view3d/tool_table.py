# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes tool_table.blood and app/tool_icons.blood from Blender 5.3.1:
    blender -b --factory-startup -P pkg/ui.view3d/tool_table.py
"""
import base64
import struct
import zlib
from pathlib import Path

import bpy
import numpy as np
from bl_ui import space_toolsystem_toolbar as bars
from bl_ui.space_toolsystem_common import ToolDef

ROOT = Path(__file__).resolve().parents[2]
SIZE, WIDE = 48, 12


def spell(items, seen):
    out = []
    for item in items:
        if item is None:
            out.append("|")
            continue
        if callable(item) and not isinstance(item, ToolDef):
            out.extend(spell(tuple(item(bpy.context) or ()), seen))
            continue
        group = (item,) if isinstance(item, ToolDef) else tuple(t for t in item if t)
        for t in group:
            seen.setdefault((t.idname, t.label), t)
        names = " ".join(t.idname for t in group)
        out.append(names if isinstance(item, ToolDef) else f"( {names} )")
    return out


def picture(path):
    """A VCO icon, two triangles of a byte grid at a time, drawn four times too large and averaged."""
    data = path.read_bytes()[8:]
    n = len(data) // 18
    at = np.frombuffer(data[:n * 6], np.uint8).reshape(n, 3, 2).astype(float)
    colors = np.frombuffer(data[n * 6:], np.uint8).reshape(n, 3, 4).astype(float) / 255
    big = SIZE * 4
    y, x = np.mgrid[0:big, 0:big]
    p = (np.stack([x, y], -1) + .5) * 256 / big
    out = np.zeros((big, big, 4))
    for (a, b, c), color in zip(at, colors):
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if area == 0:
            continue
        w1 = ((p[..., 0] - a[0]) * (c[1] - a[1]) - (p[..., 1] - a[1]) * (c[0] - a[0])) / area
        w2 = ((b[0] - a[0]) * (p[..., 1] - a[1]) - (b[1] - a[1]) * (p[..., 0] - a[0])) / area
        w0 = 1 - w1 - w2
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        ink = w0[..., None] * color[0] + w1[..., None] * color[1] + w2[..., None] * color[2]
        ink[..., :3] *= ink[..., 3:]
        out[inside] = (ink + out * (1 - ink[..., 3:]))[inside]
    out = out[::-1].reshape(SIZE, 4, SIZE, 4, 4).mean((1, 3))
    out[..., :3] = np.divide(out[..., :3], out[..., 3:], out=np.zeros_like(out[..., :3]), where=out[..., 3:] > 0)
    return (out.clip(0, 1) * 255 + .5).astype(np.uint8)


def png(image):
    h, w, _ = image.shape
    rows = b"".join(b"\0" + image[i].tobytes() for i in range(h))
    chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def main():
    seen, rows, shown = {}, [], []
    for space, cls in (("VIEW_3D", bars.VIEW3D_PT_tools_active), ("IMAGE_EDITOR", bars.IMAGE_PT_tools_active),
                       ("NODE_EDITOR", bars.NODE_PT_tools_active), ("SEQUENCE_EDITOR", bars.SEQUENCER_PT_tools_active)):
        mine = {}
        for mode, items in cls._tools.items():
            rows.append((space, mode or "", " ".join(spell(list(cls._tools[None]) * bool(mode) + list(items), mine))))
        # The editors whose toolbar the program draws.
        if space in ("VIEW_3D", "NODE_EDITOR"):
            shown += [key for key in mine if key not in shown]
        seen.update({k: v for k, v in mine.items() if k not in seen})
    lines = ["// SPDX-License-Identifier: GPL-3.0-or-later", "// Written by tool_table.py from Blender 5.3.1.", "", "namespace ui.view3d", "",
             "/// The toolbar of each editor and mode. Brackets hold a group, and a bar is a gap.", "const TOOLBARS: [(str, str, str); %d] = [" % len(rows)]
    lines += [f'    ("{s}", "{m}", "{t}"),' for s, m, t in rows]
    lines += ["]", "", "/// The name of each tool, and the place of its picture in the sheet of `app`, or -1.", "const TOOL_NAMES: [(str, str, i32); %d] = [" % len({name for name, _ in seen})]
    folder = Path(bpy.utils.system_resource("DATAFILES")) / "icons"
    icons = {}
    for key in shown:
        icon = seen[key].icon
        if (folder / f"{icon}.dat").exists():
            icons.setdefault(icon, len(icons))
    done = set()
    for (name, label), tool in seen.items():
        if name not in done:
            done.add(name)
            lines.append(f'    ("{name}", "{label}", {icons.get(tool.icon, -1)}),')
    (ROOT / "pkg/ui.view3d/tool_table.blood").write_text("\n".join(lines + ["]", ""]))
    sheet = np.zeros((SIZE * -(-len(icons) // WIDE), SIZE * WIDE, 4), np.uint8)
    for icon, i in icons.items():
        y, x = i // WIDE * SIZE, i % WIDE * SIZE
        sheet[y:y + SIZE, x:x + SIZE] = picture(folder / f"{icon}.dat")
    data = png(sheet)
    Path("/tmp/icons.png").write_bytes(data)
    (ROOT / "app/tool_icons.blood").write_text(
        "// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by pkg/ui.view3d/tool_table.py from release/datafiles/icons of Blender 5.3.1.\n\nnamespace app\n\n"
        f"/// The pictures of the tools, {WIDE} beside each other and {SIZE} pixels wide, as a PNG in base64.\nconst TOOL_ICONS: str = \"{base64.b64encode(data).decode()}\"\n")
    print(len(icons), "pictures,", len(data), "bytes")


main()
