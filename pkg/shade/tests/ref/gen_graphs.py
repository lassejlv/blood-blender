# SPDX-License-Identifier: GPL-3.0-or-later
"""Whole materials, rendered by the real Cycles, for the graph evaluator.

For every material: graph_NAME.txt is the node tree as text; graph_NAME.tab has one row per
pixel: the radiance, then the AOV outputs. The first line of the text says which points the rows
belong to and how wide each AOV is. graph_points_flat.tab and graph_points_smooth.tab describe the
points: position, normal, true normal, tangent, backfacing, generated, UV, two colour and two
number attributes (Ca with alpha, Cb, fa, fb), the UV tangent with its sign, and the corners of
the triangle: three world positions, UVs, generated coordinates and object-space normals.
graph_context.tab holds the object's matrix, the camera's matrices and the sun."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blender_ref as ref
from blender_ref import Builder, bpy, mathutils, np
from dump_graph import dump

rng = np.random.default_rng(3)
N = 14
COUNT = N * N
SUN = np.array([0.45, 0.25, 0.75])
SUN /= np.linalg.norm(SUN)
MATRIX = mathutils.Matrix.LocRotScale((1.5, -2.0, 0.7), mathutils.Euler((0.4, -0.3, 1.1)), (1.4, 0.8, 2.0))


def rows(m, n=3):
    return [x for r in list(m)[:n] for x in r]


def corners(me, position, smooth):
    """For each pixel, the corners of the triangle it sees."""
    me.calc_loop_triangles()
    inv = MATRIX.inverted()
    lo, hi = np.array(me.vertices[0].co), np.array(me.vertices[0].co)
    for v in me.vertices:
        lo, hi = np.minimum(lo, v.co), np.maximum(hi, v.co)
    size = np.where(hi - lo == 0, 1, hi - lo)
    normals = me.corner_normals
    uv = me.uv_layers[0].data
    faces = {}
    for t in me.loop_triangles:
        faces.setdefault(t.polygon_index, []).append(t)
    out = []
    for i, p in enumerate(position):
        best = None
        for t in faces[i]:
            a, b, c = (np.array(MATRIX @ me.vertices[v].co) for v in t.vertices)
            u, v = np.linalg.lstsq(np.stack([b - a, c - a], 1), p - a, rcond=None)[0]
            inside = min(u, v, 1 - u - v)
            if best is None or inside > best[0]:
                best = inside, t
        assert best[0] > 1e-3
        t = best[1]
        co = [np.array(me.vertices[v].co) for v in t.vertices]
        out.append(np.concatenate([np.array(MATRIX @ mathutils.Vector(c)) for c in co] + [np.array(uv[l].uv) for l in t.loops]
                                  + [(c - lo) / size for c in co] + [np.array(normals[l].vector) for l in t.loops]))
    return np.array(out)


POINTS = set()


def render(name, build, smooth=False):
    s = ref.reset()
    c = s.cycles
    c.max_bounces = 0
    c.light_sampling_threshold = 0
    c.blur_glossy = 0
    c.use_light_tree = False
    s.frame_set(37)
    b = Builder()
    b.mat.cycles.emission_sampling = "NONE"
    b.columns = {"Cb": np.zeros((1, 3)), "fa": np.zeros(1), "fb": np.zeros(1)}
    r = np.random.default_rng(5)
    z = r.uniform(0.15, 1, COUNT)
    phi = r.uniform(0, 6.2831853, COUNT)
    q = np.sqrt(1 - z * z)
    nn = np.stack([q * np.cos(phi), q * np.sin(phi), z], 1)
    cols = {"Cb": r.uniform(0, 1, (COUNT, 3)), "fa": r.uniform(0, 1, COUNT), "fb": r.uniform(-2, 2, COUNT)}
    me = ref.tilted_mesh(N, nn, r.uniform(size=COUNT) < 0.3, cols)
    ca = me.color_attributes.new("Ca", "FLOAT_COLOR", "CORNER")
    ca.data.foreach_set("color", np.repeat(r.uniform(0.05, 1, (COUNT, 4)), 4, 0).astype(np.float32).ravel())
    uv = me.uv_layers.new(name="UVMap")
    base = np.array([(0, 0), (1, 0), (1, 1), (0, 1)])
    a = r.uniform(-0.4, 0.4, (COUNT, 1, 2))
    uv.data.foreach_set("uv", (r.uniform(0, 1, (COUNT, 1, 2)) + base[None] * 0.3 + base[None][:, :, ::-1] * a).astype(np.float32).ravel())
    me.transform(MATRIX.inverted())
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(COUNT, bool))
        me.update()
        flat = np.array([p.normal for p in me.polygons for _ in range(4)])
        bent = flat + r.uniform(-0.25, 0.25, (COUNT * 4, 3))
        me.normals_split_custom_set(bent / np.linalg.norm(bent, axis=1)[:, None])
    me.materials.append(b.mat)
    ob = bpy.data.objects.new("q", me)
    ob.matrix_world = MATRIX
    ob.color = (0.3, 0.6, 0.9, 0.5)
    ob.pass_index = 7
    b.mat.pass_index = 3
    for ray in ("shadow", "diffuse", "glossy", "transmission", "volume_scatter"):
        setattr(ob, "visible_" + ray, False)
    s.collection.objects.link(ob)
    helper = bpy.data.objects.new("helper", None)
    helper.matrix_world = mathutils.Matrix.LocRotScale((0.5, 1, 2), mathutils.Euler((0.1, 0.7, -0.2)), (1, 2, 0.5))
    s.collection.objects.link(helper)
    sun = bpy.data.lights.new("s", "SUN")
    sun.angle = 0
    sun.energy = 1
    so = bpy.data.objects.new("s", sun)
    so.rotation_mode = "QUATERNION"
    so.rotation_quaternion = mathutils.Vector(SUN).to_track_quat("Z", "Y")
    s.collection.objects.link(so)
    ref.ortho_camera(s, N)
    bpy.context.view_layer.update()

    out = b.nt.nodes.new("ShaderNodeOutputMaterial")
    b.output = out
    b.helper = helper
    shader, aovs = build(b)
    if shader:
        b.nt.links.new(shader, out.inputs["Surface"])
    widths = [b.aov("t%02d" % i, o) for i, o in enumerate(aovs)]
    text = dump(b.nt)
    g = b.nt.nodes.new("ShaderNodeNewGeometry")
    tc = b.nt.nodes.new("ShaderNodeTexCoord")
    at = b.nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "Ca"
    measured = [g.outputs[k] for k in ("Position", "Normal", "True Normal", "Tangent", "Backfacing")]
    measured += [tc.outputs["Generated"], tc.outputs["UV"], at.outputs["Color"], at.outputs["Alpha"]]
    measured += [b.attr(k) for k in ("Cb", "fa", "fb")]
    for k, o in (("UVMap.tangent", "Vector"), ("UVMap.tangent_sign", "Fac")):
        t = b.nt.nodes.new("ShaderNodeAttribute")
        t.attribute_name = k
        measured.append(t.outputs[o])
    mw = [b.aov("m%02d" % i, o) for i, o in enumerate(measured)]
    layers = ref.render_layers(s)
    f = lambda k, w: layers[k].reshape(COUNT, -1)[:, :w]
    points = "smooth" if smooth else "flat"
    if points not in POINTS:
        POINTS.add(points)
        table = [f("m%02d" % i, w) for i, w in enumerate(mw)]
        ref.save("graph_points_" + points, *table, corners(me, table[0], smooth))
    if name != "principled_sss":
        ref.save("graph_" + name, f("Combined", 3), *[f("t%02d" % i, w) for i, w in enumerate(widths)])
    with open(os.path.join(ref.DATA, "graph_%s.txt" % name), "w") as fh:
        fh.write("# " + " ".join([points, *map(str, widths)]) + "\n" + text)
    if name == "inputs":
        dg = bpy.context.evaluated_depsgraph_get()
        cam = s.camera
        flip = mathutils.Matrix.Diagonal((1, 1, -1, 1))
        w2c = flip @ cam.matrix_world.inverted()
        proj = cam.calc_matrix_camera(dg, x=N, y=N) @ cam.matrix_world.inverted()
        window = mathutils.Matrix.Translation((0.5, 0.5, 0)) @ mathutils.Matrix.Diagonal((0.5, 0.5, 1, 1)) @ proj
        ref.save("graph_context", np.array([rows(MATRIX) + rows(w2c) + rows(window, 4) + list(SUN)]))


def simple(idname, props, inputs):
    return lambda b: (b.node(idname, props, inputs).outputs[0], [])


def inputs(b):
    """Every node that only reads the point, the object, the camera or the ray."""
    o = []
    g = b.node("ShaderNodeNewGeometry")
    o += [g.outputs[k] for k in ("Incoming", "Parametric")][:1]
    tc = b.node("ShaderNodeTexCoord")
    o += [tc.outputs[k] for k in ("Normal", "Object", "Camera", "Window", "Reflection")]
    tc2 = b.node("ShaderNodeTexCoord", {"object": b.helper})
    o.append(tc2.outputs["Object"])
    cd = b.node("ShaderNodeCameraData")
    o += list(cd.outputs)
    oi = b.node("ShaderNodeObjectInfo")
    o += [oi.outputs[k] for k in ("Location", "Color", "Alpha", "Object Index", "Material Index")]
    lp = b.node("ShaderNodeLightPath")
    o += [lp.outputs[k] for k in ("Is Camera Ray", "Is Shadow Ray", "Ray Length", "Ray Depth")]
    for idname, inp in (("ShaderNodeFresnel", {"IOR": "fa"}), ("ShaderNodeLayerWeight", {"Blend": "fa"})):
        o += list(b.node(idname, {}, inp).outputs)
    for axis in "XYZ":
        o.append(b.node("ShaderNodeTangent", {"axis": axis}).outputs[0])
    o.append(b.node("ShaderNodeTangent", {"direction_type": "UV_MAP"}).outputs[0])
    o.append(b.node("ShaderNodeUVMap", {"uv_map": "UVMap"}).outputs[0])
    v = b.node("ShaderNodeVertexColor", {"layer_name": "Ca"})
    o += list(v.outputs)
    a = b.node("ShaderNodeAttribute", {"attribute_name": "Ca"})
    o += [a.outputs["Fac"], a.outputs["Vector"]]
    m = b.node("ShaderNodeAttribute", {"attribute_name": "nothing"})
    o += [m.outputs["Color"], m.outputs["Fac"], m.outputs["Alpha"]]
    return None, o


def transforms(b):
    out = []
    for kind in ("POINT", "VECTOR", "NORMAL"):
        for f in ("WORLD", "OBJECT", "CAMERA"):
            for t in ("WORLD", "OBJECT", "CAMERA"):
                if f != t:
                    out.append(b.node("ShaderNodeVectorTransform", {"vector_type": kind, "convert_from": f, "convert_to": t}, {"Vector": "Cb"}).outputs[0])
    return None, out


def conversions(b):
    """Links between numbers, whole numbers, vectors and colours, through reroutes and a group."""
    tree = bpy.data.node_groups.new("G", "ShaderNodeTree")
    tree.interface.new_socket("A", in_out="INPUT", socket_type="NodeSocketFloat")
    tree.interface.new_socket("C", in_out="INPUT", socket_type="NodeSocketColor")
    tree.interface.new_socket("R", in_out="OUTPUT", socket_type="NodeSocketVector")
    gi, go = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    mx = tree.nodes.new("ShaderNodeMixRGB")
    mx.blend_type = "MULTIPLY"
    mx.inputs[2].default_value = (0.2, 0.9, 0.5, 1)
    tree.links.new(gi.outputs[0], mx.inputs[0])
    tree.links.new(gi.outputs[1], mx.inputs[1])
    tree.links.new(mx.outputs[0], go.inputs[0])
    grp = b.nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = tree
    b.nt.links.new(b.attr("Cb"), grp.inputs[0])
    b.nt.links.new(b.attr("fa"), grp.inputs[1])
    re = b.nt.nodes.new("NodeReroute")
    b.nt.links.new(b.node("ShaderNodeAttribute", {"attribute_name": "Ca"}).outputs["Color"], re.inputs[0])
    i1 = b.node("FunctionNodeIntegerMath", {"operation": "ADD"}, {"Value": "fb", "Value_001": re.outputs[0], "Value_002": "Cb"})
    i2 = b.node("FunctionNodeIntegerMath", {"operation": "MULTIPLY_ADD"}, {"Value": i1.outputs[0], "Value_001": 3, "Value_002": b.node("FunctionNodeInputInt", {"integer": 5}).outputs[0]})
    m1 = b.node("ShaderNodeMath", {"operation": "MULTIPLY", "use_clamp": True}, {"Value": re.outputs[0], "Value_001": "Cb"})
    v1 = b.node("ShaderNodeVectorMath", {"operation": "ADD"}, {"Vector": "fb", "Vector_001": i2.outputs[0]})
    ramp = b.node("ShaderNodeValToRGB", {}, {"Fac": "Cb"})
    ramp.color_ramp.interpolation = "B_SPLINE"
    curve = b.node("ShaderNodeRGBCurve", {}, {"Fac": 0.7, "Color": "Cb"})
    curve.mapping.curves[1].points.new(0.3, 0.8)
    curve.mapping.curves[3].points.new(0.6, 0.2)
    mr = b.node("ShaderNodeMapRange", {}, {"Value": "fb", "From Min": "fa", "To Max": 2.5})
    gc = b.node("FunctionNodeGetVectorComponent", {}, {"Vector": "Cb", "Index": "fb"})
    st = b.node("ShaderNodeMix", {"data_type": "RGBA", "blend_type": "OVERLAY"}, {"Factor_Float": "fb", "A_Color": "Cb", "B_Color": "fa"})
    return None, [grp.outputs[0], i2.outputs[0], m1.outputs[0], v1.outputs[0], ramp.outputs[0], curve.outputs[0], mr.outputs[0], gc.outputs[0], next(x for x in st.outputs if x.identifier == "Result_Color")]


def closures(b):
    """A tree of mixed and added closures with varying parameters."""
    d = b.node("ShaderNodeBsdfDiffuse", {}, {"Color": "Cb", "Roughness": "fa"}).outputs[0]
    t = b.node("ShaderNodeBsdfTranslucent", {}, {"Color": "Cb"}).outputs[0]
    g = b.node("ShaderNodeBsdfAnisotropic", {"distribution": "GGX"}, {"Color": "Cb", "Roughness": "fa", "Anisotropy": 0.6, "Rotation": 0.2}).outputs[0]
    e = b.node("ShaderNodeEmission", {}, {"Color": "Cb", "Strength": 0.4}).outputs[0]
    x = b.node("ShaderNodeBsdfTransparent").outputs[0]
    m1 = b.node("ShaderNodeMixShader", {}, {"Fac": "fa", "Shader": d, "Shader_001": t}).outputs[0]
    m2 = b.node("ShaderNodeMixShader", {}, {"Fac": "fb", "Shader": g, "Shader_001": e}).outputs[0]
    ad = b.node("ShaderNodeAddShader", {}, {"Shader": m1, "Shader_001": m2}).outputs[0]
    return b.node("ShaderNodeMixShader", {}, {"Fac": 0.25, "Shader": ad, "Shader_001": x}).outputs[0], []


def bump(b):
    """Bump on bump, from positions, UVs, generated coordinates and an attribute."""
    g = b.node("ShaderNodeNewGeometry")
    tc = b.node("ShaderNodeTexCoord")
    h1 = b.node("ShaderNodeVectorMath", {"operation": "SINE"}, {"Vector": g.outputs["Position"]})
    b1 = b.node("ShaderNodeBump", {}, {"Strength": 0.7, "Distance": 0.6, "Filter Width": 0.1, "Height": h1.outputs[0]})
    h2 = b.node("ShaderNodeVectorMath", {"operation": "MULTIPLY"}, {"Vector": tc.outputs["UV"], "Vector_001": tc.outputs["Object"]})
    b2 = b.node("ShaderNodeBump", {"invert": True}, {"Strength": "fa", "Distance": 1.5, "Filter Width": 0.3, "Height": h2.outputs[0], "Normal": b1.outputs[0]})
    h3 = b.node("ShaderNodeVectorMath", {"operation": "DOT_PRODUCT"}, {"Vector": tc.outputs["Generated"], "Vector_001": tc.outputs["Window"]})
    b3 = b.node("ShaderNodeBump", {}, {"Distance": 4.0, "Height": h3.outputs["Value"]})
    d = b.node("ShaderNodeBsdfDiffuse", {}, {"Color": "Cb", "Normal": b2.outputs[0]}).outputs[0]
    k = b.node("ShaderNodeBsdfAnisotropic", {"distribution": "MULTI_GGX"}, {"Roughness": 0.4, "Normal": b3.outputs[0]}).outputs[0]
    return b.node("ShaderNodeAddShader", {}, {"Shader": d, "Shader_001": k}).outputs[0], [b1.outputs[0], b2.outputs[0], b3.outputs[0]]


def displacement(b):
    """Displacement shown as bump."""
    b.mat.displacement_method = "BUMP"
    g = b.node("ShaderNodeNewGeometry")
    h = b.node("ShaderNodeVectorMath", {"operation": "SINE"}, {"Vector": g.outputs["Position"]})
    d = b.node("ShaderNodeDisplacement", {}, {"Height": h.outputs[0], "Midlevel": 0.2, "Scale": 0.5})
    b.nt.links.new(d.outputs[0], b.output.inputs["Displacement"])
    p = b.node("ShaderNodeBsdfPrincipled", {}, {"Base Color": "Cb", "Roughness": 0.6, "Coat Weight": "fa"})
    return p.outputs[0], [g.outputs["Normal"], d.outputs[0]]


def normal_maps(b):
    o = []
    for space in ("TANGENT", "OBJECT", "WORLD", "BLENDER_OBJECT", "BLENDER_WORLD"):
        for conv in ("OPENGL", "DIRECTX"):
            o.append(b.node("ShaderNodeNormalMap", {"space": space, "convention": conv}, {"Color": "Cb", "Strength": 1.0 if conv == "OPENGL" else 0.6}).outputs[0])
    d = b.node("ShaderNodeBsdfPrincipled", {}, {"Base Color": "Cb", "Roughness": 0.3, "Normal": o[0]})
    return d.outputs[0], o


def smooth_bump(b):
    """Bump from the interpolated normal itself."""
    tc = b.node("ShaderNodeTexCoord")
    h = b.node("ShaderNodeVectorMath", {"operation": "MULTIPLY"}, {"Vector": tc.outputs["Normal"], "Vector_001": tc.outputs["UV"]})
    n = b.node("ShaderNodeBump", {}, {"Distance": 2.0, "Filter Width": 0.2, "Height": h.outputs[0]})
    d = b.node("ShaderNodeBsdfDiffuse", {}, {"Color": "Cb", "Roughness": 0.5, "Normal": n.outputs[0]})
    return d.outputs[0], [n.outputs[0]]


def layers(b):
    """Every layer of the Principled BSDF on a bent normal; the coat keeps the surface's own."""
    n = b.node("ShaderNodeNormalMap", {}, {"Color": "Cb", "Strength": 0.3})
    p = {"Base Color": "Cb", "Roughness": "fa", "Metallic": 0.3, "Transmission Weight": 0.2, "Coat Weight": 0.7, "Coat Roughness": 0.4,
         "Coat Tint": (0.5, 0.7, 0.9, 1), "Anisotropic": 0.6, "Anisotropic Rotation": 0.1, "Specular Tint": (0.4, 0.8, 1, 1),
         "Emission Color": "Cb", "Emission Strength": 0.2, "Alpha": 0.9, "Thin Film Thickness": 300.0, "Normal": n.outputs[0]}
    return b.node("ShaderNodeBsdfPrincipled", {}, p).outputs[0], []


def textures(b):
    out = []
    for kind, props, sockets in (
        ("Noise", {"noise_dimensions": "4D", "noise_type": "HYBRID_MULTIFRACTAL"}, {"W": "fb", "Detail": 1.5, "Gain": "fa"}),
        ("Voronoi", {"feature": "SMOOTH_F1", "distance": "MANHATTAN", "normalize": True}, {"Smoothness": "fa"}),
        ("Gabor", {"gabor_type": "3D"}, {"Orientation 3D": "Cb", "Anisotropy": "fa"}),
        ("Brick", {"squash": 0.8, "offset_frequency": 3}, {"Bias": "fb", "Color1": "Cb"}),
        ("Gradient", {"gradient_type": "RADIAL"}, {}),
        ("Wave", {"wave_type": "RINGS", "rings_direction": "SPHERICAL", "wave_profile": "TRI"}, {"Distortion": "fb"}),
        ("Magic", {"turbulence_depth": 6}, {"Distortion": "fa"}),
        ("Checker", {}, {"Color2": "Cb"}),
        ("WhiteNoise", {"noise_dimensions": "2D"}, {"Vector": "Cb"}),
    ):
        node = b.node("ShaderNodeTex" + kind, props, sockets)
        out.extend(s for s in node.outputs if s.enabled)
    out.extend(b.node("ShaderNodeRadialTiling", {"normalize": True}, {"Vector": "Cb", "Roundness": "fa"}).outputs)
    out.append(b.node("ShaderNodeBlackbody", {}, {"Temperature": 3100.0}).outputs[0])
    out.append(b.node("ShaderNodeWavelength", {}, {"Wavelength": 570.0}).outputs[0])
    out.append(b.node("ShaderNodeTexSky", {"sky_type": "HOSEK_WILKIE", "sun_direction": (0.6, 0, 0.8)}, {"Vector": "Cb"}).outputs[0])
    return None, out


render("inputs", inputs)
render("textures", textures)
render("transforms", transforms)
render("conversions", conversions)
render("closures", closures)
render("bump", bump)
render("displacement", displacement)
render("normal_maps", normal_maps)
render("smooth_inputs", inputs, True)
render("smooth_bump", smooth_bump, True)
render("smooth_displacement", displacement, True)
render("smooth_normal_maps", normal_maps, True)
render("layers", layers)
render("smooth_layers", layers, True)
for dist in ("MICROFIBER", "ASHIKHMIN"):
    render("sheen_" + dist.lower(), simple("ShaderNodeBsdfSheen", {"distribution": dist}, {"Roughness": "fa", "Color": "Cb"}))
for comp in ("DIFFUSE", "GLOSSY"):
    render("toon_" + comp.lower(), simple("ShaderNodeBsdfToon", {"component": comp}, {"Size": "fa", "Smooth": 0.25, "Color": "Cb"}))
render("ashikhmin", simple("ShaderNodeBsdfAnisotropic", {"distribution": "ASHIKHMIN_SHIRLEY"}, {"Roughness": 0.55, "Anisotropy": "fa", "Color": "Cb"}))
render("sss_fallback", simple("ShaderNodeSubsurfaceScattering", {"falloff": "BURLEY"}, {"Scale": 0.0, "Color": "Cb"}))
render("principled_sss", simple("ShaderNodeBsdfPrincipled", {"subsurface_method": "RANDOM_WALK_SKIN"}, {"Subsurface Weight": "fa", "Base Color": "Cb", "Roughness": 0.6}))
film = {"Thin Film Thickness": 400.0, "Thin Film IOR": 1.4}
for dist in ("BECKMANN", "GGX", "MULTI_GGX"):
    low = dist.lower()
    render("glass_" + low, simple("ShaderNodeBsdfGlass", {"distribution": dist}, dict({"Color": "Cb", "Roughness": "fa", "Anisotropy": 0.5, "IOR": 1.4}, **film)))
    render("f82_" + low, simple("ShaderNodeBsdfMetallic", {"distribution": dist, "fresnel_type": "F82"}, {"Base Color": "Cb", "Edge Tint": "fa", "Roughness": 0.5, "Anisotropy": "fa", "Rotation": 0.3}))
    render("conductor_" + low, simple("ShaderNodeBsdfMetallic", {"distribution": dist, "fresnel_type": "PHYSICAL_CONDUCTOR"}, dict({"IOR": "Cb", "Extinction": (3.9, 2.4, 1.7), "Roughness": "fa"}, **film)))
    if dist != "MULTI_GGX":
        render("refraction_" + low, simple("ShaderNodeBsdfRefraction", {"distribution": dist}, {"Color": "Cb", "Roughness": "fa", "IOR": 1.2}))
