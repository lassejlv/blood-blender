# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the files in fixtures/ with the real Blender, and what it says is in them.

~/blender/blender --background --factory-startup --python tools/make_fixtures.py -- fixtures

everything.blend     every object type, modifier, constraint and node tree kind, animation, packed data
everything.txt       what Blender's own Python (RNA) says after reading the file back:
                     data-block, path into the DNA, kind, value
plain.blend          the default scene, not compressed
legacy.blend         the default scene with the block headers of Blender 4.5 and before
linked.blend         a file that links from library.blend
"""
import array
import os
import sys

import bpy

out = sys.argv[sys.argv.index("--") + 1]
os.makedirs(out, exist_ok=True)
D = bpy.data
notes = []


def tried(what, make):
    try:
        return make()
    except Exception as e:
        notes.append(f"{what}: {str(e).strip()}")
        return None


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mesh(name):
    me = D.meshes.new(name)
    me.from_pydata(
        [(-1, -1, 0), (1, -1, 0), (1, 1, 0.25), (-1, 1, 0), (0, 0, 1.5)], [],
        [(0, 1, 2, 3), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
    me.uv_layers.new(name="Uv")
    me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    a = me.attributes.new("weight3", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", [i * 0.125 for i in range(15)])
    return me


def objects():
    me = mesh("Pyramid")
    ob = link(D.objects.new("Pyramid", me))
    ob.location = (1.5, -2.25, 0.1)
    ob.rotation_euler = (0.1, 0.2, 0.3)
    ob.scale = (1, 2, 0.5)
    ob["number"] = 7
    ob["real"] = 2.5
    ob["words"] = "blood and ink æøå"
    ob["many"] = [1.0, 2.0, 4.0]
    ob["group"] = {"inner": 3}
    g = ob.vertex_groups.new(name="Left")
    g.add([0, 3], 0.75, "REPLACE")
    ob.shape_key_add(name="Basis")
    k = ob.shape_key_add(name="Tall")
    k.data[4].co = (0, 0, 3)
    k.value = 0.4

    cu = D.curves.new("Path", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.05
    s = cu.splines.new("BEZIER")
    s.bezier_points.add(2)
    for i, p in enumerate(s.bezier_points):
        p.co = (i, i * i, 0)
        p.handle_left_type = p.handle_right_type = "AUTO"
        p.tilt = 0.1 * i
    n = cu.splines.new("NURBS")
    n.points.add(4)
    for i, p in enumerate(n.points):
        p.co = (i, 0, i % 2, 1)
    link(D.objects.new("Path", cu))

    su = D.curves.new("Surface", "SURFACE")
    s = su.splines.new("NURBS")
    s.points.add(3)
    link(D.objects.new("Surface", su))

    fo = D.curves.new("Words", "FONT")
    fo.body = "Blood\nBlender"
    fo.size = 0.75
    link(D.objects.new("Words", fo))

    mb = D.metaballs.new("Ball")
    e = mb.elements.new()
    e.radius = 1.25
    e.co = (0, 0, 2)
    link(D.objects.new("Ball", mb))

    ar = D.armatures.new("Bones")
    arm = link(D.objects.new("Bones", ar))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    a = ar.edit_bones.new("Root")
    a.head, a.tail, a.roll = (0, 0, 0), (0, 0, 1), 0.3
    b = ar.edit_bones.new("Tip")
    b.head, b.tail, b.parent, b.use_connect = (0, 0, 1), (0, 1, 1), a, True
    bpy.ops.object.mode_set(mode="OBJECT")
    ar.collections.new("Main").assign(ar.bones["Root"])
    arm.pose.bones["Tip"].location = (0.5, 0.25, 0.125)

    la = D.lattices.new("Cage")
    la.points_u, la.points_v, la.points_w = 3, 2, 4
    link(D.objects.new("Cage", la))
    for kind in ("POINT", "SUN", "SPOT", "AREA"):
        li = D.lights.new("Light" + kind.title(), kind)
        li.energy = 12.5
        li.color = (1, 0.5, 0.25)
        link(D.objects.new("Light" + kind.title(), li))
    for kind in ("SPHERE", "PLANE", "VOLUME"):
        link(D.objects.new("Probe" + kind.title(), D.lightprobes.new("Probe" + kind.title(), kind)))
    ca = D.cameras.new("Cam")
    ca.lens, ca.clip_end, ca.dof.use_dof, ca.dof.aperture_fstop = 85, 500, True, 1.4
    cam = link(D.objects.new("Cam", ca))
    cam.location = (0, -8, 2)
    bpy.context.scene.camera = cam
    link(D.objects.new("Speaker", D.speakers.new("Speaker")))
    empty = link(D.objects.new("Nothing", None))
    empty.empty_display_type = "SPHERE"
    empty.empty_display_size = 0.35
    ob.parent = empty

    hair = D.hair_curves.new("Hair")
    hair.add_curves([3, 4])
    hair.points[0].position = (1, 2, 3)
    link(D.objects.new("Hair", hair))
    pc = D.pointclouds.new("Cloud")
    pc.resize(6)
    pc.points[2].co = (4, 5, 6)
    link(D.objects.new("Cloud", pc))
    link(D.objects.new("Smoke", D.volumes.new("Smoke")))
    gp = D.grease_pencils.new("Ink")
    layer = gp.layers.new("Lines")
    drawing = layer.frames.new(1).drawing
    drawing.add_strokes([4, 2])
    for i, p in enumerate(drawing.strokes[0].points):
        p.position = (i, 0, 0.5)
        p.radius = 0.02 * (i + 1)
    link(D.objects.new("Ink", gp))
    return ob


def modifiers():
    kinds = [i.identifier for i in bpy.types.Modifier.bl_rna.properties["type"].enum_items]
    hosts = [D.objects[n] for n in ("Path", "Ink", "Cage", "Hair", "Cloud", "Smoke")]
    ob = link(D.objects.new("Modified", mesh("Modified")))
    for kind in kinds:
        for host in [ob] + hosts:
            try:
                host.modifiers.new(kind.title(), kind)
                break
            except Exception:
                pass
        else:
            notes.append(f"modifier {kind}: no object takes it")
    ob.modifiers["Subsurf"].levels = 3
    ob.modifiers["Array"].count = 5
    ob.modifiers["Bevel"].width = 0.0625


def constraints():
    ob = link(D.objects.new("Bound", None))
    for i in bpy.types.Constraint.bl_rna.properties["type"].enum_items:
        c = tried("constraint " + i.identifier, lambda: ob.constraints.new(i.identifier))
        if c is not None and hasattr(c, "target"):
            tried("target of " + i.identifier, lambda: setattr(c, "target", D.objects["Nothing"]))
    ob.constraints[0].influence = 0.3


def nodes():
    kinds = {
        "GeometryNodeTree": ("NodeSocketGeometry", "Geo"),
        "ShaderNodeTree": ("NodeSocketShader", "Shade"),
        "CompositorNodeTree": ("NodeSocketColor", "Comp"),
        "TextureNodeTree": ("NodeSocketColor", "Tex"),
    }
    names = sorted(n for n in dir(bpy.types) if "Node" in n)
    for tree_type, (socket, name) in kinds.items():
        tree = D.node_groups.new(name, tree_type)
        tree.interface.new_socket("In", in_out="INPUT", socket_type=socket)
        tree.interface.new_socket("Out", in_out="OUTPUT", socket_type=socket)
        if tree_type != "TextureNodeTree":
            f = tree.interface.new_socket("Amount", in_out="INPUT", socket_type="NodeSocketFloat")
            f.default_value, f.min_value, f.max_value = 0.25, -1, 3
        n = 0
        for cls in names:
            t = getattr(bpy.types, cls)
            if not (isinstance(t, type) and issubclass(t, bpy.types.Node)):
                continue
            try:
                node = tree.nodes.new(cls)
            except Exception:
                continue
            node.location = (200 * (n % 20), -300 * (n // 20))
            n += 1
        a = next((x for x in tree.nodes if x.bl_idname == "NodeGroupInput"), None)
        b = next((x for x in tree.nodes if x.bl_idname == "NodeGroupOutput"), None)
        if a and b:
            tree.links.new(a.outputs[0], b.inputs[0])
        print("nodes", tree_type, n)
    ma = D.materials.new("Red")
    ma.use_nodes = True
    ma.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.8, 0.1, 0.05, 1)
    ma.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.35
    D.objects["Pyramid"].data.materials.append(ma)
    ramp = ma.node_tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements.new(0.5).color = (0, 1, 0, 1)
    mod = D.objects["Modified"].modifiers.new("Geo", "NODES")
    mod.node_group = D.node_groups["Geo"]


def animation():
    ob = D.objects["Pyramid"]
    for frame, x in ((1, 0.0), (12, 3.0), (30, -1.5)):
        ob.location.x = x
        ob.keyframe_insert("location", index=0, frame=frame)
    f = ob.animation_data.action.layers[0].strips[0].channelbags[0].fcurves[0]
    f.modifiers.new("NOISE").strength = 0.5
    f.keyframe_points[1].interpolation = "BOUNCE"
    d = ob.driver_add("scale", 1).driver
    d.type = "SCRIPTED"
    d.expression = "var * 2 + 1"
    v = d.variables.new()
    v.name = "var"
    v.targets[0].id = D.objects["Nothing"]
    v.targets[0].data_path = "location.x"
    cam = D.objects["Cam"]
    cam.keyframe_insert("location", frame=1)
    act = cam.animation_data.action
    track = cam.animation_data.nla_tracks.new()
    strip = track.strips.new("Move", 10, act)
    strip.repeat = 2.5


def packed():
    im = D.images.new("Checker", 8, 4, alpha=True)
    im.pixels = [((i // 4 + i // 32) % 2) * 0.5 + 0.25 for i in range(8 * 4 * 4)]
    im.pack()
    im.update()
    tx = D.texts.new("Script")
    tx.write("import bpy\nprint('hello')\n")
    te = D.textures.new("Clouds", "CLOUDS")
    te.noise_scale = 0.4
    pa = D.palettes.new("Colours")
    pa.colors.new().color = (0.1, 0.2, 0.3)
    D.masks.new("Mask").layers.new(name="Layer").splines.new().points.add(3)
    D.linestyles.new("Style").thickness = 4
    w = D.worlds.new("Sky")
    w.color = (0.1, 0.2, 0.4)
    bpy.context.scene.world = w
    c = D.collections.new("Outer")
    c2 = D.collections.new("Inner")
    c.children.link(c2)
    c2.objects.link(D.objects["Cage"])
    bpy.context.scene.collection.children.link(c)


def scene():
    sc = bpy.context.scene
    sc.frame_end = 77
    sc.render.resolution_x, sc.render.resolution_y = 640, 360
    sc.render.fps = 25
    sc.unit_settings.scale_length = 0.01
    m = sc.timeline_markers.new("Here", frame=9)
    m.select = True
    ed = sc.sequence_editor_create()
    c = ed.strips.new_effect(name="Blue", type="COLOR", channel=1, frame_start=5, length=20)
    c.color = (0, 0, 1)
    ed.strips.new_effect(name="Title", type="TEXT", channel=2, frame_start=1, length=30).text = "Blood"
    ob = D.objects["Modified"]
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    tried("rigid body", lambda: bpy.ops.rigidbody.object_add())
    s = D.scenes.new("Second")
    s.frame_current = 42


# ---------------------------------------------------------------------------------------------------
# What Blender says is in the file.

lines = []


def say(who, path, value):
    if isinstance(value, bool):
        lines.append(f"{who}\t{path}\tint\t{int(value)}")
    elif isinstance(value, int):
        lines.append(f"{who}\t{path}\tint\t{value}")
    elif isinstance(value, float):
        lines.append(f"{who}\t{path}\tfloat\t{value!r}")
    else:
        lines.append(f"{who}\t{path}\ttext\t" + value.replace("\\", "\\\\").replace("\n", "\\n"))


def vec(who, path, values):
    for i, v in enumerate(values):
        say(who, f"{path}[{i}]", float(v))


def enum(item, prop):
    return item.bl_rna.properties[prop].enum_items[getattr(item, prop)].value


def facts():
    for ob in D.objects:
        w = "OB" + ob.name
        vec(w, "loc", ob.location)
        vec(w, "rot", ob.rotation_euler)
        vec(w, "scale", ob.scale)
        say(w, "type", enum(ob, "type"))
        say(w, "empty_drawsize", ob.empty_display_size)
        vec(w, "color", ob.color)
        if ob.data:
            say(w, "data->id.name", {"MESH": "ME", "CURVE": "CU", "SURFACE": "CU", "FONT": "CU", "META": "MB",
                "ARMATURE": "AR", "LATTICE": "LT", "LIGHT": "LA", "LIGHT_PROBE": "LP", "CAMERA": "CA",
                "SPEAKER": "SK", "CURVES": "CV", "POINTCLOUD": "PT", "VOLUME": "VO", "GREASEPENCIL": "GP"}[ob.type]
                + ob.data.name)
        if ob.parent:
            say(w, "parent->id.name", "OB" + ob.parent.name)
        for i, m in enumerate(ob.modifiers):
            say(w, f"modifiers#{i}->modifier.name", m.name)
            say(w, f"modifiers#{i}->modifier.type", enum(m, "type"))
        for i, c in enumerate(ob.constraints):
            say(w, f"constraints#{i}->name", c.name)
            say(w, f"constraints#{i}->type", enum(c, "type"))
            say(w, f"constraints#{i}->enforce", c.influence)
        for i, m in enumerate(ob.material_slots):
            say(w, "totcol", len(ob.material_slots))
    for i, k in enumerate(("number", "real", "words", "many", "group")):
        p = D.objects["Pyramid"][k]
        say("OBPyramid", f"id.properties->data.group#{i}->name", k)
        if k == "number":
            say("OBPyramid", f"id.properties->data.group#{i}->data.val", p)
        if k == "words":
            say("OBPyramid", f"id.properties->data.group#{i}->data.pointer->", p)
        if k == "many":
            say("OBPyramid", f"id.properties->data.group#{i}->len", len(p))
    for me in D.meshes:
        w = "ME" + me.name
        say(w, "verts_num", len(me.vertices))
        say(w, "edges_num", len(me.edges))
        say(w, "faces_num", len(me.polygons))
        say(w, "corners_num", len(me.loops))
        for i, p in enumerate(me.polygons):
            say(w, f"face_offset_indices#{i}", p.loop_start)
        if me.name == "Pyramid":  # the skin of the other is also written the old way
            say(w, "attribute_storage.dna_attributes_num", len(me.attributes))
    key = D.objects["Pyramid"].data.shape_keys
    for i, k in enumerate(key.key_blocks):
        say("KE" + key.name, f"block#{i}->name", k.name)
        say("KE" + key.name, f"block#{i}->curval", k.value)
        say("KE" + key.name, f"block#{i}->totelem", len(k.data))
    for cu in D.curves:
        w = "CU" + cu.name
        say(w, "bevel_radius", cu.bevel_depth)
        say(w, "extrude", cu.extrude)
        for i, s in enumerate(cu.splines):
            say(w, f"nurb#{i}->pntsu", s.point_count_u)
            for j, p in enumerate(s.bezier_points):
                for h, q in enumerate((p.handle_left, p.co, p.handle_right)):
                    for a in range(3):
                        say(w, f"nurb#{i}->bezt#{j}->vec[{h * 3 + a}]", float(q[a]))
                say(w, f"nurb#{i}->bezt#{j}->tilt", p.tilt)
            for j, p in enumerate(s.points):
                vec(w, f"nurb#{i}->bp#{j}->vec", p.co)
    say("CUWords", "str->", D.curves["Words"].body)
    say("CUWords", "fsize", D.curves["Words"].size)
    for i, e in enumerate(D.metaballs["Ball"].elements):
        say("MBBall", f"elems#{i}->rad", e.radius)
        say("MBBall", f"elems#{i}->z", e.co.z)
    ar = D.armatures["Bones"]
    root = ar.bones["Root"]
    say("ARBones", "bonebase#0->name", root.name)
    say("ARBones", "bonebase#0->childbase#0->name", root.children[0].name)
    vec("ARBones", "bonebase#0->childbase#0->arm_tail", root.children[0].tail_local)
    for i in range(4):
        for j in range(4):
            say("ARBones", f"bonebase#0->arm_mat[{i * 4 + j}]", root.matrix_local[j][i])
    for i, p in enumerate(D.objects["Bones"].pose.bones):
        say("OBBones", f"pose->chanbase#{i}->name", p.name)
        vec("OBBones", f"pose->chanbase#{i}->loc", p.location)
    for i, (u, n) in enumerate((("u", 3), ("v", 2), ("w", 4))):
        say("LTCage", "pnts" + u, getattr(D.lattices["Cage"], "points_" + u))
    for i, p in enumerate(D.lattices["Cage"].points):
        vec("LTCage", f"def#{i}->vec", p.co_deform)
    for li in D.lights:
        w = "LA" + li.name
        say(w, "energy", li.energy)
        say(w, "type", enum(li, "type"))
        for c, v in zip("rgb", li.color):
            say(w, c, float(v))
    ca = D.cameras["Cam"]
    say("CACam", "lens", ca.lens)
    say("CACam", "clip_end", ca.clip_end)
    say("CACam", "dof.aperture_fstop", ca.dof.aperture_fstop)
    say("CVHair", "geometry.curve_num", len(D.hair_curves["Hair"].curves))
    say("CVHair", "geometry.point_num", len(D.hair_curves["Hair"].points))
    say("PTCloud", "totpoint", len(D.pointclouds["Cloud"].points))
    gp = D.grease_pencils["Ink"]
    say("GPInk", "drawing_array_num", 1)
    for tree in list(D.node_groups):
        w = "NT" + tree.name
        for i, n in enumerate(tree.nodes):
            say(w, f"nodes#{i}->idname", n.bl_idname)
            say(w, f"nodes#{i}->name", n.name)
            vec(w, f"nodes#{i}->location", n.location)
            for j, s in enumerate(n.inputs):
                say(w, f"nodes#{i}->inputs#{j}->identifier", s.identifier)
                if s.bl_idname == "NodeSocketFloat":
                    say(w, f"nodes#{i}->inputs#{j}->default_value->value", s.default_value)
                if s.bl_idname == "NodeSocketInt":
                    say(w, f"nodes#{i}->inputs#{j}->default_value->value", s.default_value)
                if s.bl_idname == "NodeSocketVector" and len(s.default_value) == 3:
                    vec(w, f"nodes#{i}->inputs#{j}->default_value->value", s.default_value)
        for i, l in enumerate(tree.links):
            say(w, f"links#{i}->fromnode->name", l.from_node.name)
            say(w, f"links#{i}->tosock->identifier", l.to_socket.identifier)
    ma = D.materials["Red"]
    for i, n in enumerate(ma.node_tree.nodes):
        say("MARed", f"nodetree->nodes#{i}->idname", n.bl_idname)
        if n.bl_idname == "ShaderNodeValToRGB":
            for j, e in enumerate(n.color_ramp.elements):
                say("MARed", f"nodetree->nodes#{i}->storage->data[{j}].pos", e.position)
                for c, v in zip("rgba", e.color):
                    say("MARed", f"nodetree->nodes#{i}->storage->data[{j}].{c}", float(v))
    act = D.objects["Pyramid"].animation_data.action
    bag = act.layers[0].strips[0].channelbags[0]
    w = "AC" + act.name
    say(w, "slot_array_num", len(act.slots))
    say(w, "layer_array_num", len(act.layers))
    say("OBPyramid", "adt->drivers#0->rna_path_ptr->", "scale")
    say("OBPyramid", "adt->drivers#0->driver->expression", "var * 2 + 1")
    say("OBPyramid", "adt->drivers#0->driver->variables#0->targets[0].rna_path->", "location.x")
    strip = D.objects["Cam"].animation_data.nla_tracks[0].strips[0]
    say("OBCam", "adt->nla_tracks#0->strips#0->name", strip.name)
    say("OBCam", "adt->nla_tracks#0->strips#0->repeat", strip.repeat)
    say("OBCam", "adt->nla_tracks#0->strips#0->start", strip.frame_start)
    im = D.images["Checker"]
    pf = im.packed_file
    say("IMChecker", "packedfiles#0->packedfile->size", pf.size)
    for i in range(0, pf.size, 7):
        say("IMChecker", f"packedfiles#0->packedfile->data#{i}", pf.data[i])
    for i, l in enumerate(D.texts["Script"].lines):
        say("TXScript", f"lines#{i}->line->", l.body)
    say("TEClouds", "noisesize", D.textures["Clouds"].noise_scale)
    say("LSStyle", "thickness", D.linestyles["Style"].thickness)
    for sc in D.scenes:
        w = "SC" + sc.name
        say(w, "r.efra", sc.frame_end)
        say(w, "r.cfra", sc.frame_current)
        say(w, "r.xsch", sc.render.resolution_x)
        say(w, "r.ysch", sc.render.resolution_y)
        say(w, "r.frs_sec", sc.render.fps)
        say(w, "unit.scale_length", sc.unit_settings.scale_length)
        for i, m in enumerate(sc.timeline_markers):
            say(w, f"markers#{i}->name", m.name)
            say(w, f"markers#{i}->frame", m.frame)
        for i, c in enumerate(sc.collection.children):
            say(w, f"master_collection->children#{i}->collection->id.name", "GR" + c.name)
        for i, o in enumerate(sc.collection.objects):
            say(w, f"master_collection->gobject#{i}->ob->id.name", "OB" + o.name)
        for i, v in enumerate(sc.view_layers):
            say(w, f"view_layers#{i}->name", v.name)
    for ws in D.workspaces:
        say("WS" + ws.name, "id.name", "WS" + ws.name)
    for sr in D.screens:
        say("SR" + sr.name, "id.name", "SR" + sr.name)


def save(name, **options):
    path = os.path.abspath(os.path.join(out, name))
    bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False, **options)
    return path


def keep_all():
    """Blender does not write what nothing uses."""
    for kind in dir(D):
        items = getattr(D, kind)
        if isinstance(items, bpy.types.bpy_prop_collection):
            for item in items:
                if isinstance(item, bpy.types.ID) and kind not in ("window_managers", "scenes", "screens", "workspaces"):
                    tried("fake user of " + kind, lambda: setattr(item, "use_fake_user", True))


bpy.context.preferences.filepaths.save_version = 0
save("plain.blend", compress=False)
bpy.context.preferences.view.show_developer_ui = True
bpy.context.preferences.experimental.write_legacy_blend_file_format = True
save("legacy.blend", compress=True)
bpy.context.preferences.experimental.write_legacy_blend_file_format = False
objects()
modifiers()
constraints()
nodes()
animation()
packed()
scene()
keep_all()
path = save("everything.blend", compress=True)
bpy.ops.wm.open_mainfile(filepath=path)
facts()
with open(os.path.join(out, "everything.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")
print("facts", len(lines))

# A library with a tree of objects, and a file that links the tree, the material of it only indirectly.
bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
ma = D.materials.new("Bark")
ma.diffuse_color = (0.4, 0.2, 0.1, 1)
me = mesh("Tree")
me.materials.append(ma)
tree = D.objects.new("Tree", me)
wood = D.collections.new("Wood")
wood.objects.link(tree)
D.collections.new("Unused").use_fake_user = True
wood.use_fake_user = True
save("library.blend", compress=True)
bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
here = os.path.abspath(os.path.join(out, "linked.blend"))
bpy.ops.wm.save_as_mainfile(filepath=here, compress=True)
with D.libraries.load(os.path.join(os.path.dirname(here), "library.blend"), link=True, relative=True) as (src, dst):
    dst.collections = ["Wood"]
inst = link(D.objects.new("Forest", None))
inst.instance_type = "COLLECTION"
inst.instance_collection = D.collections["Wood"]
save("linked.blend", compress=True)
print("skipped:\n  " + "\n  ".join(notes))
