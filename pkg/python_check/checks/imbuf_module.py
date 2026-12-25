# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
SETUP = """
import bpy, imbuf, io, os, tempfile
d = tempfile.mkdtemp()
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e).replace(d, "T")
def fill(i, alpha=255):
    with i.with_buffer(write=True) as m:
        for y in range(i.size[1]):
            for x in range(i.size[0]):
                for c, v in enumerate((x * 9 % 256, y * 21 % 256, (x + y) * 5 % 256, alpha)): m[y, x, c] = v
    return i
def shown(i):
    with i.with_buffer() as m: return m.tolist()
def about(i): return i.size, i.planes, i.channels, i.file_type, i.buffer_type, [round(x, 2) for x in i.ppm], i.quality, i.compress, i.filepath.replace(d, "T")
"""
CASES = {
    "types": "imbuf.types.__name__, sorted(n for n in dir(imbuf.types) if n[0] != '_')",
    "new": """
about(imbuf.new((3, 2))), about(imbuf.new((3, 2), planes=8)), about(imbuf.new((3, 2), planes=24, buffer_type="FLOAT")), shown(imbuf.new((2, 1)))
t(imbuf.new, (0, 1)), t(imbuf.new, (1, -1)), t(imbuf.new, (1, 1), planes=7), t(imbuf.new, (1, 1), buffer_type="X"), t(imbuf.new), t(imbuf.new, 3), t(imbuf.new, (1,)), t(imbuf.new, (1, 1), 8)
""",
    "file_types": "[(k, v.id, v.file_extensions, v.has_read_file, v.has_write_file, v.has_read_memory, v.has_write_memory) for k, v in imbuf.file_types.items()], type(imbuf.file_types).__name__",
    "write": """
i = fill(imbuf.new((8, 4))); p = os.path.join(d, "a.png"); i.file_type = "PNG"; i.filepath = p; imbuf.write(i), os.path.exists(p), about(imbuf.load(p)), shown(imbuf.load(p)) == shown(i)
[(n, i.__class__.file_type.__set__(i, n), t(imbuf.write, i, filepath=os.path.join(d, "x")), about(t(imbuf.load, os.path.join(d, "x")))[:5], sum(map(ord, str(shown(imbuf.load(os.path.join(d, "x"))))))) for n in ("TGA", "BMP", "TIFF", "IRIS")]
i.file_type = "PSD"; t(imbuf.write, i), t(imbuf.write, 3), t(imbuf.write)
i.file_type = "PNG"; t(imbuf.write, i, filepath="/nope/a.png"), t(imbuf.write, i, "a.png")
""",
    "load": """
i = fill(imbuf.new((5, 3), planes=24)); i.file_type = "PNG"; p = os.path.join(d, "l.png"); imbuf.write(i, filepath=p); about(imbuf.load(p)), shown(imbuf.load(filepath=p)), t(imbuf.load, os.path.join(d, "none.png")), t(imbuf.load), t(imbuf.load, 3)
open(os.path.join(d, "bad.png"), "wb").write(b"hello world, this is no image at all"); t(imbuf.load, os.path.join(d, "bad.png"))
""",
    "load_from_buffer": """
i = fill(imbuf.new((5, 3))); i.file_type = "PNG"; f = io.BytesIO(); imbuf.write_to_buffer(i, f); b = f.getvalue(); about(imbuf.load_from_buffer(b)), shown(imbuf.load_from_buffer(b)) == shown(i), about(imbuf.load_from_buffer(memoryview(b))), t(imbuf.load_from_buffer, b"abc"), t(imbuf.load_from_buffer, "abc"), t(imbuf.load_from_buffer), t(imbuf.load_from_buffer, 3)
""",
    "write_to_buffer": """
i = fill(imbuf.new((5, 3))); f = io.BytesIO(); imbuf.write_to_buffer(i, f), i.file_type, len(f.getvalue()) > 0, imbuf.file_type_from_buffer(f.getvalue())
i.file_type = "JPEG"; t(imbuf.write_to_buffer, i, f), t(imbuf.write_to_buffer, 3, f), t(imbuf.write_to_buffer, i)
""",
    "file_type_from_buffer": """
i = fill(imbuf.new((5, 3))); r = []
[(n, setattr(i, "file_type", n), imbuf.write_to_buffer(i, r.append(io.BytesIO()) or r[-1]), imbuf.file_type_from_buffer(r[-1].getvalue())) for n in ("PNG", "TGA", "BMP", "OPEN_EXR", "IRIS", "HDR", "TIFF", "DPX", "WEBP")]
t(imbuf.file_type_from_buffer, b""), t(imbuf.file_type_from_buffer, b"zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz"), t(imbuf.file_type_from_buffer, "x"), t(imbuf.file_type_from_buffer), t(imbuf.file_type_from_buffer, b"\\x89PNG\\r\\n\\x1a\\n" + bytes(30))
""",
}
