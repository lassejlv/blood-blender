# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the meshes and cases of this folder:

    ~/blender/blender -b --factory-startup -P pkg/uv_edit/fixtures/make.py [-- NAME ..]

Selections are random, and Blender itself makes them fit the modes before they are written down.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(HERE, "../../../tools/parity/oracle")]
import items  # noqa: E402
import oracle  # noqa: E402

STICKY = ("SHARED_LOCATION", "DISABLED", "SHARED_VERTEX")
UV_MODES = ("VERTEX", "EDGE", "FACE")
MODES = (["verts"], ["edges"], ["faces"], ["verts", "edges"], ["edges", "faces"])


def r(x):
    return round(x, 6)


def write_mesh(name, positions, faces, uvs, material=None):
    edges, index = [], {}
    corner_edges = []
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            key = (min(a, b), max(a, b))
            if key not in index:
                index[key] = len(edges)
                edges.append(key)
            corner_edges.append(index[key])
    offsets = [0]
    for f in faces:
        offsets.append(offsets[-1] + len(f))
    mesh = {
        "kind": "mesh", "positions": [r(x) for p in positions for x in p], "edges": [x for e in edges for x in e],
        "face_offsets": offsets, "corner_verts": [v for f in faces for v in f], "corner_edges": corner_edges,
        "attributes": {"Map": {"domain": "corner", "size": 2, "data": [r(x) for f in uvs for uv in f for x in uv]}},
    }
    if material:
        mesh["attributes"]["material_index"] = {"domain": "face", "size": 1, "data": material}
    with open(os.path.join(HERE, name), "w") as f:
        json.dump(mesh, f, separators=(",", ":"))


def make_meshes():
    # Quads, two triangles and a hexagon, on four islands: one turned, one mirrored over another,
    # one at a distance.
    w, h = 6, 4
    at = lambda x, y: y * (w + 1) + x
    pos = [(x * 0.5, y * 0.5, 0.15 * math.sin(x * 1.3 + y)) for y in range(h + 1) for x in range(w + 1)]
    faces, island = [], []
    for y in range(h):
        for x in range(w):
            quad = [at(x, y), at(x + 1, y), at(x + 1, y + 1), at(x, y + 1)]
            k = 0 if x < 2 else 1 if x < 4 else 2 if y < 2 else 3
            if (x, y) == (0, 0):
                faces += [quad[:3], [quad[0], quad[2], quad[3]]]
                island += [k, k]
            elif (x, y) == (2, 1):
                faces.append([at(2, 1), at(3, 1), at(4, 1), at(4, 2), at(3, 2), at(2, 2)])
                island.append(k)
            elif (x, y) != (3, 1):
                faces.append(quad)
                island.append(k)
    uvs = []
    c, s = math.cos(0.4), math.sin(0.4)
    for f, k in zip(faces, island):
        corner = []
        for v in f:
            x, y = v % (w + 1), v // (w + 1)
            u, v = x * 0.1, y * 0.1 + (0.02 * x if k == 1 else 0)
            if k == 1:
                u, v = c * (u - 0.2) - s * v + 0.45, s * (u - 0.2) + c * v + 0.05
            elif k == 2:
                u, v = 0.55 - (u - 0.4), v + 0.17
            elif k == 3:
                u, v = u + 0.85, v + 0.6
            corner.append((u, v))
        uvs.append(corner)
    write_mesh("sheet.json", pos, faces, uvs, [k % 3 for k in island])
    # A closed box with an edge that three faces share, laid out as a cross.
    pos = [(x, y, z) for z in (0, 1) for y in (0, 1) for x in (0, 1)] + [(2, 0, 0), (2, 0, 1)]
    faces = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5], [1, 8, 9, 5]]
    square = lambda u, v: [(u, v), (u + 0.25, v), (u + 0.25, v + 0.25), (u, v + 0.25)]
    uvs = [square(0.25, 0), square(0.25, 0.5), square(0.25, 0.25), square(0.6, 0.6), square(0, 0.25), square(0.5, 0.25), square(0.25, 0.25)]
    write_mesh("box.json", pos, faces, uvs)
    # The outside of a cube round the origin, four faces a side: the same seen in a mirror on any axis.
    rng = random.Random("cube")
    places, faces = {}, []
    for axis in range(3):
        for side in (-1, 1):
            for a in (-1, 0):
                for b in (-1, 0):
                    corners = []
                    for u, v in ((a, b), (a + 1, b), (a + 1, b + 1), (a, b + 1)):
                        p = [u, v]
                        p.insert(axis, side)
                        corners.append(places.setdefault(tuple(p), len(places)))
                    faces.append(corners if (side > 0) != (axis == 1) else corners[::-1])
    write_mesh("cube.json", list(places), faces, [[(rng.random(), rng.random()) for _ in f] for f in faces])


def some(rng, items, part):
    return [x for x in items if rng.random() < part]


def random_rules(rng):
    return {"sync": rng.random() < 0.55, "sticky": rng.choice(STICKY), "uv_mode": rng.choice(UV_MODES), "island": rng.random() < 0.2}


def random_object(rng, mesh, rules, mode, part=0.3, hide=0.25, pins=0.0):
    """A mesh with a selection that fits the modes, as the entries of a case."""
    bpy.ops.wm.read_factory_settings(use_empty=False)
    path = os.path.join(HERE, "../../../tools/parity/fixtures", mesh[8:] + ".json") if mesh.startswith("fixture:") else os.path.join(HERE, mesh)
    spec = {"mesh": path}
    ob = oracle.add("subject", spec)
    bpy.context.view_layer.objects.active = ob
    oracle.set_rules(rules, mode)
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(ob.data)
    oracle.set_uv_state(bm, {})
    out = {"mesh": mesh if mesh.startswith("fixture:") else "./fixtures/" + mesh}
    if rng.random() < hide:
        for f in some(rng, list(bm.faces), 0.15):
            f.hide_set(True)
    sticky = rules["sticky"]
    shown = [f for f in bm.faces if not f.hide]
    if not rules["sync"]:
        whole = rng.random() < 0.6
        for f in shown:
            if whole or rng.random() < 0.7:
                f.select_set(True)
        bm.select_flush_mode()
        shown = [f for f in bm.faces if f.select and not f.hide]
    own = not rules["sync"] or (sticky != "SHARED_VERTEX" and rng.random() < 0.6)
    if rules["sync"] and not own:
        if "verts" in mode:
            for v in some(rng, list(bm.verts), part):
                v.select_set(True) if not v.hide else None
        elif "edges" in mode:
            for e in some(rng, list(bm.edges), part):
                e.select_set(True) if not e.hide else None
        else:
            for f in some(rng, shown, part):
                f.select_set(True)
        bm.select_flush_mode()
    if own:
        kind = ("verts" if "verts" in mode else "edges" if "edges" in mode else "faces") if rules["sync"] else {"VERTEX": "verts", "EDGE": "edges", "FACE": "faces"}[rules["uv_mode"]]
        loops = [l for f in shown for l in f.loops]
        bm.uv_select_sync_valid = True
        stick = {"sticky_select_mode": sticky}
        if kind == "verts":
            bm.uv_select_foreach_set(True, loop_verts=some(rng, loops, part), **stick)
        elif kind == "edges":
            bm.uv_select_foreach_set(True, loop_edges=some(rng, loops, part * 0.7), **stick)
        else:
            bm.uv_select_foreach_set(True, faces=some(rng, shown, part), **stick)
        was = tuple(bpy.context.scene.tool_settings.mesh_select_mode)
        if rules["sync"]:
            bm.uv_select_flush_mode()
            bm.uv_select_sync_to_mesh()
        else:
            bm.select_mode = {{"verts": "VERT", "edges": "EDGE", "faces": "FACE"}[kind]}
            bm.uv_select_flush_mode()
            bm.select_mode = {n for n, on in zip(("VERT", "EDGE", "FACE"), was) if on}
        out["valid"] = rules["sync"]
    s = oracle.state(ob)
    index = lambda flags: [i for i, on in enumerate(flags) if on]
    for key in ("select", "hide"):
        out[key] = {k: index(v) for k, v in zip(oracle.KINDS, s[key]) if any(v)}
    if own:
        out["uv"] = {k: index(v) for k, v in zip(oracle.KINDS, s["own"]) if any(v)}
    corners = [l[bm.loops.layers.uv.active].uv.copy() for l in oracle.loops_of(bm)]
    if pins:
        out["pins"] = some(rng, range(len(corners)), pins)
    if rng.random() < 0.5:
        out["active_face"] = rng.randrange(len(bm.faces))
    out["corners"] = corners
    out["edge count"] = len(bm.edges)
    return out


def view_of(rng):
    # As wide as the region, so that a circle is round.
    height = rng.uniform(1.0, 1.6)
    width = height * oracle.PIXELS[0] / oracle.PIXELS[1]
    x, y = rng.uniform(-0.6, -0.1), rng.uniform(-0.3, 0.0)
    return [r(x), r(x + width), r(y), r(y + height)]


def pixel(view, uv):
    return [int((uv[0] - view[0]) / (view[1] - view[0]) * 1577), int((uv[1] - view[2]) / (view[3] - view[2]) * 955)]


def near_place(rng, obj):
    uv = rng.choice(obj["corners"])
    return [r(uv[0] + rng.uniform(-0.05, 0.05)), r(uv[1] + rng.uniform(-0.05, 0.05))]


def with_space(rng, obj, case):
    case["space"] = {"view": view_of(rng)}
    return case["space"]["view"]


OP = ("SET", "ADD", "SUB")


def box(rng, obj, case):
    v = with_space(rng, obj, case)
    a, b = pixel(v, near_place(rng, obj)), pixel(v, near_place(rng, obj))
    return {"xmin": min(a[0], b[0]), "xmax": max(a[0], b[0]) + 5, "ymin": min(a[1], b[1]), "ymax": max(a[1], b[1]) + 5, "wait_for_input": False}


def lasso(rng, obj, case):
    v = with_space(rng, obj, case)
    a = pixel(v, near_place(rng, obj))
    radius = rng.randrange(60, 350)
    path = [(int(a[0] + radius * rng.uniform(0.5, 1) * math.cos(t)), int(a[1] + radius * rng.uniform(0.5, 1) * math.sin(t))) for t in (k * math.tau / 9 for k in range(9))]
    return {"path": [{"loc": p, "time": 0.0} for p in path], "mode": rng.choice(OP)}


def circle(rng, obj, case):
    v = with_space(rng, obj, case)
    a = pixel(v, near_place(rng, obj))
    return {"x": a[0], "y": a[1], "radius": rng.randrange(20, 250), "wait_for_input": False, "mode": rng.choice(OP)}


def pick(rng, obj, case):
    if rng.random() < 0.5:
        with_space(rng, obj, case)
    how = rng.choice(({}, {}, {"extend": True}, {"deselect": True}, {"toggle": True}, {"deselect_all": True}))
    return {"location": near_place(rng, obj), **how}


def delimit(rng):
    return [x for x in ("SEAM", "SHARP", "MATERIAL") if rng.random() < 0.3]


def marks(rng, obj, case):
    case["seams"] = some(rng, range(obj["edge count"]), 0.2)
    case["sharp"] = some(rng, range(obj["edge count"]), 0.2)


def linked(rng, obj, case):
    marks(rng, obj, case)
    return {"delimit": delimit(rng)}


def linked_pick(rng, obj, case):
    return {**linked(rng, obj, case), "location": near_place(rng, obj), **rng.choice(({}, {"extend": True}, {"deselect": True}))}


def similar(rng, obj, case):
    rules, mode = case["rules"], case["mode"]
    kind = ("faces" if "faces" in mode else "edges" if "edges" in mode else "verts") if rules["sync"] else {"VERTEX": "verts", "EDGE": "edges", "FACE": "faces"}[rules["uv_mode"]]
    types = {"verts": ("PIN",), "edges": ("LENGTH", "LENGTH_3D", "PIN"), "faces": ("AREA", "AREA_3D", "MATERIAL", "OBJECT", "SIDES", "WINDING")}[kind]
    if rules["island"]:
        types = ("AREA", "AREA_3D", "FACE")
    case["materials"] = ["a", "b", "a"]
    # Without a threshold Blender takes that of the time before, which can be another case.
    return {"type": rng.choice(types), "compare": rng.choice(("EQUAL", "GREATER", "LESS")), "threshold": rng.choice((0.01, r(rng.uniform(0.001, 0.1))))}


def vertex_mode(case):
    case["rules"]["uv_mode"] = "VERTEX"
    case["mode"] = ["verts"]


def pinned_box(rng, obj, case):
    p = box(rng, obj, case)
    p["mode"] = rng.choice(OP)
    p["pinned"] = "pins" in case and (case["mode"][0] == "verts" if case["rules"]["sync"] else case["rules"]["uv_mode"] == "VERTEX") and rng.random() < 0.6
    return p


def change_mode(rng, obj, case):
    return {"type": rng.choice([m for m in UV_MODES if m != case["rules"]["uv_mode"]])}


def matrix_of(m):
    return [r(x) for row in m for x in row]


def images(rng, obj, case):
    case["materials"] = ["a", "b", "a"]
    if rng.random() < 0.5:
        case["images"] = {"a": rng.choice(([512, 256], [300, 900])), "b": [64, 64]}


def turned(rng):
    from mathutils import Euler, Matrix
    return Matrix.Translation([rng.uniform(-1, 1) for _ in range(3)]) @ Euler([rng.uniform(-3, 3) for _ in range(3)]).to_matrix().to_4x4()


def look(rng, case, camera=False):
    from mathutils import Euler, Matrix
    case["matrix"] = matrix_of(turned(rng))
    if rng.random() < 0.7 or camera:
        view = Matrix.Translation((0, 0, -rng.uniform(6, 12))) @ Euler([rng.uniform(-3, 3) for _ in range(3)]).to_matrix().to_4x4()
        near, far, side = 0.1, 100.0, oracle.PIXELS[1] / oracle.PIXELS[0]
        win = Matrix(((2.0, 0, 0, 0), (0, 2.0 / side, 0, 0), (0, 0, -(far + near) / (far - near), -2 * far * near / (far - near)), (0, 0, -1, 0)))
        case["view3d"] = {"view": matrix_of(view), "perspective": matrix_of(win @ view), "through_camera": camera and rng.random() < 0.6}
        case["pivot3d"] = rng.choice(("BOUNDING_BOX_CENTER", "MEDIAN_POINT", "CURSOR", "INDIVIDUAL_ORIGINS", "ACTIVE_ELEMENT"))
        case["cursor3d"] = [r(rng.uniform(-1, 1)) for _ in range(3)]
    elif rng.random() < 0.6:
        case["space"] = {}


def fitted(rng, **more):
    return {**more, "correct_aspect": rng.random() < 0.6, "clip_to_bounds": rng.random() < 0.3, "scale_to_bounds": rng.random() < 0.3}


def cube(rng, obj, case):
    images(rng, obj, case)
    look(rng, case)
    return fitted(rng, **({"cube_size": r(rng.uniform(0.5, 3))} if rng.random() < 0.5 else {}))


def round_project(radius):
    def props(rng, obj, case):
        images(rng, obj, case)
        look(rng, case)
        marks(rng, obj, case)
        case["seams"] = case["seams"] if rng.random() < 0.7 else []
        return fitted(rng, direction=rng.choice(("VIEW_ON_EQUATOR", "VIEW_ON_POLES", "ALIGN_TO_OBJECT")), align=rng.choice(("POLAR_ZX", "POLAR_ZY")),
                      pole=rng.choice(("PINCH", "FAN")), seam=rng.random() < 0.5, **({"radius": r(rng.uniform(0.5, 2))} if radius else {}))
    return props


def from_view(rng, obj, case):
    images(rng, obj, case)
    look(rng, case, camera=True)
    m = turned(rng)
    m.translation *= 4
    case["camera"] = {"matrix": matrix_of(m), "type": rng.choice(("PERSP", "ORTHO")), "lens": r(rng.uniform(20, 90)), "ortho_scale": r(rng.uniform(2, 8)), "shift": [r(rng.uniform(-0.2, 0.2)), r(rng.uniform(-0.2, 0.2))]}
    return fitted(rng, orthographic=rng.random() < 0.3, camera_bounds=rng.random() < 0.5)


def smart(rng, obj, case):
    images(rng, obj, case)
    if rng.random() < 0.5:
        case["space"] = {}
    marks(rng, obj, case)
    return {"angle_limit": r(rng.uniform(0.3, 1.5)), "area_weight": rng.choice((0.0, 0.5, 1.0)), "island_margin": rng.choice((0.0, 0.02)), "correct_aspect": rng.random() < 0.6,
            "scale_to_bounds": rng.random() < 0.3, "margin_method": rng.choice(("SCALED", "ADD", "FRACTION")), "rotate_method": rng.choice(("AXIS_ALIGNED", "AXIS_ALIGNED_X", "AXIS_ALIGNED_Y"))}


def pack(rng, obj, case):
    images(rng, obj, case)
    if rng.random() < 0.8:
        with_space(rng, obj, case)
        case["space"].update(tiles=rng.choice(([1, 1], [3, 2])), cursor=[r(rng.uniform(-1, 3)), r(rng.uniform(-1, 2))])
    margin = rng.choice(("SCALED", "ADD", "FRACTION"))
    # Together with pins a fraction can take Blender minutes.
    return {"udim_source": rng.choice(("CLOSEST_UDIM", "ACTIVE_UDIM", "ORIGINAL_AABB", "CUSTOM_REGION")), "rotate": rng.random() < 0.8, "rotate_method": rng.choice(("ANY", "CARDINAL", "AXIS_ALIGNED", "AXIS_ALIGNED_X", "AXIS_ALIGNED_Y")),
            "scale": rng.random() < 0.8, "merge_overlap": rng.random() < 0.3, "margin_method": margin, "margin": rng.choice((0.001, 0.02)),
            "pin": margin != "FRACTION" and rng.random() < 0.5, "pin_method": rng.choice(("SCALE", "ROTATION", "ROTATION_SCALE", "LOCKED")), "shape_method": rng.choice(("CONCAVE", "CONVEX", "AABB"))}


def unwrap(rng, obj, case):
    images(rng, obj, case)
    case["seams"] = some(rng, range(obj["edge count"]), rng.choice((0.1, 0.3)))
    if rng.random() < 0.5:
        case["space"] = {}
    return {"method": rng.choice(("ANGLE_BASED", "CONFORMAL", "MINIMUM_STRETCH")), "fill_holes": rng.random() < 0.5, "correct_aspect": rng.random() < 0.6, "use_original_bounds": rng.random() < 0.2,
            "margin_method": rng.choice(("SCALED", "ADD", "FRACTION")), "margin": rng.choice((0.001, 0.02)), "iterations": rng.choice((1, 10)), "no_flip": rng.random() < 0.3}


def average(rng, obj, case):
    images(rng, obj, case)
    return {"scale_uv": rng.random() < 0.5, "shear": rng.random() < 0.5}


def stretch(rng, obj, case):
    images(rng, obj, case)
    return {"fill_holes": rng.random() < 0.5, "blend": rng.choice((0.0, 0.3)), "iterations": rng.choice((1, 4))}


def stitch(rng, obj, case):
    images(rng, obj, case)
    case["seams"] = some(rng, range(obj["edge count"]), rng.choice((0.0, 0.2)))
    # Outside the UV editor Blender crashes.
    case["space"] = {}
    return {"mode": rng.choice(("VERTEX", "EDGE")), "snap_islands": rng.random() < 0.7, "midpoint_snap": rng.random() < 0.4, "clear_seams": rng.random() < 0.6,
            "use_limit": rng.random() < 0.3, "limit": rng.choice((0.01, 0.2)), "static_island": rng.choice((0, 0, 1, 2)), "active_object_index": rng.choice((0, 0, 1))}


def region(rng, obj, case):
    return {**box(rng, obj, case), "wait_for_input": False}


def edit(props, seams=False, images_too=False):
    """Cases for an operator that changes the UVs: in an editor with a cursor and a grid."""
    def make(rng, obj, case):
        if images_too:
            images(rng, obj, case)
        if seams:
            case["seams"] = some(rng, range(obj["edge count"]), rng.choice((0.0, 0.2)))
        case["space"] = {"cursor": near_place(rng, obj), "pivot": rng.choice(("BOUNDING_BOX_CENTER", "MEDIAN_POINT")), "tiles": rng.choice(([1, 1], [3, 2])), "grid": rng.choice(([10, 10], [7, 4]))}
        if rng.random() < 0.5:
            case["space"]["image"] = rng.choice(([300, 900], [64, 128]))
        # On Suzanne, Blender's own live unwrap goes up to 0.2 elsewhere when the vertices move by the last bit.
        if rng.random() < 0.2 and "suzanne" not in obj["mesh"]:
            case["space"]["live"] = True
        return props(rng)
    return make


def clump(rng, obj, size):
    """Some faces that hang together, with all their corners and edges."""
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    faces = [rng.choice(list(bm.faces))]
    while len(faces) < size:
        near = [f for g in faces for e in g.edges for f in e.link_faces if f not in faces]
        if not near:
            break
        faces.append(rng.choice(near))
    corners, start = [], 0
    for f in bm.faces:
        corners += range(start, start + len(f.verts)) if f in faces else ()
        start += len(f.verts)
    return {"verts": corners, "edges": corners, "faces": sorted(f.index for f in faces)}


def paste(rng, obj, case):
    size = rng.choice((1, 2, 3, 4, 6))
    case["copy"] = clump(rng, obj, size)
    case["uv"] = clump(rng, obj, size)
    case["valid"] = False
    case["select"] = {k: list(range(len(s))) for k, s in zip(oracle.KINDS, (bpy.context.object.data.vertices, bpy.context.object.data.edges, bpy.context.object.data.polygons))}
    case.pop("hide", None)
    return {}


def quads(rng, obj, case):
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    case["seams"] = some(rng, range(obj["edge count"]), 0.05)
    on = [f.index for f in bm.faces if len(f.verts) == 4 and f.select and (f.uv_select or case["rules"]["sync"] and not case.get("valid"))]
    if not on:
        return None
    case["active_face"] = rng.choice(on)
    if rng.random() < 0.3:
        case["view3d"] = {"view": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], "perspective": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], "through_camera": False}
    return {"mode": rng.choice(("EVEN", "LENGTH", "LENGTH_AVERAGE"))}


def lightmap(rng, obj, case):
    # With more than one mesh, "Share Texture Space" takes them in an order that changes from run to run.
    return {"PREF_CONTEXT": rng.choice(("SEL_FACES", "ALL_FACES")), "PREF_PACK_IN_ONE": rng.random() < 0.5 and case["index"] % 5 != 4,
            "PREF_NEW_UVLAYER": rng.random() < 0.3, "PREF_BOX_DIV": rng.choice((12, 4)), "PREF_MARGIN_DIV": rng.choice((0.1, 0.5))}


def randomize(rng):
    return {"random_seed": rng.randrange(100), "use_loc": rng.random() < 0.7, "loc": [0.5, -1.25], "use_rot": rng.random() < 0.7, "rot": rng.choice((1.2, -3.0)),
            "use_scale": rng.random() < 0.7, "scale": [1.5, 0.75], "scale_even": rng.random() < 0.4}


def picked(rng, obj, case, count):
    """Selects only a few things, as clicks in the UV editor do, with the history they leave."""
    ob = bpy.context.object
    bpy.ops.uv.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(ob.data)
    bm.select_history.clear()
    bm.faces.active = None
    for _ in range(count):
        bpy.ops.uv.select(location=near_place(rng, obj), extend=True)
    s = oracle.state(ob)
    index = lambda flags: [i for i, on in enumerate(flags) if on]
    case["select"] = {k: index(v) for k, v in zip(oracle.KINDS, s["select"]) if any(v)}
    case["uv"] = {k: index(v) for k, v in zip(oracle.KINDS, s["own"]) if any(v)}
    case["valid"] = s["valid"]
    case["history"] = [[oracle.KINDS[k], i] for k, i in zip(s["history"][::2], s["history"][1::2])]
    case["active_face"] = s["active"][0]


def path_how(rng):
    out = {"use_face_step": rng.random() < 0.4, "use_topology_distance": rng.random() < 0.3, "use_fill": rng.random() < 0.3}
    if rng.random() < 0.3:
        out.update(skip=rng.choice((1, 2)), nth=rng.choice((1, 2)), offset=rng.choice((0, 1, -1)))
    return out


def path_select(rng, obj, case):
    images(rng, obj, case)
    picked(rng, obj, case, 2)
    case["space"] = {}
    return path_how(rng)


def path_pick(rng, obj, case):
    images(rng, obj, case)
    picked(rng, obj, case, 1)
    case["space"] = {}
    rules, mode = case["rules"], case["mode"]
    faces = mode == ["faces"] if rules["sync"] else rules["uv_mode"] == "FACE"
    return {**path_how(rng), "object_index": 0, "index": rng.randrange(len(bpy.context.object.data.polygons) if faces else len(obj["corners"]))}


def rip(rng, obj, case):
    images(rng, obj, case)
    if rng.random() < 0.7:
        picked(rng, obj, case, rng.choice((1, 1, 2, 3)))
    case["may_fail"] = True
    return {"location": near_place(rng, obj)}


def layout(rng, obj, case):
    case["materials"] = ["a", "b", rng.choice(("a", ""))]
    case["colors"] = {"a": [0.8, 0.25, 0.1, 1.0], "b": [0.125, 0.5, 0.875, 1.0]}
    name = rng.choice(("layout", "old.1001.png", "old.u1_v2.svg", "a.b.eps", "UPPER.PNG"))
    return {"filepath": name, "mode": MODES_OF_FILES[case["index"] % 3], "export_tiles": rng.choice(("NONE", "UDIM", "UV")), "export_all": rng.random() < 0.4,
            "modified": rng.random() < 0.3, "size": rng.choice(([64, 64], [100, 40])), "opacity": rng.choice((0.25, 0.0, 1.0, 0.333))}


MODES_OF_FILES = ("SVG", "EPS", "PNG")


def merge(rng):
    how = rng.choice(({}, {"use_unselected": True}, {"use_shared_vertex": True}))
    return {"threshold": rng.choice((0.02, 0.12, 0.3)), **how}


AXES = ("ALIGN_S", "ALIGN_T", "ALIGN_U", "ALIGN_AUTO", "ALIGN_X", "ALIGN_Y")


# For each operator: how many cases, what makes its properties, and what the objects need.
SETS = {
    "select_all": (40, lambda rng, o, c: {"action": rng.choice(("TOGGLE", "SELECT", "DESELECT", "INVERT", "INVERT"))}, {}),
    "select": (90, pick, {}),
    "select_more": (40, lambda rng, o, c: with_space(rng, o, c) and {}, {}),
    "select_less": (40, lambda rng, o, c: with_space(rng, o, c) and {}, {"part": 0.7}),
    "select_split": (30, lambda rng, o, c: {}, {"part": 0.6, "no": "SHARED_VERTEX"}),
    "select_pinned": (30, lambda rng, o, c: {}, {"pins": 0.2, "vertex": True}),
    "select_by_winding": (24, lambda rng, o, c: {"winding": rng.choice(("POSITIVE", "NEGATIVE")), "extend": rng.random() < 0.5}, {}),
    "select_tile": (24, lambda rng, o, c: {"tile": rng.choice(([0, 0], [1, 0], [1, 0])), "extend": rng.random() < 0.5}, {}),
    "select_mode": (40, change_mode, {"sync": False, "space": True}),
    "select_overlap": (24, lambda rng, o, c: {"extend": rng.random() < 0.5}, {}),
    "select_linked": (50, linked, {"part": 0.08}),
    "select_linked_pick": (50, linked_pick, {}),
    "select_loop": (60, lambda rng, o, c: {"location": near_place(rng, o), "extend": rng.random() < 0.5}, {}),
    "select_edge_ring": (60, lambda rng, o, c: {"location": near_place(rng, o), "extend": rng.random() < 0.5}, {}),
    "select_box": (90, pinned_box, {"pins": 0.3}),
    "select_circle": (70, circle, {}),
    "select_lasso": (70, lasso, {}),
    "cube_project": (30, cube, {"part": 0.6}),
    "sphere_project": (50, round_project(False), {"part": 0.7}),
    "cylinder_project": (50, round_project(True), {"part": 0.7}),
    "project_from_view": (40, from_view, {"part": 0.6}),
    "reset": (12, lambda rng, o, c: {}, {"part": 0.6}),
    "smart_project": (40, smart, {"part": 0.8}),
    "pack_islands": (70, pack, {"part": 0.8, "pins": 0.05}),
    "unwrap": (60, unwrap, {"part": 0.8, "pins": 0.05}),
    "average_islands_scale": (30, average, {"part": 0.8}),
    "minimize_stretch": (30, stretch, {"part": 0.8, "pins": 0.05}),
    "stitch": (70, stitch, {"part": 0.4}),
    "cursor_set": (12, lambda rng, o, c: with_space(rng, o, c) and {"location": near_place(rng, o)}, {}),
    "custom_region_set": (12, region, {}),
    "align": (70, edit(lambda rng: {"axis": rng.choice(AXES), "position_mode": rng.choice(("MEAN", "MIN", "MAX"))}, seams=True), {"part": 0.4, "pins": 0.05}),
    "arrange_islands": (60, edit(lambda rng: {
        "initial_position": rng.choice(("BOUNDING_BOX", "UV_GRID", "ACTIVE_UDIM", "CURSOR")), "axis": rng.choice("XY"), "align": rng.choice(("MIN", "MAX", "CENTER", "NONE")),
        "order": rng.choice(("LARGE_TO_SMALL", "SMALL_TO_LARGE", "Fixed")), "margin": rng.choice((0.0, 0.05))}, seams=True), {"part": 0.5}),
    "weld": (24, edit(lambda rng: {}), {"part": 0.2}),
    "remove_doubles": (60, edit(merge), {"part": 0.5}),
    "snap_cursor": (36, edit(lambda rng: {"target": rng.choice(("PIXELS", "SELECTED", "ORIGIN"))}), {}),
    "snap_selected": (50, edit(lambda rng: {"target": rng.choice(("PIXELS", "CURSOR", "CURSOR_OFFSET", "ADJACENT_UNSELECTED"))}), {}),
    "move_on_axis": (30, edit(lambda rng: {"type": rng.choice(("DYNAMIC", "PIXEL", "UDIM")), "axis": rng.choice("XY"), "distance": rng.choice((1, 3, -2))}), {}),
    "pin": (30, edit(lambda rng: rng.choice(({}, {"clear": True}, {"invert": True}))), {"pins": 0.3}),
    "mark_seam": (30, edit(lambda rng: rng.choice(({}, {"clear": True})), seams=True), {}),
    "seams_from_islands": (30, edit(lambda rng: {"mark_seams": rng.random() < 0.8, "mark_sharp": rng.random() < 0.5}, seams=True), {"part": 0.6}),
    "hide": (80, edit(lambda rng: {"unselected": rng.random() < 0.5}), {}),
    "reveal": (60, edit(lambda rng: {"select": rng.random() < 0.6}), {"hide": 0.8}),
    "copy_mirrored_faces": (40, edit(lambda rng: {"mesh_axis": rng.choice(("POS_X", "POS_Y", "POS_Z", "NEG_X", "NEG_Y", "NEG_Z")), "uv_axis": rng.choice("XY"), "precision": rng.choice((3, 2))}), {"part": 0.8, "mesh": "cube.json"}),
    "copy": (24, paste, {"sync": False, "large": False}),
    "paste": (60, paste, {"sync": False, "large": False}),
    "follow_active_quads": (50, quads, {"part": 0.8}),
    "lightmap_pack": (30, lightmap, {"part": 0.7}),
    "randomize_uv_transform": (30, edit(randomize), {"part": 0.5}),
    "align_rotation": (50, edit(lambda rng: {"method": rng.choice(("AUTO", "EDGE", "GEOMETRY")), "axis": rng.choice("XYZ"), "correct_aspect": rng.random() < 0.5}), {"part": 0.5}),
    "shortest_path_select": (90, path_select, {"large": False}),
    "shortest_path_pick": (90, path_pick, {"large": False}),
    "rip": (90, rip, {"part": 0.15, "alone": True}),
    "export_layout": (45, layout, {"part": 0.5, "alone": True, "large": False}),
    "select_similar": (90, similar, {"part": 0.12, "pins": 0.3, "space": True}),
}


def moved(props):
    """Cases for a transform: with every pivot."""
    def make(rng, obj, case):
        case["space"] = {"cursor": near_place(rng, obj), "pivot": rng.choice(("BOUNDING_BOX_CENTER", "MEDIAN_POINT", "CURSOR", "INDIVIDUAL_ORIGINS")), "view": [-0.5, 1.5, -0.5, 1.5]}
        if rng.random() < 0.5:
            case["space"]["image"] = rng.choice(([300, 900], [64, 128], [640, 200]))
        return props(rng)
    return make


pair = lambda rng, a, b: [round(rng.uniform(a, b), 4), round(rng.uniform(a, b), 4)]
SETS.update({
    "translate": (40, moved(lambda rng: {"value": pair(rng, -0.7, 0.7)}), {"part": 0.4}),
    "rotate": (40, moved(lambda rng: {"value": round(rng.uniform(-4, 4), 4)}), {"part": 0.4}),
    "resize": (40, moved(lambda rng: {"value": pair(rng, -1, 2.5)}), {"part": 0.4}),
})


# Cases that take Blender more than 20 seconds. The port ends on them too, but as slowly on some.
SLOW = {"pack_islands": (2, 9, 16, 23, 33, 58)}

# Corners exactly half a turn apart: the last bit of the matrix decides which way round Blender goes.
TIES = {"sphere_project": (34,)}
# Blender crashes.
CRASHES = {"paste": (14,)}


# Cases of another file again, with an image of several tiles on show.
TILED = {"pack_islands_tiled": ("pack_islands", "udim_source", ("CLOSEST_UDIM", "ACTIVE_UDIM")), "arrange_islands_tiled": ("arrange_islands", "initial_position", ("ACTIVE_UDIM",))}


def make_tiled(name):
    source, prop, values = TILED[name]
    rng = random.Random(name)
    with open(os.path.join(HERE, source + ".jsonl")) as f:
        cases = [json.loads(line) for line in f]
    cases = [c for c in cases if "suzanne" not in json.dumps(c["mesh"])][:24]
    for case in cases:
        case["props"][prop] = rng.choice(values)
        numbers = sorted(rng.sample(range(1002, 1035), rng.randint(1, 12)))
        case.setdefault("space", {}).pop("image", None)
        case["space"].update(udims=numbers, active=rng.randint(0, len(numbers)))
    with open(os.path.join(HERE, name + ".jsonl"), "w") as f:
        f.writelines(json.dumps(case, separators=(",", ":")) + "\n" for case in cases)
    print(name, len(cases))


def make(name):
    count, props, need = SETS[name]
    rng = random.Random(name)
    lines = []
    for i in range(count):
        rules = random_rules(rng)
        if "sync" in need:
            rules["sync"] = need["sync"]
        if rules["sticky"] == need.get("no") and rules["sync"]:
            rules["sticky"] = "DISABLED"
        case = {"rules": rules, "mode": rng.choice(MODES)}
        if need.get("vertex"):
            vertex_mode(case)
        mesh = need["mesh"] if "mesh" in need else "box.json" if i % 6 == 5 else "fixture:suzanne_uv" if need.get("large", True) and i % 23 == 22 else "sheet.json"
        obj = random_object(rng, mesh, rules, case["mode"], need.get("part", 0.3), pins=need.get("pins", 0.0) if rng.random() < 0.8 else 0.0)
        case.update({k: v for k, v in obj.items() if k not in ("corners", "edge count")})
        case["index"] = i
        case["props"] = props(rng, obj, case)
        del case["index"]
        if case["props"] is None:
            continue
        if name == "unwrap" and "suzanne" in mesh:
            # Leaves out packing. That has cases of its own, and here Blender's own islands land up to
            # 0.8 elsewhere when the vertices move by the last bit.
            case["props"]["use_original_bounds"] = True
        if need.get("space") and "space" not in case:
            with_space(rng, obj, case)
        if i % 5 == 4 and not need.get("alone"):
            other = random_object(rng, "box.json", rules, case["mode"], need.get("part", 0.3))
            case["others"] = [{k: v for k, v in other.items() if k not in ("corners", "edge count")}]
            if name == "select_similar":
                case["others"][0]["materials"] = ["b"]
        case["may_cancel"] = True
        if i in SLOW.get(name, ()) or i in TIES.get(name, ()) or i in CRASHES.get(name, ()):
            continue
        lines.append(json.dumps(case, separators=(",", ":")))
    with open(os.path.join(HERE, name + ".jsonl"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print(name, len(lines))


if __name__ == "__main__":
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not names:
        make_meshes()
    for n in names or (*SETS, *TILED):
        make_tiled(n) if n in TILED else make(n)
