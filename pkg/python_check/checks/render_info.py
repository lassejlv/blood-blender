# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
SETUP = """
import bpy, blend_render_info as B, contextlib, gzip, io, os, struct, sys, tempfile
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e)
d = tempfile.mkdtemp(); p = os.path.join(d, "a.blend"); s = bpy.context.scene; s.name = "Één"; s.frame_start = 3; s.frame_end = 77; z = bpy.data.scenes.new("Two"); z.frame_end = 9
bpy.ops.wm.save_as_mainfile(filepath=p, compress=False)
q = os.path.join(d, "z.blend"); open(q, "wb").write(gzip.compress(open(p, "rb").read()))
bad = os.path.join(d, "bad"); open(bad, "wb").write(b"nothing like it")
"""
CASES = {
    "read_blend_rend_chunk": "sorted(B.read_blend_rend_chunk(p)), sorted(B.read_blend_rend_chunk(q)), B.read_blend_rend_chunk(bad), t(B.read_blend_rend_chunk, '/nope/x')",
    "RawBlendFileReader": """
r = B.RawBlendFileReader(p); f = r.__enter__(); type(f).__name__, f.read(7), r.__exit__(None, None, None), f.closed
r = B.RawBlendFileReader(q); f = r.__enter__(); type(f).__name__, f.read(7), r.__exit__(None, None, None), f.closed
""",
    "get_render_info_structure": "[t(lambda n=n: B.get_render_info_structure(b'<', n).size) for n in (32, 72, 264, 33)]",
    "main": """
o = io.StringIO(); sys.argv = ["x", p]; c = contextlib.redirect_stdout(o); c.__enter__(); r = B.main(); c.__exit__(None, None, None); r, sorted(o.getvalue().splitlines())
""",
}
