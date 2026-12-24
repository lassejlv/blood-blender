# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes a file with one of about everything, in whatever Blender runs it, from 2.63 on. What a
version does not know is left out.

blender-3.6.9-linux-x64/blender --background --factory-startup --python tools/make_versions.py -- fixtures/v306.blend

Blender 5.3.1 then says what the file is today:

~/blender/blender --background --factory-startup --python tools/make_versions.py -- fixtures/v306.blend fixtures/v306_now.blend
"""
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
if len(args) == 2:
    bpy.ops.wm.open_mainfile(filepath=args[0])
    bpy.ops.wm.save_as_mainfile(filepath=args[1], compress=True)
    sys.exit()

D = bpy.data
V = bpy.app.version
old = V < (2, 80, 0)
sc = bpy.context.scene


def attempt(what):
    try:
        return what()
    except Exception as e:
        print("left out:", str(e).strip().split("\n")[0][:120])


def link(ob):
    (sc.objects if old else sc.collection.objects).link(ob)
    return ob


def put(owner, **fields):
    for name, value in fields.items():
        try:
            setattr(owner, name, value)
        except Exception:
            pass


def choices(cls, name):
    rna = getattr(bpy.types, cls, None)
    return [i.identifier for i in rna.bl_rna.properties[name].enum_items] if rna else []


me = D.meshes.new("Pyramid")
me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0.25), (-1, 1, 0), (0, 0, 1.5)], [],
               [(0, 1, 2, 3), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
attempt(lambda: (me.uv_textures if old else me.uv_layers).new(name="Uv"))
attempt(lambda: (me.uv_textures if old else me.uv_layers).new(name="Other"))
attempt(lambda: me.vertex_colors.new(name="Paint"))
for kind in ("FLOAT", "INT", "FLOAT_VECTOR", "FLOAT_COLOR", "BYTE_COLOR", "BOOLEAN", "FLOAT2"):
    attempt(lambda: me.attributes.new("a_" + kind, kind, "POINT"))
for name, values in (("crease", 0.5), ("bevel_weight", 0.25), ("use_seam", True), ("use_edge_sharp", True), ("use_freestyle_mark", True)):
    attempt(lambda: setattr(me.edges[1], name, values))
attempt(lambda: setattr(me.polygons[2], "use_smooth", True))
attempt(lambda: setattr(me.polygons[1], "material_index", 1))
attempt(lambda: setattr(me.vertices[2], "bevel_weight", 0.75))
attempt(lambda: setattr(me.polygons[0], "select", True))
attempt(lambda: setattr(me, "use_auto_smooth", True))
ob = link(D.objects.new("Pyramid", me))
ob.location, ob.rotation_euler, ob.scale = (1.5, -2.25, 0.1), (0.1, 0.2, 0.3), (1, 2, 0.5)
ob["number"], ob["words"], ob["list"], ob["group"] = 7, "blood", [1.0, 2.5], {"a": 1}
ob.vertex_groups.new(name="Left").add([0, 3], 0.75, "REPLACE")
ob.shape_key_add(name="Basis")
ob.shape_key_add(name="Tall").value = 0.4

# Materials with every shader node there is, one after the other.
sockets = 0


def fill(tree, starts, group=None):
    last = None
    names = sorted(n for n in dir(bpy.types) if n.startswith(starts))
    for i, name in enumerate(names):
        if name.endswith("Group") or "Custom" in name or "Simulation" in name or "Repeat" in name or "Foreach" in name or "Closure" in name:
            continue
        try:
            node = tree.nodes.new(name)
        except Exception:
            continue
        node.location = (200 * (i % 12), -300 * (i // 12))
        if last and last.outputs and node.inputs:
            for a, b in ((o, s) for o in last.outputs for s in node.inputs):
                if a.type == b.type and a.enabled and b.enabled:
                    tree.links.new(a, b)
                    break
        last = node


materials = []
for name in ("Red", "Green", "Nodes"):
    ma = D.materials.new(name)
    ma.diffuse_color = (0.8, 0.1, 0.05) if old else (0.8, 0.1, 0.05, 1)
    me.materials.append(ma)
    materials.append(ma)
put(materials[0], roughness=0.3, metallic=0.5, blend_method="HASHED", shadow_method="CLIP", use_backface_culling=True, specular_intensity=0.7)
sc.render.engine = "CYCLES" if "CYCLES" in choices("RenderSettings", "engine") else sc.render.engine
attempt(lambda: setattr(materials[2], "use_nodes", True))
attempt(lambda: fill(materials[2].node_tree, ("ShaderNode",)))
attempt(lambda: setattr(materials[1], "use_nodes", True))
bsdf = [n for n in materials[1].node_tree.nodes if n.type == "BSDF_PRINCIPLED"] if materials[1].node_tree else []
for n in bsdf:
    for s, v in (("Specular", 0.3), ("Transmission", 0.2), ("Subsurface", 0.1), ("Subsurface Color", (0.1, 0.8, 0.3, 1)), ("Sheen", 0.4), ("Clearcoat", 0.6), ("Emission", (0.2, 0.1, 0.9, 1)), ("Specular Tint", 0.5)):
        attempt(lambda: setattr(n.inputs[s], "default_value", v))
    for i in (0, 4, 7):
        attempt(lambda: n.inputs[i].keyframe_insert("default_value", frame=5))

# A node group that is used twice, one inside the other.
def groups():
    kind = "ShaderNodeTree"
    inner, outer = D.node_groups.new("Inner", kind), D.node_groups.new("Outer", kind)
    for g in (inner, outer):
        a, b = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
        if hasattr(g, "interface"):
            g.interface.new_socket("Amount", in_out="INPUT", socket_type="NodeSocketFloat").default_value = 0.25
            g.interface.new_socket("Colour", in_out="INPUT", socket_type="NodeSocketColor")
            g.interface.new_socket("Out", in_out="OUTPUT", socket_type="NodeSocketFloat")
            g.interface.new_panel("Panel")
        else:
            g.inputs.new("NodeSocketFloat", "Amount").default_value = 0.25
            g.inputs.new("NodeSocketColor", "Colour")
            g.outputs.new("NodeSocketFloat", "Out")
        g.links.new(a.outputs[0], b.inputs[0])
    outer.nodes.new("ShaderNodeGroup").node_tree = inner
    materials[1].node_tree.nodes.new("ShaderNodeGroup").node_tree = outer


attempt(groups)


def geometry():
    g = D.node_groups.new("Geometry", "GeometryNodeTree")
    fill(g, ("GeometryNode", "FunctionNode", "ShaderNode"))
    a, b = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    if hasattr(g, "interface"):
        for i, kind in enumerate(("Geometry", "Float", "Bool", "String", "Vector")):
            g.interface.new_socket("In " + kind, in_out="INPUT", socket_type="NodeSocket" + kind)
        g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        g.interface.new_socket("Weight", in_out="OUTPUT", socket_type="NodeSocketFloat")
    else:
        for i, kind in enumerate(("Geometry", "Float", "Bool", "String", "Vector")):
            g.inputs.new("NodeSocket" + kind, "In " + kind)
        g.outputs.new("NodeSocketGeometry", "Geometry")
        g.outputs.new("NodeSocketFloat", "Weight")
    g.links.new(a.outputs[0], b.inputs[0])
    m = ob.modifiers.new("Nodes", "NODES")
    m.node_group = g
    m.show_viewport = m.show_render = False
    for k in list(m.keys()):
        if k.endswith("_attribute_name"):
            m[k] = "a_FLOAT"


attempt(geometry)

for kind in choices("Modifier", "type"):
    if kind in ("NODES", "FLUID", "FLUID_SIMULATION", "SMOKE", "OCEAN") or kind.startswith(("GREASE", "GP_")):
        continue
    m = attempt(lambda: ob.modifiers.new(kind.title(), kind))
    if m:
        put(m, show_viewport=False, show_render=False)
for kind in choices("Constraint", "type"):
    attempt(lambda: ob.constraints.new(kind))
attempt(lambda: put(ob.field, type="WIND", strength=2.0))
attempt(lambda: put(ob.game.physics_type, x=1))

for kind in choices("Texture", "type"):
    t = attempt(lambda: D.textures.new(kind.title(), kind))
    if t:
        t.use_fake_user = True
        attempt(lambda: setattr(t, "use_color_ramp", True))
for i, kind in enumerate(choices("Light", "type") or choices("Lamp", "type")):
    la = (D.lamps if old else D.lights).new(kind.title(), kind)
    put(la, energy=2.0 + i, shadow_soft_size=0.3, use_nodes=i % 2 == 0, use_contact_shadow=True, cutoff_distance=12.0, use_custom_distance=True, use_shadow=i != 1)
    link(D.objects.new(kind.title(), la))
wo = D.worlds.new("Sky")
attempt(lambda: setattr(wo, "use_nodes", True))
attempt(lambda: fill(wo.node_tree, ("ShaderNodeTexEnv", "ShaderNodeBackg", "ShaderNodeOutputW")))
attempt(lambda: put(wo.mist_settings, use_mist=True, start=2, depth=30))
sc.world = wo

for kind in ("CURVE", "SURFACE", "FONT"):
    cu = D.curves.new(kind.title(), kind)
    if kind == "FONT":
        cu.body = "Blood"
    else:
        for form in ("BEZIER", "NURBS", "POLY"):
            s = attempt(lambda: cu.splines.new(form))
            if s and form == "BEZIER":
                s.bezier_points.add(2)
                for i, p in enumerate(s.bezier_points):
                    p.co, p.tilt = (i, i * i, 0), 0.1 * i
            elif s:
                s.points.add(3)
    put(cu, bevel_depth=0.05, extrude=0.1, use_path=True, twist_smooth=2)
    link(D.objects.new(kind.title(), cu))
la = D.lattices.new("Cage")
la.points_u = 3
link(D.objects.new("Cage", la)).parent = ob
mb = D.metaballs.new("Ball")
mb.elements.new()
link(D.objects.new("Ball", mb))
attempt(lambda: link(D.objects.new("Speaker", D.speakers.new("Speaker"))))
for kind in choices("LightProbe", "type"):
    attempt(lambda: link(D.objects.new(kind.title(), D.lightprobes.new(kind.title(), kind))))
for coll in ("hair_curves", "pointclouds", "volumes"):
    attempt(lambda: link(D.objects.new(coll, getattr(D, coll).new(coll))))
empty = link(D.objects.new("Empty", None))
put(empty, empty_draw_type="CUBE", empty_display_type="CUBE", rotation_mode="QUATERNION")
ca = D.cameras.new("Cam")
ca.lens, ca.clip_end = 85, 500
attempt(lambda: put(ca, dof_distance=3.0, dof_object=ob))
attempt(lambda: put(ca.dof, use_dof=True, focus_distance=3.0, aperture_fstop=2.0))
attempt(lambda: put(ca.gpu_dof, fstop=2.0))
sc.camera = link(D.objects.new("Cam", ca))


def armature():
    ar = D.armatures.new("Bones")
    rig = link(D.objects.new("Rig", ar))
    if old:
        sc.objects.active = rig
    else:
        bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    last = None
    for i in range(3):
        b = ar.edit_bones.new("Bone%d" % i)
        b.head, b.tail, b.parent, b.roll = (0, 0, i), (0, 0.1, i + 1), last, 0.2 * i
        if hasattr(b, "layers"):
            b.layers = [k in (i, 9) for k in range(32)]
        last = b
    bpy.ops.object.mode_set(mode="OBJECT")
    if hasattr(ar, "collections"):
        ar.collections.new("Named").assign(ar.bones[1])
    p = rig.pose.bones[2]
    c = p.constraints.new("IK")
    c.target, c.chain_count = ob, 2
    p.constraints.new("STRETCH_TO").target = empty
    p.rotation_mode = "XYZ"
    p["bone"] = 3.5
    if hasattr(rig.pose, "bone_groups"):
        g = rig.pose.bone_groups.new(name="Group")
        g.color_set = "THEME03"
        p.bone_group = g
        rig.pose.bones[0].bone_group = g
    for f, x in ((1, 0.0), (20, 0.6)):
        p.location.x = x
        p.keyframe_insert("location", frame=f)
    ob.modifiers["Armature"].object = rig


attempt(armature)

for frame, x in ((1, 0.0), (12, 3.0), (30, -1.5)):
    ob.location.x = x
    ob.keyframe_insert("location", index=0, frame=frame)
attempt(lambda: ob.keyframe_insert('modifiers["Array"].count', frame=3))
attempt(lambda: ob.keyframe_insert('["number"]', frame=3))
d = ob.driver_add("location", 2).driver
d.type, d.expression = "SCRIPTED", "a * 2"
v = d.variables.new()
v.name, v.type = "a", "TRANSFORMS"
v.targets[0].id = empty


def nla():
    ob.animation_data_create()
    act = D.actions.new("Strip")
    act.use_fake_user = True
    tr = empty.animation_data_create().nla_tracks.new()
    empty.keyframe_insert("location", frame=1)
    tr.strips.new("Strip", 10, empty.animation_data.action)


attempt(nla)


def particles():
    if old:
        sc.objects.active = ob
    ob.modifiers.new("Hair", "PARTICLE_SYSTEM")
    s = ob.particle_systems[-1].settings
    put(s, type="HAIR", count=3, hair_length=0.5)
    ob.particle_systems[-1].vertex_group_density = "Left"


attempt(particles)

seq = attempt(lambda: sc.sequence_editor_create())
strips = getattr(seq, "strips", None) or getattr(seq, "sequences", None) if seq else None
if strips is not None:
    made = []
    for i, kind in enumerate(("COLOR", "COLOR", "TEXT", "ADJUSTMENT", "CROSS", "GAMMA_CROSS", "WIPE", "GLOW", "TRANSFORM", "SPEED", "GAUSSIAN_BLUR", "MULTICAM", "ADD", "COLORMIX")):
        need = {"CROSS": 2, "GAMMA_CROSS": 2, "WIPE": 2, "ADD": 2, "COLORMIX": 2, "GLOW": 1, "TRANSFORM": 1, "SPEED": 1, "GAUSSIAN_BLUR": 1}.get(kind, 0)
        name = "length" if V >= (5, 0, 0) else "frame_end"
        first = [k for k in strips.bl_rna.functions["new_effect"].parameters.keys() if k in ("seq1", "input1")][0][:-1]
        extra = {first + str(k + 1): made[k] for k in range(need)}
        s = attempt(lambda: strips.new_effect(name=kind.title(), type=kind, channel=i + 1, frame_start=1, **{name: 40}, **extra))
        if s:
            made.append(s)
    for s in made[:3]:
        put(s, blend_type="ALPHA_OVER", blend_alpha=0.5)
        put(s.transform if hasattr(s, "transform") else s, offset_x=12, offset_y=-3, translate_start_x=12)
        for kind in choices("SequenceModifier", "type") or choices("StripModifier", "type"):
            attempt(lambda: s.modifiers.new(kind.title(), kind))
    attempt(lambda: strips.new_scene(name="Scene", scene=sc, channel=20, frame_start=1))
    attempt(lambda: made[0].keyframe_insert("blend_alpha", frame=2))


def compositor():
    if V >= (5, 0, 0):
        t = D.node_groups.new("Compositing", "CompositorNodeTree")
        sc.compositing_node_group = t
    else:
        sc.use_nodes = True
        t = sc.node_tree
    fill(t, ("CompositorNode",))


attempt(compositor)


def pencil():
    if hasattr(D, "grease_pencils_v3"):
        gp = D.grease_pencils_v3.new("Pencil")
    else:
        gp = D.grease_pencils.new("Pencil")
    if hasattr(gp, "materials"):
        ma = D.materials.new("Ink")
        D.materials.create_gpencil_data(ma)
        ma.grease_pencil.show_fill = True
        ma.grease_pencil.fill_color = (0.2, 0.3, 0.9, 0.5)
        gp.materials.append(ma)
        ob2 = link(D.objects.new("Pencil", gp))
        for owner in ("grease_pencil_modifiers", "modifiers"):
            for kind in choices("GpencilModifier", "type") if owner == "grease_pencil_modifiers" else [k for k in choices("Modifier", "type") if k.startswith("GREASE")]:
                attempt(lambda: getattr(ob2, owner).new(kind.title(), kind))
        for kind in choices("ShaderFx", "type"):
            attempt(lambda: ob2.shader_effects.new(kind.title(), kind))
    else:
        ob.grease_pencil = gp
    for n in range(2):
        layer = gp.layers.new("Layer%d" % n)
        put(layer, opacity=0.5 + 0.25 * n, pass_index=n)
        for f in (1, 7):
            frame = layer.frames.new(f)
            if hasattr(frame, "strokes"):
                s = frame.strokes.new()
                put(s, line_width=20 + n, use_cyclic=True, draw_mode="3DSPACE", display_mode="3DSPACE")
                s.points.add(4)
                for i, p in enumerate(s.points):
                    p.co, p.pressure = (i, f, n), 0.25 * i + 0.1
                    put(p, strength=0.8)
            else:
                frame.drawing.add_strokes([4, 3])
                for i, p in enumerate(frame.drawing.strokes[0].points):
                    p.position, p.radius = (i, f, n), 0.02 * i + 0.01


attempt(pencil)

im = D.images.new("Checker", 8, 4)
if old:
    im.pack(as_png=True)
else:
    im.pack()
im.use_fake_user = True
attempt(lambda: put(D.movieclips, x=0))
mask = attempt(lambda: D.masks.new("Mask"))
if mask:
    mask.use_fake_user = True
    s = mask.layers.new(name="Layer").splines.new()
    s.points.add(3)
D.texts.new("Notes").write("one\ntwo\n")
gr = attempt(lambda: (D.groups if old else D.collections).new("Set"))
gr.objects.link(ob)
gr.use_fake_user = True
attempt(lambda: put(empty, dupli_type="GROUP", dupli_group=gr, instance_type="COLLECTION", instance_collection=gr))
if not old:
    sc.collection.children.link(gr)
    attempt(lambda: put(gr, hide_viewport=True))
attempt(lambda: D.linestyles.new("Lines"))
attempt(lambda: sc.view_layers.new("Second") if not old else sc.render.layers.new("Second"))
attempt(lambda: put(sc.render, use_freestyle=True))
attempt(lambda: sc.keying_sets.new(name="Keys").paths.add(ob, "location"))
sc.frame_end = 77
put(sc.render, resolution_x=640, fps=25, use_motion_blur=True, filter_size=1.2)
attempt(lambda: put(sc.eevee, taa_samples=8, use_gtao=True, use_bloom=True, use_ssr=True, shadow_cube_size="1024", use_soft_shadows=False))
attempt(lambda: put(sc.cycles, samples=64, use_denoising=True))
attempt(lambda: put(sc.tool_settings, use_snap=True, proportional_edit="ENABLED", use_proportional_edit=True))
attempt(lambda: put(sc.view_settings, look="High Contrast", exposure=0.5))
sc.timeline_markers.new("Here").frame = 9
sc.frame_set(1)
(bpy.context.user_preferences if V < (2, 80, 0) else bpy.context.preferences).filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=args[0], compress=True)
print("MADE", args[0], V)
