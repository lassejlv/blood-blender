# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json and shapes/ of this package.

    python3 pkg/geonodes_mesh/parity.py     from the root of the repository
"""
from cases import *

C = Checks('pkg/geonodes_mesh')
check = C.check
NEAR = (1e-6, 2e-6)

# --- primitives ---------------------------------------------------------------------------------
UV = [('UV Map', 'FLOAT2', 'CORNER')]
box = lambda s, x, y, z, **k: result(G + 'MeshCube', {'Size': s, 'Vertices X': x, 'Vertices Y': y, 'Vertices Z': z}, **k)
check('cube', G + 'MeshCube', [box([1, 1, 1], 2, 2, 2), box([1, 2, 3], 2, 2, 2, store=UV), box([1.5, .7, 2.2], 4, 3, 5, store=UV), box([2, 1, 1], 2, 5, 3, store=UV), box([1, 1, 1], 3, 2, 2, store=UV),
    box([1, 2, 3], 4, 3, 1, store=UV), box([1, 2, 3], 4, 1, 3, store=UV), box([1, 2, 3], 1, 4, 3, store=UV), box([1, 2, 3], 5, 1, 1), box([1, 2, 3], 1, 5, 1), box([1, 2, 3], 1, 1, 5), box([1, 2, 3], 1, 1, 1), box([1, 1, 1], 0, 2, 2),
    box([1, 1, 1], 12, 14, 13, store=UV)], NEAR)
check('grid', G + 'MeshGrid', [result(G + 'MeshGrid', {'Size X': a, 'Size Y': b, 'Vertices X': x, 'Vertices Y': y}, store=UV) for a, b, x, y in ((1, 1, 3, 3), (2, .5, 5, 4), (1, 2, 2, 7), (0, 1, 3, 3), (1, 1, 1, 4), (1, 1, 4, 1), (1, 1, 1, 1), (1, 1, 0, 3))], NEAR)
line = lambda m, c, **i: result(G + 'MeshLine', {k.replace('_', ' '): v for k, v in i.items()}, {'mode': m, 'count_mode': c})
check('line', G + 'MeshLine', [line('OFFSET', 'TOTAL', Count=7, Start_Location=[1, 2, 3], Offset=[.3, -.2, .1]), line('OFFSET', 'TOTAL', Count=1, Offset=[1, 0, 0]), line('OFFSET', 'TOTAL', Count=0), line('OFFSET', 'RESOLUTION', Count=4, Offset=[1, 0, 1]),
    line('END_POINTS', 'TOTAL', Count=6, Start_Location=[1, 2, 3], Offset=[-1, 0, .5]), line('END_POINTS', 'TOTAL', Count=1, Offset=[1, 2, 3]), line('END_POINTS', 'RESOLUTION', Resolution=.3, Start_Location=[1, 2, 3], Offset=[-1, 0, .5])], NEAR)
check('circle', G + 'MeshCircle', [result(G + 'MeshCircle', {'Vertices': n, 'Radius': r}, {'fill_type': f}) for f in ('NONE', 'NGON', 'TRIANGLE_FAN') for n, r in ((32, 1), (5, .3), (3, -2), (2, 1))], NEAR)
caps = lambda f, top, bottom: UV + [('Side', 'BOOLEAN', 'FACE'), ('Top', 'BOOLEAN', 'FACE' if f != 'NONE' and top else 'POINT'), ('Bottom', 'BOOLEAN', 'FACE' if f != 'NONE' and bottom else 'POINT')]
check('cylinder', G + 'MeshCylinder', [result(G + 'MeshCylinder', {'Vertices': n, 'Side Segments': s, 'Radius': r, 'Depth': d, **({} if f == 'NONE' else {'Fill Segments': k})}, {'fill_type': f}, store=caps(f, r, r))
    for f in ('NONE', 'NGON', 'TRIANGLE_FAN') for n, s, k, r, d in ((32, 1, 1, 1, 2), (7, 3, 4, .6, 1.5), (3, 1, 2, 2, -1), (5, 3, 1, 0, 2), (5, 2, 1, 0, 0), (2, 1, 1, 1, 1))], NEAR)
check('cone', G + 'MeshCone', [result(G + 'MeshCone', {'Vertices': n, 'Side Segments': s, 'Radius Top': a, 'Radius Bottom': b, 'Depth': d, **({} if f == 'NONE' else {'Fill Segments': k})}, {'fill_type': f}, store=caps(f, a, b))
    for f in ('NONE', 'NGON', 'TRIANGLE_FAN') for n, s, k, a, b, d in ((32, 1, 1, 0, 1, 2), (7, 3, 4, .6, 1.2, 1.5), (6, 3, 2, 0, 2, 1), (6, 3, 2, 1, 0, 1), (5, 1, 1, .5, 1, 2), (4, 3, 1, 0, 0, 2), (4, 1, 0, 1, 2, 2))], NEAR)
check('uv sphere', G + 'MeshUVSphere', [result(G + 'MeshUVSphere', {'Segments': s, 'Rings': r, 'Radius': d}, store=UV) for s, r, d in ((32, 16, 1), (3, 3, 1), (7, 5, .4), (4, 2, 2), (2, 4, 1))], NEAR)
check('ico sphere', G + 'MeshIcoSphere', [result(G + 'MeshIcoSphere', {'Radius': r, 'Subdivisions': s}, store=UV) for r, s in ((1, 1), (.5, 2), (-2, 3), (1, 5), (1, 0))], (2e-6, 2e-6))

# --- fields that read the mesh ------------------------------------------------------------------
SUZ, CUBE, FINS, PARTS, CYL, CONCAVE = ('fixture:' + n for n in ('suzanne', 'cube_uv', 'three_fins', 'loose_parts', 'cylinder', 'concave'))
CRV = C.curves('curves', [4, 5, 1, 3, 2])
PTS = C.points('points', 30, 1)
I = 'INT'
LISTS = {'CornersOfEdge': ('Edge Index', 'Corner Index', 'EDGE'), 'CornersOfFace': ('Face Index', 'Corner Index', 'FACE'), 'CornersOfVertex': ('Vertex Index', 'Corner Index', 'POINT'), 'EdgesOfVertex': ('Vertex Index', 'Edge Index', 'POINT')}
for n, (index, out, home) in LISTS.items():
    outs = [(out, I), ('Total', I)]
    check(n, G + n, [table(G + n, g, home, outs) for g in (SUZ, FINS, PARTS, CRV)] + [table(G + n, SUZ, home, outs, {'Sort Index': k}) for k in (1, -1, 7)]
        + [table(G + n, SUZ, d, outs, {index: Field(I, 3, Min=-3, Max=60), 'Sort Index': Field(I, 4, Min=-5, Max=5), 'Weights': w}) for d in ('POINT', 'CORNER') for w in (Field('FLOAT', 1), Field(I, 1, Min=0, Max=1), 0)])
for n, outs in {'EdgesOfCorner': ['Next Edge Index', 'Previous Edge Index'], 'FaceOfCorner': ['Face Index', 'Index in Face'], 'VertexOfCorner': ['Vertex Index']}.items():
    outs = [(o, I) for o in outs]
    check(n, G + n, [table(G + n, g, 'CORNER', outs) for g in (SUZ, CYL, FINS)] + [table(G + n, SUZ, 'FACE', outs, {'Corner Index': Field(I, 2, Min=-2, Max=300)}), table(G + n, CRV, 'POINT', outs)])
check('offset corner in face', G + 'OffsetCornerInFace', [table(G + 'OffsetCornerInFace', g, d, [('Corner Index', I)], i) for g, d, i in ((SUZ, 'CORNER', {'Offset': 1}), (SUZ, 'CORNER', {'Offset': -6}), (CYL, 'POINT', {'Corner Index': Field(I, 2, Min=-2, Max=90), 'Offset': Field(I, 3, Min=-9, Max=9)}))])
DOMAINS = ('POINT', 'EDGE', 'FACE', 'CORNER')
def measure(n, outs, tolerance=NEAR, meshes=(SUZ, FINS, PARTS, CYL, CONCAVE), inputs=None, **k):
    check(n, G + n, [table(G + n, g, d, outs, inputs) for g in meshes for d in DOMAINS] + [table(G + n, CRV, 'POINT', outs, inputs)], tolerance, **k)
measure('InputMeshEdgeAngle', [('Unsigned Angle', 'FLOAT'), ('Signed Angle', 'FLOAT')], (2e-6, 2e-6))
measure('InputMeshEdgeNeighbors', [('Face Count', I)])
measure('InputMeshEdgeVertices', [('Vertex Index 1', I), ('Vertex Index 2', I), ('Position 1', 'FLOAT_VECTOR'), ('Position 2', 'FLOAT_VECTOR')])
measure('InputMeshFaceArea', [('Area', 'FLOAT')])
measure('InputMeshFaceIsPlanar', [('Planar', 'BOOLEAN')], (0, 0), (SUZ, CYL, CONCAVE), {'Threshold': Field('FLOAT', 3, Min=0, Max=.1)})
measure('InputMeshFaceNeighbors', [('Vertex Count', I), ('Face Count', I)])
measure('InputMeshIsland', [('Island Index', I), ('Island Count', I)])
measure('InputMeshVertexNeighbors', [('Vertex Count', I), ('Face Count', I)])
def marked(name, kind, domain, count):
    """Suzanne with an attribute that a node reads."""
    m = json.load(open('tools/parity/fixtures/suzanne.json'))
    size = {'edge': len(m['edges']) // 2, 'face': len(m['face_offsets']) - 1}[domain]
    m.setdefault('attributes', {})[name] = {'type': kind, 'domain': domain, 'data': C.ints(size, 0, count - 1)}
    return C.shape(name, m)
SHARP_EDGE, SHARP_FACE, SLOTS = marked('sharp_edge', 'BOOLEAN', 'edge', 2), marked('sharp_face', 'BOOLEAN', 'face', 2), marked('material_index', 'INT', 'face', 4)
measure('InputEdgeSmooth', [('Smooth', 'BOOLEAN')], (0, 0), (SUZ, SHARP_EDGE))
measure('InputShadeSmooth', [('Smooth', 'BOOLEAN')], (0, 0), (SUZ, SHARP_FACE))
measure('InputMaterialIndex', [('Material Index', I)], (0, 0), (SUZ, SLOTS))

# --- groups and paths ---------------------------------------------------------------------------
some = lambda seed, p=.5: Field('BOOLEAN', seed, Probability=p)
measure('MeshFaceSetBoundaries', [('Boundary Edges', 'BOOLEAN')], (0, 0), (SUZ, FINS, CYL), {'Face Set': Field(I, 3, Min=0, Max=2)})
measure('EdgesToFaceGroups', [('Face Group ID', I)], (0, 0), (SUZ, FINS, CYL, PARTS), {'Boundary Edges': some(4, .7)})
paths = G + 'InputShortestEdgePaths'
check('shortest edge paths', paths, [table(paths, g, d, [('Next Vertex Index', I), ('Total Cost', 'FLOAT')], {'End Vertex': some(2, p), 'Edge Cost': Field('FLOAT', 5, Min=-.1, Max=2)}, count=300) for g in (SUZ, PARTS) for d in ('POINT', 'EDGE') for p in (.02, .3)]
    + [table(paths, SUZ, 'POINT', [('Next Vertex Index', I), ('Total Cost', 'FLOAT')], {'End Vertex': e, 'Edge Cost': c}, count=300) for e, c in ((False, 1), (some(7, .01), 1))], (2e-6, 2e-6))
def ways(p, cost=3):
    """The way each vertex goes, as "Next Vertex Index"."""
    a, l, o = some(2, p).make('ends')
    b, k, q = Field('FLOAT', cost).make('cost')
    return Field(I, nodes=a + b + [node('ways', paths)], links=l + k + [o + ['ways', 'End Vertex'], q + ['ways', 'Edge Cost']], out=['ways', 'Next Vertex Index'])
to = G + 'EdgePathsToSelection'
check('edge paths to selection', to, [table(to, g, d, [('Selection', 'BOOLEAN')], {'Start Vertices': some(8, .1), 'Next Vertex Index': w}, count=300) for g in (SUZ, PARTS) for d in ('EDGE', 'POINT') for w in (ways(.02), Field(I, 3, Min=-2, Max=600))] + [table(to, SUZ, 'EDGE', [('Selection', 'BOOLEAN')])])
near = G + 'ClusterByConnected'
check('cluster by connected', near, [table(near, g, d, [('Cluster ID', I)], i, count=300) for g, d, i in ((SUZ, 'POINT', {'Distance': .1}), (SUZ, 'FACE', {'Distance': .2, 'Selection': some(3)}), (SUZ, 'POINT', {'Distance': .4, 'Position': Field('FLOAT_VECTOR', 4)}), (PARTS, 'POINT', {'Distance': 5}), (PTS, 'POINT', {'Distance': 5}), (SUZ, 'POINT', {'Selection': False}))])
near = G + 'ClusterByDistance'
check('cluster by distance', near, [table(near, g, d, [('Cluster ID', I)], i, count=300) for g, d, i in ((SUZ, 'POINT', {'Distance': .1}), (SUZ, 'FACE', {'Distance': .2, 'Selection': some(3)}), (SUZ, 'CORNER', {'Distance': .01}), (SUZ, 'EDGE', {'Distance': .3, 'Group ID': Field(I, 3, Min=-2, Max=3)}), (PTS, 'POINT', {'Distance': .6}), (CRV, 'POINT', {'Distance': 2}), (SUZ, 'POINT', {'Selection': False}))])

C.write()
