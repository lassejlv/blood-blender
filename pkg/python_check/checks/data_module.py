# SPDX-License-Identifier: GPL-3.0-or-later
"""Every member of `bpy.data`: what a new file has, and what can be done with it."""
STORY = True
CLEAN = True
SETUP = """
import bpy, os, tempfile
C, D = bpy.context, bpy.data; d = tempfile.mkdtemp()
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e).split(" at 0x")[0].replace(d, "T")
cube = D.objects.new("Cube", D.meshes.new("Cube")); C.collection.objects.link(cube)
def show(v):
    if isinstance(v, (list, tuple, bpy.types.bpy_prop_collection)): return [show(x) for x in v]
    return repr(v).split(" at 0x")[0] if isinstance(v, bpy.types.bpy_struct) else v
def whole(c, *args, **kw):
    r = [show(c), repr(c), type(c).__name__, c.bl_rna.identifier if hasattr(c, "bl_rna") else None, t(c.get, "nope"), t(lambda: c["nope"]), t(lambda: c[99]), "nope" in c]
    if not hasattr(c, "new"): return r
    r.append(t(c.new))
    x = t(c.new, *args, **kw)
    if isinstance(x, tuple): return r + [x]
    y = c.new(*args, **kw); r += [show(x), show(y), type(x).__name__, x.name, x.name_full, x.users, x.use_fake_user, x.is_evaluated, x.is_library_indirect, x.library, x.is_embedded_data, x.tag, x.id_type, x == c[x.name], x.original == x, len(c)]
    x.name = "Renamed"; r += [x.name, c.get("Renamed") == x, sorted(c.keys())]
    z = t(x.copy); r += [show(z), t(c.remove, y), t(lambda: y.name), t(c.remove, 3), t(c.remove), len(c)]
    c.tag(True); r += [x.tag]; c.tag(False)
    return r + [show(c)]
"""
NEW = {"actions": "'N'", "armatures": "'N'", "brushes": "'N'", "cameras": "'N'", "collections": "'N'", "curves": "'N', 'CURVE'", "grease_pencils": "'N'", "hair_curves": "'N'", "images": "'N', 4, 4",
       "lattices": "'N'", "lightprobes": "'N', 'SPHERE'", "lights": "'N', 'POINT'", "linestyles": "'N'", "masks": "'N'", "materials": "'N'", "meshes": "'N'", "metaballs": "'N'",
       "node_groups": "'N', 'ShaderNodeTree'", "objects": "'N', None", "palettes": "'N'", "particles": "'N'", "pointclouds": "'N'", "scenes": "'N'", "speakers": "'N'", "texts": "'N'",
       "textures": "'N', 'CLOUDS'", "volumes": "'N'", "worlds": "'N'"}
PLAIN = "annotations cache_files fonts libraries movieclips paint_curves screens shape_keys sounds window_managers workspaces".split()
CASES = {k: "whole(D.%s, %s)" % (k, v) for k, v in NEW.items()}
CASES.update({k: "whole(D.%s)" % k for k in PLAIN})
CASES.update({
    "curves": "whole(D.curves, 'N', 'CURVE'); show(D.curves.new('S', 'SURFACE')), show(D.curves.new('F', 'FONT')), type(D.curves['F']).__name__, t(D.curves.new, 'x', 'NOPE')",
    "all_ids": "type(D.all_ids).__name__, len(D.all_ids) > 10, D.objects['Cube'] in list(D.all_ids)",
    "batch_remove": "a = D.meshes.new('a'); b = D.objects.new('b', a); n = len(D.objects); D.batch_remove([a, b]), len(D.objects) - n, D.meshes.get('a'), t(D.batch_remove, 3), t(D.batch_remove, [3]), t(D.batch_remove), D.batch_remove(ids=())",
    "bl_rna": "D.bl_rna.identifier, sorted(p.identifier for p in D.bl_rna.properties), sorted(f.identifier for f in D.bl_rna.functions), repr(D).split(' at ')[0], type(D).__name__",
    "rna_type": "D.rna_type == D.bl_rna, D.rna_type.name, D.rna_type.description",
    "colorspace": "show(D.colorspace), D.colorspace.working_space, type(D.colorspace).__name__, D.colorspace.is_missing_opencolorio_config",
    "file_path_map": "i = D.images.new('I', 4, 4); i.source = 'FILE'; i.filepath = '//x.png'; r = D.file_path_map(); type(r).__name__, r[i], len(r[D.objects['Cube']]), D.file_path_map(subset=[i]), D.file_path_map(key_types={'IMAGE'}) == {i: {'//x.png'}}, t(D.file_path_map, 3), t(D.file_path_map, key_types={'X'})",
    "file_path_foreach": "i = D.images.new('I', 4, 4); i.source = 'FILE'; i.filepath = '//x.png'; r = []; D.file_path_foreach(lambda o, p, m: r.append((show(o), p)), subset=[i]), r, D.file_path_foreach(lambda o, p, m: '//y.png', subset=[i]), i.filepath, t(D.file_path_foreach)",
    "filepath": "D.filepath, t(setattr, D, 'filepath', 'x'), bpy.ops.wm.save_as_mainfile(filepath=os.path.join(d, 'q.blend')), D.filepath == os.path.join(d, 'q.blend')",
    "is_dirty": "D.is_dirty, t(setattr, D, 'is_dirty', True), type(D.is_dirty).__name__",
    "is_saved": "D.is_saved, bpy.ops.wm.save_as_mainfile(filepath=os.path.join(d, 'q.blend')), D.is_saved, t(setattr, D, 'is_saved', True)",
    "orphans_purge": "D.meshes.new('gone'); D.materials.new('g2').use_fake_user = True; n = D.orphans_purge(); type(n).__name__, D.meshes.get('gone'), D.materials.get('g2') is not None, D.orphans_purge(do_recursive=True), t(D.orphans_purge, 1)",
    "pack_linked_ids_hierarchy": "t(D.pack_linked_ids_hierarchy), t(D.pack_linked_ids_hierarchy, D.objects['Cube'])",
    "project": "show(D.project) if hasattr(D, 'project') else 'none'",
    "temp_data": "c = D.temp_data(); x = c.__enter__(); type(x).__name__, len(x.objects), len(D.objects), show(x.meshes.new('m')), len(D.meshes), c.__exit__(None, None, None), len(D.meshes), t(D.temp_data, 1)",
    "use_autopack": "D.use_autopack, setattr(D, 'use_autopack', True), D.use_autopack, t(setattr, D, 'use_autopack', 'x')",
    "user_map": "m = D.objects['Cube'].data; r = D.user_map(); type(r).__name__, r[m], D.user_map(subset=[m]), D.user_map(key_types={'MESH'}) == {m: r[m]}, D.user_map(subset=[m], value_types={'MATERIAL'}), t(D.user_map, 3), t(D.user_map, value_types={'X'})",
    "version": "D.version[:], type(D.version).__name__, t(setattr, D, 'version', (1, 1, 1))",
})
