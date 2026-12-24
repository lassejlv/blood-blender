# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/meta.txt: the meshes of families of metaballs, with every number.
fixtures/meta_sweep.txt: many random families and dense meshes, as counts and a hash of the bits.
fixtures/meta_family.txt: which objects melt together, by their names.
fixtures/meta_ball.txt: new elements, Add Metaball, and what applying and centring does to elements."""
import math
import os
import random
import subprocess
import sys

import bpy
import mathutils
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fixture_lib import *

KINDS = ["BALL", "CAPSULE", "PLANE", "ELLIPSOID", "CUBE"]


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for mb in list(bpy.data.metaballs):
        bpy.data.metaballs.remove(mb)


def element(mb, kind, co=(0, 0, 0), rot=None, size=None, radius=None, stiffness=None, negative=False, hide=False):
    e = mb.elements.new(type=kind)
    e.co = co
    if rot is not None:
        e.rotation = rot
    if size is not None:
        e.size_x, e.size_y, e.size_z = size
    if radius is not None:
        e.radius = radius
    if stiffness is not None:
        e.stiffness = stiffness
    e.use_negative = negative
    e.hide = hide


def ball(name, elements, matrix=None, resolution=0.4, threshold=0.6, render=0.2):
    mb = bpy.data.metaballs.new(name)
    mb.resolution = resolution
    mb.render_resolution = render
    mb.threshold = threshold
    for e in elements:
        element(mb, **e)
    ob = bpy.data.objects.new(name, mb)
    bpy.context.scene.collection.objects.link(ob)
    if matrix is not None:
        ob.matrix_world = matrix
    return ob


def place(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return mathutils.Matrix.LocRotScale(mathutils.Vector(loc), mathutils.Euler(rot), mathutils.Vector(scale))


def columns(m):
    return [m[r][c] for c in range(4) for r in range(4)]


def elements_of(w, elements, prefix=""):
    w.i(prefix + "kind", [KINDS.index(e.type) for e in elements])
    w.f(prefix + "co", [x for e in elements for x in e.co])
    w.f(prefix + "rot", [x for e in elements for x in e.rotation])
    w.f(prefix + "size", [x for e in elements for x in (e.size_x, e.size_y, e.size_z)])
    w.f(prefix + "radius", [e.radius for e in elements])
    w.f(prefix + "stiffness", [e.stiffness for e in elements])
    w.i(prefix + "negative", [e.use_negative for e in elements])
    w.i(prefix + "hide", [e.hide for e in elements])


def fnv(values):
    h = 0x811C9DC5
    for x in np.ascontiguousarray(values).view(np.uint32).ravel().tolist():
        h = ((h ^ x) * 0x01000193) & 0xFFFFFFFF
    return h


def arrays(me):
    def read(items, key, n, dtype):
        out = np.zeros(len(items) * n, dtype)
        items.foreach_get(key, out)
        return out
    return dict(
        positions=read(me.vertices, "co", 3, np.float32),
        normals=read(me.vertex_normals, "vector", 3, np.float32),
        offsets=np.append(read(me.polygons, "loop_start", 1, np.int32), len(me.loops)).astype(np.int32),
        corners=read(me.loops, "vertex_index", 1, np.int32),
        edges=read(me.edges, "vertices", 2, np.int32),
        corner_edges=read(me.loops, "edge_index", 1, np.int32))


def threads():
    n = int(os.environ.get("META_THREADS", os.cpu_count()))
    return 2 ** int(math.log2(min(8, n)))


def write(w, name, mother, size, dg, hashed=False):
    """The family of `mother` as Blender walks it, and the mesh it makes."""
    evaluated = mother.evaluated_get(dg)
    base = mother.name.split(".")[0]
    objects = [o for o in dg.view_layer_eval.objects if o.type == "META" and o.name.split(".")[0] == base]
    write_mesh(w, name, evaluated, objects, [o.matrix_world for o in objects], size, hashed)


def write_mesh(w, name, evaluated, objects, matrices, size, hashed=False):
    w.case(name)
    w.f("mother", columns(evaluated.matrix_world))
    w.f("threshold", [evaluated.data.threshold])
    w.f("resolution", [size])
    w.i("count", [len(o.data.elements) for o in objects])
    w.f("matrix", [x for m in matrices for x in columns(m)])
    elements_of(w, [e for o in objects for e in o.data.elements])
    a = arrays(evaluated.to_mesh())
    w.i("maps", [threads()])
    if hashed:
        w.i("counts", [len(a["positions"]) // 3, len(a["edges"]) // 2, len(a["offsets"]) - 1, len(a["corners"])])
        w.i("hash", [fnv(a[k]) for k in ("positions", "normals", "offsets", "corners", "edges", "corner_edges")])
    else:
        w.f("e_positions", a["positions"])
        w.f("e_normals", a["normals"])
        w.i("e_sizes", np.diff(a["offsets"]))
        w.i("e_corners", a["corners"])
        w.i("e_edges", a["edges"])
        w.i("e_corner_edges", a["corner_edges"])
    print(name, len(a["positions"]) // 3, "vertices", len(a["offsets"]) - 1, "faces")
    evaluated.to_mesh_clear()


def scene(w, name, objects, hashed=False, **settings):
    """`objects` is a list of (name, elements, matrix); the first one without a number is the mother."""
    clear()
    made = [ball(n, e, m, **settings) for n, e, m in objects]
    mother = min(made, key=lambda o: int(o.name.split(".")[1]) if "." in o.name else 0)
    dg = bpy.context.evaluated_depsgraph_get()
    write(w, name, mother, mother.data.resolution, dg, hashed)


class Grab(bpy.types.RenderEngine):
    """Blender uses the render resolution only while it renders."""
    bl_idname = "GRAB"
    bl_label = "Grab"
    job = None

    def render(self, dg):
        assert dg.mode == "RENDER"
        Grab.job(dg)


def quat(r):
    return mathutils.Quaternion([r.uniform(-1, 1) for _ in range(4)]).normalized()


def matrix(r, spread=1.5):
    s = [r.uniform(0.5, 1.8) * r.choice([1, 1, 1, -1]) for _ in range(3)]
    return place([r.uniform(-spread, spread) for _ in range(3)], [r.uniform(-3, 3) for _ in range(3)], s)


def random_element(r, spread=1.5):
    return dict(kind=r.choice(KINDS), co=[r.uniform(-spread, spread) for _ in range(3)],
                rot=quat(r) if r.random() < 0.7 else None,
                size=[r.choice([0.0, r.uniform(0.1, 1.5)]) if r.random() < 0.1 else r.uniform(0.2, 1.5) for _ in range(3)],
                radius=r.uniform(0.4, 1.8), stiffness=r.choice([0.0, 0.5, 2, 2, 5, 10, r.uniform(0, 10)]),
                negative=r.random() < 0.2, hide=r.random() < 0.06)


def small(w):
    for kind in KINDS:
        scene(w, "one_" + kind.lower(), [("M", [dict(kind=kind, radius=1.0)], None)], resolution=0.6 if kind == "CUBE" else 0.4)
    turn = mathutils.Euler((0.4, -0.7, 1.1)).to_quaternion()
    for kind in KINDS[1:]:
        scene(w, "turned_" + kind.lower(),
              [("M", [dict(kind=kind, radius=0.8, size=(0.9, 0.5, 0.3), rot=turn, co=(0.13, -0.2, 0.31))], None)],
              resolution=0.45)
    for t in (0.0, 0.0005, 0.001, 0.005, 0.01, 0.05, 0.1, 0.6, 1.5, 1.99, 2.0):
        scene(w, "threshold_%g" % t, [("M", [dict(kind="BALL", radius=2.0, co=(0.1, 0.2, 0.3))], None)], threshold=t, resolution=0.9 if t < 1.6 else 0.15)
    scene(w, "threshold_above_stiffness_10", [("M", [dict(kind="BALL", radius=2.0, stiffness=10)] * 2, None)], threshold=5.0)
    two = [dict(kind="BALL", radius=1.0), dict(kind="BALL", radius=1.0, co=(0.9, 0.2, 0.1))]
    scene(w, "melted", [("M", two, None)])
    scene(w, "negative", [("M", [dict(kind="BALL", radius=1.2), dict(kind="BALL", radius=0.8, co=(0.6, 0.3, 0.4), negative=True)], None)])
    scene(w, "hollow", [("M", [dict(kind="BALL", radius=2.0, stiffness=8), dict(kind="BALL", radius=0.9, stiffness=10, negative=True)], None)], resolution=0.5)
    scene(w, "only_negative", [("M", [dict(kind="BALL", negative=True)], None)])
    scene(w, "hidden", [("M", [dict(kind="BALL", radius=1.0), dict(kind="CUBE", co=(1, 0, 0), hide=True)], None)])
    scene(w, "all_hidden", [("M", [dict(kind="BALL", hide=True)], None)])
    scene(w, "no_elements", [("M", [], None)])
    scene(w, "touching_nothing", [("M", [dict(kind="BALL", radius=0.8), dict(kind="CUBE", radius=0.5, size=(0.2, 0.3, 0.4), co=(4, 1, -2)),
                                         dict(kind="ELLIPSOID", radius=0.7, co=(-3, 0.5, 2))], None)])
    scene(w, "too_small_for_the_lattice", [("M", [dict(kind="BALL", radius=0.1, co=(0.2, 0.2, 0.2)), dict(kind="BALL", radius=1.0, co=(2, 0, 0))], None)])
    scene(w, "radius_0", [("M", [dict(kind="BALL", radius=0.0), dict(kind="BALL", radius=1.0)], None)])
    scene(w, "ellipsoid_size_0", [("M", [dict(kind="ELLIPSOID", radius=1.0, size=(1, 0, 1)), dict(kind="BALL", radius=1.0)], None)])
    scene(w, "far_away", [("M", [dict(kind="BALL", radius=1.0, co=(1e5, -2e4, 3e3))], None)])
    # Blender refuses a family much larger than the scale of its mother ball
    scene(w, "too_wide", [("M", [dict(kind="BALL", radius=1.0, co=(1e6, 0, 0)), dict(kind="BALL", radius=1.0)], None)])
    big = place(scale=(1e8, 1e8, 1e8))
    scene(w, "outside_the_lattice", [("M", [dict(kind="BALL", radius=1.0, co=(1e12, 0, 0)), dict(kind="BALL", radius=1.0)], big)])
    scene(w, "outside_on_one_side", [("M", [dict(kind="BALL", radius=1e12), dict(kind="BALL", radius=1.0, co=(0.3, 0, 0))], big)], threshold=2.5)
    one = [dict(kind="BALL", radius=1.0)]
    scene(w, "scaled_object", [("M", two, place((1, 2, 3), (0.3, 0.4, 0.5), (0.5, 2.0, 1.3)))])
    scene(w, "scaled_child", [("M", one, None), ("M.001", one, place((1.2, 0, 0), (0.3, 0.4, 0.5), (0.5, 2.0, 1.3)))])
    scene(w, "mirrored_child", [("M", [dict(kind="CUBE", radius=0.7, size=(0.5, 0.3, 0.1))], place((1, 0, 0), (0, 0.5, 0), (1, -1.2, 0.8))),
                                ("M.004", [dict(kind="CAPSULE", radius=0.7, co=(0.2, 0, 0))], place((1.2, 0.3, 0), (0.3, 0.4, 0.5), (-1, 1, 1)))])
    scene(w, "mother_last", [("M.002", one, place((0.7, 0, 0))), ("M.001", two, place((0, 0.8, 0))), ("M", one, place((0, 0, 0.9)))])
    scene(w, "no_name_without_number", [("M.003", one, place((0.7, 0, 0))), ("M.002", one, place((0, 0.8, 0.1)))])
    scene(w, "child_with_scale_0", [("M", one, None), ("M.001", one, place((0.5, 0, 0), scale=(1, 0, 1)))])
    scene(w, "mother_with_scale_0", [("M", one, place(scale=(0, 1, 1))), ("M.001", one, place((0.5, 0, 0)))])
    scene(w, "tiny_mother", [("M", one, place(scale=(4e-4, 4e-4, 4e-4))), ("M.001", one, place((0.5, 0, 0), scale=(30, 30, 30)))], resolution=20000)
    scene(w, "small_mother", [("M", one, place(scale=(4e-4, 4e-4, 4e-4))), ("M.001", one, place((5e-4, 0, 0), scale=(0.002, 0.002, 0.002)))], resolution=1.5)


def instances(w):
    """A ball on every vertex of a mesh: the instances come in the place of the parent, and the ball itself
    in its own place, where it counts only when the parent is shown."""
    for shown in (True, False):
        clear()
        me = bpy.data.meshes.new("points")
        me.from_pydata([(0, 0, 0), (0.9, 0.1, 0), (0.2, 1.0, 0.3)], [], [])
        parent = bpy.data.objects.new("points", me)
        parent.instance_type = "VERTS"
        parent.show_instancer_for_viewport = shown
        bpy.context.scene.collection.objects.link(parent)
        mother = ball("M", [dict(kind="CAPSULE", radius=0.8, size=(0.3, 1, 1))])
        mother.parent = parent
        mother.location = (0.3, 0, 0)
        dg = bpy.context.evaluated_depsgraph_get()
        evaluated = mother.evaluated_get(dg)
        matrices = [mathutils.Matrix.Translation(v.co) @ evaluated.matrix_world for v in me.vertices]
        if shown:
            matrices.append(evaluated.matrix_world)
        write_mesh(w, "instances_%d" % shown, evaluated, [evaluated] * len(matrices), matrices, 0.4)


def renders(w):
    clear()
    made = ball("M", [dict(kind="CAPSULE", radius=0.9), dict(kind="BALL", radius=0.8, co=(0.2, 0.7, 0.1))], place(scale=(1, 1.2, 0.9)),
                resolution=0.8, render=0.35)
    bpy.utils.register_class(Grab)
    s = bpy.context.scene
    s.camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    s.collection.objects.link(s.camera)
    s.render.engine = "GRAB"
    s.render.resolution_x = s.render.resolution_y = 16
    Grab.job = lambda dg: write(w, "render", made, made.data.render_resolution, dg)
    bpy.ops.render.render()
    s.render.engine = "BLENDER_WORKBENCH"


def sweep(w):
    for seed in range(160):
        r = random.Random(seed)
        objects = [("M" if i == 0 else "M.%03d" % i, [random_element(r) for _ in range(r.choice([1, 1, 2, 3, 6]))],
                    matrix(r) if r.random() < 0.8 else None) for i in range(r.choice([1, 1, 2, 3, 5]))]
        r.shuffle(objects)
        scene(w, "random_%d" % seed, objects, True, resolution=r.choice([0.2, 0.3, 0.4, 0.55, 0.9]),
              threshold=r.choice([0.0003, 0.004, 0.03, 0.2, 0.6, 0.6, 0.6, 1.2, 2.5]))
    for n in (30, 200):
        r = random.Random(n)
        scene(w, "many_%d" % n, [("M", [random_element(r, n ** (1 / 3)) for _ in range(n)], None)], True, resolution=0.25)
    sheared = random.Random(5)
    clear()
    parent = bpy.data.objects.new("parent", None)
    bpy.context.scene.collection.objects.link(parent)
    parent.matrix_world = place(rot=(0.3, 0.2, 0.9), scale=(1, 2.5, 0.6))
    mother = ball("M", [random_element(sheared) for _ in range(3)])
    child = ball("M.001", [random_element(sheared) for _ in range(3)])
    for ob in (mother, child):
        ob.parent = parent
    mother.rotation_euler = (0.5, 0.9, 0.2)
    child.rotation_euler = (1.5, 0.1, 0.7)
    write(w, "sheared", mother, mother.data.resolution, bpy.context.evaluated_depsgraph_get(), True)
    wanted = {999, 1000, 1001}
    seed = 1000
    while wanted:
        # the edges change their order at 1000 faces
        seed += 1
        r = random.Random(seed)
        clear()
        mother = ball("M", [random_element(r) for _ in range(3)], resolution=0.3)
        dg = bpy.context.evaluated_depsgraph_get()
        faces = len(mother.evaluated_get(dg).to_mesh().polygons)
        if faces in wanted:
            wanted.remove(faces)
            write(w, "faces_%d" % faces, mother, 0.3, dg, True)
        mother.evaluated_get(dg).to_mesh_clear()
    dense(w)


def dense(w):
    r = random.Random(77)
    scene(w, "dense_%d_threads" % threads(), [("M", [random_element(r) for _ in range(6)], None)], True, resolution=0.08)


def families(w):
    groups = [
        ["Meta", "Meta.001", "Meta.002", "Other", "Other.001"],
        ["Meta.005", "Meta.002", "Meta.009"],
        ["Meta.1", "Meta.01", "Meta.001", "Meta.2"],
        ["Meta.", "Meta", "Meta..1", "Meta.x", "Meta.x.1", "Meta.x.2"],
        ["Meta.99999999999", "Meta.2147483647", "Meta.2147483648", "Meta.3"],
        ["7", "7.1", "Meta7", "Meta8", "Meta7.4"],
        [".001", ".002", "a.b", "a.b.3", "a", "a.4"],
        ["Meta", "meta.001", "Meta .001", "Meta-001", "Meta.0", "Meta.000"],
        ["Meta.1a", "Meta.1a.5", "Meta.+3", "Meta.-3", "Meta.3"],
    ]
    for n, names in enumerate(groups):
        clear()
        made = []
        for i, name in enumerate(names):
            ob = ball("temporary", [dict(kind="BALL", radius=1.0)], place((i * 8, 0, 0)))
            ob.name = name.replace(" ", "_")
            made.append(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        order = [o for o in dg.view_layer_eval.objects]
        w.case("names_%d" % n)
        w.lines.append(" ".join(["names", "s", str(len(order))] + [o.name for o in order]))
        balls = []
        for o in order:
            me = o.to_mesh()
            balls.append(sorted({round(v.co.x / 8) for v in me.vertices}) if me.vertices else [])
            o.to_mesh_clear()
        w.i("sizes", [len(b) for b in balls])
        # which objects are in the mesh of each one: the balls stand 8 apart in the order they were made
        where = {round(o.matrix_world.translation.x / 8): i for i, o in enumerate(order)}
        own = [round(o.matrix_world.translation.x / 8) for o in order]
        w.i("members", [where[x + own[i]] for i, b in enumerate(balls) for x in b])


def balls(w):
    for kind in KINDS:
        clear()
        mb = bpy.data.metaballs.new("M")
        e = mb.elements.new(type=kind)
        w.case("new_" + kind)
        elements_of(w, [e])
        w.f("ball", [mb.resolution, mb.render_resolution, mb.threshold])
        for radius in (2.0, 0.7):
            bpy.ops.object.metaball_add(type=kind, radius=radius)
            mb = bpy.context.object.data
            w.case("add_" + kind)
            w.f("add_radius", [radius])
            elements_of(w, list(mb.elements))
            w.f("ball", [mb.resolution, mb.render_resolution, mb.threshold])
    for seed in range(40):
        r = random.Random(seed)
        clear()
        ob = ball("M", [random_element(r) for _ in range(5)])
        mb = ob.data
        w.case("transform_%d" % seed)
        elements_of(w, list(mb.elements), "in_")
        m = matrix(r)
        if seed % 4 == 1:
            m = m @ matrix(r)
        if seed % 4 == 2:
            m = place(rot=r.choice([(math.pi, 0, 0), (0, math.pi, 0), (0, 0, math.pi), (0, 0, 0), (3, 3, 0)]))
        w.f("by", columns(m))
        mb.transform(m)
        elements_of(w, list(mb.elements), "out_")
        for center in ("MEDIAN", "BOUNDS"):
            before = [e.co.copy() for e in mb.elements]
            w.f("before_" + center.lower(), [x for c in before for x in c])
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.origin_set(type="GEOMETRY_ORIGIN", center=center)
            w.f("after_" + center.lower(), [x for e in mb.elements for x in e.co])


if "META_THREADS" in os.environ:
    w = Writer(os.environ["META_OUT"])
    dense(w)
    w.close()
    sys.exit()
w = Writer("meta.txt")
small(w)
instances(w)
renders(w)
w.close()
w = Writer("meta_sweep.txt")
sweep(w)
for n in (1, 2, 3, 8, 16):
    # the order of the edges depends on the number of threads
    part = os.path.join(bpy.app.tempdir, "part.txt")
    subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "-t", str(n), "--python", os.path.abspath(__file__)],
                   env={**os.environ, "META_THREADS": str(n), "META_OUT": part}, check=True, stdout=subprocess.DEVNULL)
    w.lines += open(part).read().splitlines()
w.close()
w = Writer("meta_family.txt")
families(w)
w.close()
w = Writer("meta_ball.txt")
balls(w)
w.close()
