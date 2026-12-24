# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens a file of tools/make_old.py in Blender 5.3.1 and writes what it sees, in the fields that an
upgrade does not touch: they test the conversion of structs alone.

~/blender/blender --background --factory-startup --python tools/old_facts.py -- old_279_32.blend ...
"""
import os
import sys

import bpy

D = bpy.data
for path in sys.argv[sys.argv.index("--") + 1:]:
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(path))
    lines = []

    def say(who, where, value):
        kind = "text" if isinstance(value, str) else "float" if isinstance(value, float) else "int"
        lines.append(f"{who}\t{where}\t{kind}\t{value if kind == 'text' else repr(value)}")

    def vec(who, where, values):
        for i, v in enumerate(values):
            say(who, f"{where}[{i}]", float(v))

    for ob in D.objects:
        w = "OB" + ob.name
        vec(w, "rot", ob.rotation_euler)
        vec(w, "scale", ob.scale)
        say(w, "loc[1]", ob.location.y)
        say(w, "loc[2]", ob.location.z)
        say(w, "type", ob.bl_rna.properties["type"].enum_items[ob.type].value)
        if ob.parent:
            say(w, "parent->id.name", "OB" + ob.parent.name)
        for i, m in enumerate(ob.modifiers):
            say(w, f"modifiers#{i}->modifier.name", m.name)
        for i, m in enumerate(ob.constraints):
            say(w, f"constraints#{i}->name", m.name)
            say(w, f"constraints#{i}->data->tar->id.name", "OB" + m.target.name)
    me = D.meshes["Pyramid"]
    w = "MEPyramid"
    say(w, "verts_num", len(me.vertices))
    say(w, "faces_num", len(me.polygons))
    say(w, "corners_num", len(me.loops))
    for i, m in enumerate(me.materials):
        say(w, f"totcol", len(me.materials))
    for i, v in enumerate(me.vertices):
        vec(w, f"mvert#{i}->co_legacy", v.co)
    for i, l in enumerate(me.loops):
        say(w, f"mloop#{i}->v", l.vertex_index)
        say(w, f"mloop#{i}->e", l.edge_index)
    for i, p in enumerate(me.polygons):
        say(w, f"mpoly#{i}->loopstart", p.loop_start)
    for i, k in enumerate(me.shape_keys.key_blocks):
        say("KE" + me.shape_keys.name, f"block#{i}->name", k.name)
        say("KE" + me.shape_keys.name, f"block#{i}->curval", k.value)
    cu = D.curves["Path"]
    say("CUPath", "bevel_radius", cu.bevel_depth)
    for j, p in enumerate(cu.splines[0].bezier_points):
        for h, q in enumerate((p.handle_left, p.co, p.handle_right)):
            for a in range(3):
                say("CUPath", f"nurb#0->bezt#{j}->vec[{h * 3 + a}]", float(q[a]))
        say("CUPath", f"nurb#0->bezt#{j}->tilt", p.tilt)
    la = D.lattices["Cage"]
    say("LTCage", "pntsu", la.points_u)
    for i, p in enumerate(la.points):
        vec("LTCage", f"def#{i}->vec", p.co_deform)
    ca = D.cameras["Cam"]
    say("CACam", "lens", ca.lens)
    say("CACam", "clip_end", ca.clip_end)
    sc = D.scenes[0]
    say("SC" + sc.name, "r.efra", sc.frame_end)
    say("SC" + sc.name, "r.xsch", sc.render.resolution_x)
    say("SC" + sc.name, "markers#0->name", sc.timeline_markers[0].name)
    say("SC" + sc.name, "markers#0->frame", sc.timeline_markers[0].frame)
    say("IMChecker", "packedfiles#0->packedfile->size", D.images["Checker"].packed_file.size)
    with open(path.replace(".blend", ".txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("facts", path, len(lines))
