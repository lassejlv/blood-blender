# SPDX-License-Identifier: GPL-3.0-or-later
"""mesh_calc_edges on a grid of 1156 cells and on small meshes, for 1, 2, 4 and 8 threads, with
edges that are there, loose or repeated; and the Triangulate node on the same grid. Blender's
order of new edges depends on the number of threads, so the script starts Blender once for each.
~/blender/blender --background --python pkg/geom/tests/gen/tri_edges.py"""
import json
import os
import subprocess
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fix  # noqa: E402
import tri_tess  # noqa: E402


def cases():
    r = fix.rng(9)
    out = []
    for n in (34, 3, 4):
        verts, faces = tri_tess.grid(r, n, True)
        out.append((verts, faces, []))
        some = []
        for f in faces:
            for k in range(len(f)):
                if r.random() < 0.2:
                    some.append((f[k], f[k - 1]))
        some += [(r.randrange(len(verts) // 2), len(verts) - 1 - r.randrange(len(verts) // 2)) for _ in range(9)]
        some += some[3:9] + [(b, a) for a, b in some[5:12]]
        r.shuffle(some)
        out.append((verts, faces, some))
    return out


def child():
    """The results for the number of threads this Blender was started with."""
    group, node = node_group()
    out = []
    for verts, faces, some in cases():
        me = bpy.data.meshes.new("m")
        me.vertices.add(len(verts))
        me.vertices.foreach_set("co", [x for v in verts for x in v])
        me.edges.add(len(some))
        me.edges.foreach_set("vertices", [v for e in some for v in e])
        flat = [v for f in faces for v in f]
        me.loops.add(len(flat))
        me.loops.foreach_set("vertex_index", flat)
        me.polygons.add(len(faces))
        starts = [0]
        for f in faces:
            starts.append(starts[-1] + len(f))
        me.polygons.foreach_set("loop_start", starts[:-1])
        me.attributes.new("src", 'INT', 'EDGE').data.foreach_set("value", list(range(1, len(some) + 1)))
        me.update(calc_edges=True)
        one = [[v for e in me.edges for v in e.vertices], [l.edge_index for l in me.loops],
               [d.value - 1 for d in me.attributes["src"].data if d.value]]
        ob = bpy.data.objects.new("o", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.modifiers.new("n", 'NODES').node_group = group
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        one += [[v for e in ev.edges for v in e.vertices], [l.edge_index for l in ev.loops]]
        out.append(one)
        bpy.data.objects.remove(ob)
    print("RESULT " + json.dumps(out))


def node_group():
    g = bpy.data.node_groups.new("tri", 'GeometryNodeTree')
    g.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    i, o, t = (g.nodes.new(k) for k in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeTriangulate'))
    t.inputs['Quad Method'].default_value = 'Fixed'
    t.inputs['N-gon Method'].default_value = 'Clip'
    g.links.new(i.outputs[0], t.inputs['Mesh'])
    g.links.new(t.outputs['Mesh'], o.inputs[0])
    return g, t


def mix(xs):
    """FNV-1a, `geom.testing.mix`."""
    h = 0xcbf29ce484222325
    for x in xs:
        h = ((h ^ x) * 0x100000001b3) & 0xffffffffffffffff
    return h


def main():
    out = fix.Fixture("tri_edges.txt", "Faces and edges, and hashes of what mesh_calc_edges and the Triangulate node give")
    results = {}
    for threads in (1, 2, 4, 8):
        text = subprocess.run([bpy.app.binary_path, "--background", "-t", str(threads), "--python",
                               os.path.abspath(__file__), "--", "child"], capture_output=True, text=True).stdout
        line = [x for x in text.splitlines() if x.startswith("RESULT ")][0]
        results[threads] = json.loads(line[7:])
    for k, (verts, faces, some) in enumerate(cases()):
        out.tag("mesh")
        out.vecs(verts)
        out.ints([len(f) for f in faces])
        out.ints([v for f in faces for v in f])
        out.ints([v for e in some for v in e])
        for threads in (1, 2, 4, 8):
            one = results[threads][k]
            out.i(threads)
            for xs in one:
                h = mix(xs)
                out.i(len(xs), h >> 32, h & 0xffffffff)
    out.save()


if "child" in sys.argv:
    child()
else:
    main()
