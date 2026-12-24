# SPDX-License-Identifier: GPL-3.0-or-later
"""Splits the feature list into units of work that do not overlap, in an order that unlocks the most.

    python3 units.py [--data data] [--markdown order.md]

Every feature goes to the first unit that takes it, and the script fails when one is left over, so
the units always add up to the list. "after" names the units whose code a unit builds on; units of
one wave can run side by side.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# id, wave, package, after, patterns on the key, what it is
UNITS = [
    # Taken out first, because later patterns are wider.
    ("addons", 6, "pkg/addons", ["python"], [], "Rigify, Node Wrangler, VR inspection and the translation tools"),
    ("blendfile", 2, "pkg/blendfile", [], [r"format\.blend$", r"op\.wm\.(open|save|revert|recover|read|append|link|lib_|id_linked|blend_|previews|clear_recent|quit|set_working)", r"op\.file\.(pack|unpack|make_paths|report_missing|find_missing|autopack)", r"op\.(ed)\.", r"op\.cachefile"], "Open, save, append and link .blend files; undo; packing"),
    ("formats", 2, "pkg/formats", [], [r"op\.wm\.(obj|stl|ply|spz)_", r"op\.(import|export)_scene\.gltf", r"op\.collection\.(ex|im)porter", r"op\.collection\.export", r"op\.wm\.collection_export"], "OBJ, STL, PLY, SPZ and glTF, connected to the document"),
    ("formats-large", 4, "pkg/formats_large", ["formats", "animation"], [r"op\.wm\.(usd|alembic|fbx|otio)_", r"op\.(import|export)_scene\.fbx", r"op\.(import|export)_anim", r"op\.import_curve", r"op\.wm\.grease_pencil_(im|ex)port", r"op\.object\.volume_import"], "USD, Alembic, FBX, BVH, SVG, PDF and OTIO"),
    ("image-formats", 2, "pkg/pixels", [], [r"format\.image", r"view_transform\.", r"setting\.(image|color)\."], "Image files and view transforms"),
    ("video", 4, "pkg/video", ["image-formats"], [r"format\.(container|video|audio)", r"setting\.ffmpeg"], "Movie files and sound, through FFmpeg"),

    ("scene-render", 2, "pkg/trace", [], [r"engine\.CYCLES", r"setting\.cycles", r"light\.", r"camera\.", r"setting\.(render|layer|bake)\.", r"op\.(render|cycles|camera)\.", r"op\.object\.(bake|light_linking|camera)"], "The path tracer rendering the document: lights, cameras, passes, baking and every setting"),
    ("shader-nodes", 2, "pkg/shade", [], [r"node\.Shader(?!NodeGroup)", r"op\.(material|world|texture)\.", r"op\.object\.material_slot"], "Shader nodes, materials and worlds. The value nodes also serve geometry and the compositor"),
    ("compositor", 2, "pkg/compositor", ["image-formats"], [r"node\.Compositor", r"op\.scene\..*compositor", r"op\.node\.cryptomatte"], "The compositor and its nodes"),

    ("transform", 2, "pkg/transform", [], [r"op\.transform\.", r"editing\.", r"object_data\."], "Move, rotate, scale, slide, snap and proportional editing, parenting and instancing"),
    ("mesh-select", 2, "pkg/mesh_select", [], [r"op\.mesh\..*(select|hide|reveal|loop_to_region|region_to_loop)", r"mode\.EDIT_MESH$"], "Choosing parts of a mesh"),
    ("mesh-build", 2, "pkg/mesh_edit", [], [r"op\.mesh\.(primitive|extrude|dupli|duplicate|spin|screw|inset|bevel|subdivide|unsubdivide|loopcut|offset|bridge|fill|edge_face|beautify|poke|quads|tris|solidify|wireframe|knife|bisect|intersect|convex|symmetr|separate|split|rip|decimate|polybuild)"], "Adding and cutting geometry: primitives, extrude, bevel, inset, loop cut, knife, booleans"),
    ("mesh-clean", 2, "pkg/mesh_clean", [], [r"op\.mesh\.", r"op\.geometry\.", r"python\.bmesh\.ops"], "Merging, dissolving, smoothing, normals, attributes and the BMesh operators"),
    ("modifiers-make", 2, "pkg/modifiers", [], [r"modifier\.(ARRAY|BEVEL|BOOLEAN|BUILD|DECIMATE|EDGE_SPLIT|MASK|MIRROR|MULTIRES|REMESH|SCREW|SKIN|SOLIDIFY|SUBSURF|TRIANGULATE|WELD|WIREFRAME)$", r"op\.object\.(modifier|multires|skin|voxel|quadriflow|subdivision)"], "Modifiers that make geometry, and the modifier stack"),
    ("modifiers-deform", 2, "pkg/deform", [], [r"modifier\.(?!GREASE|LINEART|NODES|OCEAN|EXPLODE|.*VOLUME)", r"op\.object\.(.*_bind|hook|vertex_|shape_key|data_transfer|datalayout|join_shapes|update_shapes|vertex_parent)", r"op\.lattice", r"object\.LATTICE"], "Modifiers that bend, weigh and transfer; vertex groups, shape keys, hooks and lattices"),
    ("geometry-core", 2, "pkg/geonodes", [], [r"node\.Function", r"node\.Node", r"node\.\w+NodeGroup$", r"modifier\.NODES", r"node\.GeometryNode(Accumulate|Attribute|Blur|Capture|Field|InputNamed|InputPosition|InputIndex|InputID|InputNormal|InputRadius|InputSceneTime|IndexSwitch|MenuSwitch|Switch|JoinGeometry|RemoveAttribute|RenameAttribute|Repeat|Simulation|Foreach|SampleIndex|SampleNearest$|Separate|SetPosition|SetID|SetGeometryName|Sort|Store(?!NamedGrid)|Transform$|TransferAttributes|Viewer|Warning|IsViewport|Bake|GetAttributeNames|Delete|Duplicate|List|CombineList|FilterList|ClosureToList|GetGeometryBundle|SetGeometryBundle|TagFilter|GetGeometryComponent|StringJoin|GeometryMaterials)"], "The evaluator of geometry nodes: fields, attributes, zones, bundles, lists, and the value and text nodes"),
    ("uv-edit", 2, "pkg/uv", [], [r"op\.uv\.", r"op\.sculpt\.uv"], "The UV editor's operators over the uv package"),
    ("objects", 2, "pkg/objects", ["transform"], [r"op\.object\.(?!.*(particle|grease|gpencil|lineart|geometry_node|simulation_nodes|quick_|forcefield|ocean|explode|constraint|lightprobe|override|paths_|shaderfx|posemode|effector|fluid|curves_|pointcloud|volume))", r"op\.(collection|scene|marker)\.(?!.*(freestyle|gpencil|gltf))", r"object\.(MESH|EMPTY|SPEAKER|LIGHT|CAMERA)$", r"mode\.OBJECT"], "Objects, collections and scenes: add, copy, join, link, hide, select, apply"),
    ("window", 2, "app", [], [r"op\.(screen|view2d|workspace|gizmogroup)\.", r"op\.view3d\.", r"editor\.VIEW_3D", r"setting\.shading", r"setting\.display", r"engine\.BLENDER_WORKBENCH", r"keymap\.", r"template\."], "Areas, regions, the 3D view with solid shading, navigation, shortcuts and workspaces"),

    ("geometry-mesh", 3, "pkg/geonodes_mesh", ["geometry-core"], [r"node\.GeometryNode(Mesh(?!ToVolume|ToDensity|ToSDF|ToCurve)|InputMesh|InputEdge|InputShade|SetShade|SetMeshNormal|Edge|Edges|Corner|FaceOf|VertexOf|OffsetCorner|Extrude|Subdivi|SplitEdges|FlipFaces|DualMesh|Triangulate|ScaleElements|UV|SampleUV|ConvexHull|BoundBox|Cluster|InputMaterialIndex|SetMaterial|Material|ReplaceMaterial|InputMaterial|InputShortest|SampleNearestSurface|Proximity|Raycast|DistributePointsOnFaces|ToolFaceSet|ToolSetFaceSet)"], "Geometry nodes over meshes"),
    ("geometry-curves", 3, "pkg/geonodes_curves", ["geometry-core"], [r"node\.GeometryNode(Curve|InputCurve|InputSpline|InputTangent|Spline|SetCurve|SetSpline|SetNURBS|NURBS|SampleCurve|ResampleCurve|ReverseCurve|TrimCurve|FillCurve|FilletCurve|SubdivideCurve|SetPointRadius|OffsetPoint|PointsOfCurve|PointsToCurves|MeshToCurve|StringToCurves|Interpolate|Deform|Construct|InputFont)"], "Geometry nodes over curves and text"),
    ("geometry-volumes", 3, "pkg/volumes", ["geometry-core"], [r"node\.GeometryNode.*(Grid|Volume|Voxel|Rasterize)", r"modifier\..*VOLUME", r"op\.object\.volume_add", r"object\.VOLUME"], "Volumes and grids (OpenVDB)"),
    ("geometry-rest", 3, "pkg/geonodes_scene", ["geometry-core"], [r"node\.GeometryNode", r"op\.object\.(geometry_node|simulation_nodes|pointcloud)", r"op\.pointcloud", r"object\.POINTCLOUD", r"mode\.EDIT_POINTCLOUD"], "Geometry nodes over instances, points, scene data and imports, baking, gizmos and tool nodes"),
    ("curve-edit", 3, "pkg/curve_edit", ["transform"], [r"op\.(curve|surface|font|mball)\.", r"object\.(CURVE|SURFACE|FONT|META)$", r"mode\.EDIT_(CURVE|SURFACE|TEXT|METABALL|LATTICE)$"], "Editing curves, surfaces, text and metaballs"),
    ("rigging", 3, "pkg/rig", ["transform"], [r"op\.(armature|pose|poselib|constraint)\.", r"constraint\.", r"object\.ARMATURE", r"mode\.(EDIT_ARMATURE|POSE)", r"op\.object\.(.*constraint|posemode|paths_)"], "Bones, poses, constraints and the pose library"),
    ("animation", 3, "pkg/anim_edit", [], [r"op\.(anim|action|graph|nla)\.", r"animation\.", r"fmodifier\.", r"op\.marker"], "Keyframes, F-curves, drivers and the NLA"),
    ("eevee", 3, "pkg/eevee", ["shader-nodes", "window"], [r"engine\.BLENDER_EEVEE", r"setting\.(eevee|raytracing|layer_eevee)", r"lightprobe\.", r"object\.LIGHT_PROBE", r"op\.object\.lightprobe"], "The real-time renderer"),
    ("panels", 3, "pkg/panels", ["window"], [r"op\.(ui|buttons|outliner|preferences|uilist)\.", r"editor\.(PROPERTIES|OUTLINER|PREFERENCES)", r"interface\.", r"op\.wm\."], "The properties editor, outliner, preferences, menus and search"),
    ("node-editor", 3, "pkg/node_editor", ["window", "geometry-core"], [r"op\.node\.", r"editor\.\w+NodeTree", r"tool\.builtin\.(links|add_reroute)"], "Editing node trees"),
    ("sculpt", 3, "pkg/sculpt", ["window", "modifiers-make"], [r"op\.(sculpt|brush|palette|paintcurve)\.", r"brush\.sculpt\.", r"mode\.SCULPT$", r"op\.paint\.(mask|hide|visibility)", r"tool\.builtin\..*(mask|face_set|hide|trim|filter)"], "Sculpting: brushes, masks, face sets, filters, dynamic topology"),
    ("paint", 3, "pkg/paint", ["sculpt"], [r"op\.paint\.", r"brush\.(vertex|weight|image)\.", r"mode\.PAINT_(VERTEX|WEIGHT|TEXTURE)", r"tool\.builtin_brush\.(blur|average|smear|fill|clone|soften|mask|paint|replace)"], "Vertex, weight and texture painting"),
    ("physics", 3, "pkg/physics", [], [r"physics\.(?!FLUID)", r"force\.", r"rigid_constraint\.", r"boid_rule\.", r"modifier\.(OCEAN|EXPLODE)", r"op\.(particle|boid|cloth|dpaint|ptcache|rigidbody)\.", r"op\.object\.(.*particle|quick_|forcefield|ocean|explode|effector)", r"mode\.PARTICLE", r"tool\.builtin_brush\.[A-Z]"], "Rigid bodies, cloth, soft bodies, particles, hair, dynamic paint and force fields"),

    ("tools", 4, "app/tools", ["window", "mesh-build"], [r"tool\."], "The toolbar's tools and their gizmos"),
    ("editors-rest", 4, "pkg/editors", ["panels"], [r"op\.(file|info|console|text|spreadsheet|script|text_editor|asset|extensions|project)\.", r"editor\.(TEXT|CONSOLE|INFO|FILES|ASSETS|SPREADSHEET|PROJECT)"], "Text, console, file browser, assets, extensions, spreadsheet and projects"),
    ("image-editor", 4, "pkg/image_editor", ["window", "image-formats"], [r"op\.image\.", r"editor\.(IMAGE|UV)"], "The image and UV editors"),
    ("sequencer", 4, "pkg/sequencer", ["video", "compositor"], [r"op\.(sequencer|sound)\.", r"strip\.", r"strip_modifier\.", r"editor\.SEQUENCE"], "The video sequencer"),
    ("animation-editors", 4, "pkg/anim_editors", ["animation", "window"], [r"editor\.(DOPESHEET|TIMELINE|FCURVES|DRIVERS|NLA)"], "Dope sheet, timeline, graph and NLA editors"),
    ("hair-curves", 4, "pkg/hair", ["sculpt", "geometry-curves"], [r"op\.(curves|sculpt_curves)\.", r"brush\.curves", r"object\.CURVES", r"mode\.(EDIT_CURVES|SCULPT_CURVES)", r"op\.object\.curves"], "Hair curves and their brushes"),
    ("grease-pencil", 4, "pkg/grease_pencil", ["curve-edit", "window"], [r"op\.(grease_pencil|gpencil)\.", r"brush\.gpencil", r"object\.GREASEPENCIL", r"mode\..*GREASE_PENCIL", r"op\.object\.grease_pencil_add"], "Drawing, editing, sculpting and painting grease pencil"),
    ("grease-pencil-modifiers", 5, "pkg/grease_pencil_fx", ["grease-pencil"], [r"modifier\.(GREASE|LINEART)", r"effect\.", r"op\.object\.(grease|lineart|shaderfx)"], "Grease pencil modifiers, effects and line art"),
    ("fluid", 5, "pkg/fluid", ["geometry-volumes", "physics"], [r"physics\.FLUID", r"op\.fluid"], "Smoke, fire and liquids (Mantaflow)"),
    ("tracking", 5, "pkg/tracking", ["compositor", "window"], [r"op\.(clip|mask)\.", r"editor\.CLIP"], "Motion tracking and masks (libmv)"),
    ("freestyle", 5, "pkg/freestyle", ["scene-render"], [r"linestyle\.", r"setting\.freestyle", r"op\.scene\.freestyle"], "Freestyle line rendering"),
    ("textures-old", 5, "pkg/textures", [], [r"texture\.", r"node\.Texture"], "The old procedural textures that brushes and modifiers still use"),
    ("overrides", 5, "pkg/overrides", ["blendfile"], [r"op\.object\..*override"], "Library overrides"),
    ("hydra", 6, "pkg/hydra", ["formats-large"], [r"engine\.HYDRA"], "The Hydra Storm renderer"),
    ("python", 6, "pkg/python", ["panels", "animation"], [r"python\."], "The bpy, bmesh, mathutils, gpu and aud modules"),
]

# What is left of an operator module goes to the unit that has most to do with it.
REST = [(r"op\.scene\.", "objects"), (r"op\.object\.", "objects"), (r"op\.", "panels"), (r"setting\.", "scene-render"), (r"mode\.", "window")]


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def assign(features):
    out = {u[0]: [] for u in UNITS}
    rules = [(re.compile("|".join("(?:%s)" % p for p in u[4])), u[0]) for u in UNITS if u[4]]
    rest = [(re.compile(p), u) for p, u in REST]
    for f in features:
        key = f["key"]
        unit = "addons" if f.get("addon") else next((u for r, u in rules + rest if r.match(key)), None)
        if unit is None:
            sys.exit("no unit takes %s" % key)
        out[unit].append(f)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default=os.path.join(HERE, "data"))
    p.add_argument("--markdown")
    args = p.parse_args()
    features = load(os.path.join(args.data, "features.jsonl"))
    modules = {m["module"]: m for m in load(os.path.join(args.data, "modules.jsonl"))}
    given = assign(features)
    waves = {u[0]: u[1] for u in UNITS}
    rows = []
    for name, wave, package, after, _, text in UNITS:
        for a in after:
            assert waves[a] <= wave, (name, a)
        mine = given[name]
        need = {}
        for f in mine:
            for d in f["depends"]:
                if d.startswith("src:"):
                    need[d[4:]] = need.get(d[4:], 0) + 1
        # The shared code this unit meets most: worth porting first inside it.
        first = sorted((n for n in need if need[n] > 2 and not re.match(r"editors/|scripts/|windowmanager/", n)),
                       key=lambda n: (-need[n], n))[:6]
        rows.append({"unit": name, "wave": wave, "package": package, "after": after, "what": text, "features": len(mine),
                     "headless": sum(f["headless"] for f in mine), "lines": sum(f["lines"] for f in mine),
                     "first": [{"module": n, "features": need[n], "lines": modules.get(n, {}).get("lines", 0)} for n in first],
                     "keys": sorted(f["key"] for f in mine)})
    unlocks = {r["unit"]: 0 for r in rows}
    follow = {r["unit"]: r["after"] for r in rows}

    def behind(unit, seen):
        for u, after in follow.items():
            if unit in after and u not in seen:
                seen.add(u)
                behind(u, seen)
        return seen
    for r in rows:
        r["unlocks"] = sum(x["features"] for x in rows if x["unit"] in behind(r["unit"], set()))
    del unlocks
    rows.sort(key=lambda r: (r["wave"], -r["unlocks"], -r["features"], r["unit"]))
    with open(os.path.join(args.data, "units.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    total = sum(r["features"] for r in rows)
    assert total == len(features)
    print("%d features in %d units" % (total, len(rows)))
    if args.markdown:
        with open(args.markdown, "w", encoding="utf-8", newline="\n") as f:
            for wave in sorted({r["wave"] for r in rows}):
                part = [r for r in rows if r["wave"] == wave]
                f.write("\n## Wave %d: %d features in %d units\n\n" % (wave, sum(r["features"] for r in part), len(part)))
                f.write("| Unit | Package | Features | Headless | Lines in Blender | Unlocks | After | What |\n|---|---|--:|--:|--:|--:|---|---|\n")
                for r in part:
                    f.write("| %s | `%s` | %d | %d | %s | %d | %s | %s |\n" % (
                        r["unit"], r["package"], r["features"], r["headless"], format(r["lines"], ","), r["unlocks"],
                        ", ".join(r["after"]) or "core", r["what"]))


if __name__ == "__main__":
    main()
