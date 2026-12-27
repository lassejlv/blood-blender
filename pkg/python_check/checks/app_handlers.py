# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
CLEAN = True
SETUP = """
import bpy, os, tempfile
H = bpy.app.handlers; C = bpy.context; D = bpy.data; seen = []
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e)
def hear(name):
    def f(*a): seen.append((name, len(a), [type(x).__name__ for x in a]))
    getattr(H, name).append(f); return f
def flush(): r = list(seen); del seen[:]; return r
p = os.path.join(tempfile.mkdtemp(), "h.blend")
ask = lambda n: (type(getattr(H, n)).__name__, len(getattr(H, n)), t(setattr, H, n, 1), getattr(H, n) is getattr(H, n))
"""
NAMES = """animation_playback_post animation_playback_pre annotation_post annotation_pre blend_import_post blend_import_pre composite_cancel composite_post composite_pre depsgraph_update_post
depsgraph_update_pre exit_pre frame_change_post frame_change_pre load_factory_preferences_post load_factory_startup_post load_post load_post_fail load_pre object_bake_cancel object_bake_complete object_bake_pre
redo_post redo_pre render_cancel render_complete render_init render_post render_pre render_stats render_write save_post save_post_fail save_pre translation_update_post undo_post undo_pre version_update
xr_session_start_pre""".split()
CASES = {n: "ask(%r)" % n for n in NAMES}
# How many there are before depends on the add-ons that are on.
CASES["load_pre"] = CASES["load_post"] = "type(H.load_pre).__name__, t(setattr, H, 'load_pre', 1), H.load_post is H.load_post"
CASES["count"] = "H.count([]) > 5, t(H.count), H.count(3)"
CASES["index"] = "H.index(H.persistent) == len(H) - 1, t(H.index, 3)"
CASES["n_fields"] = "H.n_fields, len(H)"
CASES["n_sequence_fields"] = "H.n_sequence_fields"
CASES["n_unnamed_fields"] = "H.n_unnamed_fields"
CASES["persistent"] = """
f = H.persistent(lambda *a: None); hasattr(f, "_bpy_persistent"), type(H.persistent).__name__, H.persistent.__name__, t(H.persistent, 3), t(H.persistent)
"""
CASES["frame_change_post"] += """
[hear(n) for n in ("frame_change_pre", "frame_change_post")] and None; C.scene.frame_set(7); flush()
def_ = [getattr(H, n).clear() for n in ("frame_change_pre", "frame_change_post")]; C.scene.frame_set(8); flush()
"""
CASES["save_post"] += """
[hear(n) for n in ("save_pre", "save_post", "save_post_fail")] and None; bpy.ops.wm.save_as_mainfile(filepath=p), flush()
"""
CASES["load_post"] += """
bpy.ops.wm.save_as_mainfile(filepath=p); n = len(H.load_post), len(H.load_pre); f = H.persistent(hear("load_post")); g = hear("load_pre"); bpy.ops.wm.open_mainfile(filepath=p), flush(), len(H.load_post) - n[0], len(H.load_pre) - n[1]
"""
CASES["depsgraph_update_post"] += """
hear("depsgraph_update_post"); o = D.objects.new("E", None); C.collection.objects.link(o); C.view_layer.update(); flush() != []
"""
CASES["render_write"] += """
[hear(n) for n in ("render_init", "render_pre", "render_post", "render_write", "render_complete", "render_cancel")] and None; r = C.scene.render; r.engine = "CYCLES"; C.scene.cycles.samples = 1; o = D.objects.new("Cam", D.cameras.new("Cam")); C.collection.objects.link(o); C.scene.camera = o; r.resolution_x = r.resolution_y = 8; r.filepath = p[:-5] + "png"; bpy.ops.render.render(write_still=True), flush(), os.path.exists(r.filepath)
bpy.ops.render.render(), flush()
"""
