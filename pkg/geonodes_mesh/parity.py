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
WIDTH = {'FLOAT': 1, 'INT': 1, 'BOOLEAN': 1, 'FLOAT_VECTOR': 3, 'FLOAT2': 2, 'FLOAT_COLOR': 4, 'QUATERNION': 4}
unit = lambda v: [round(x / sum(y * y for y in v) ** .5, 7) for x in v]
def dressed(name, base, attributes, count=4):
    """A fixture with attributes: name, type, domain."""
    m = json.load(open('tools/parity/fixtures/%s.json' % base))
    size = {'point': len(m['positions']) // 3, 'edge': len(m['edges']) // 2, 'face': len(m['face_offsets']) - 1, 'corner': len(m['corner_verts'])}
    for a, kind, domain in attributes:
        if kind == 'QUATERNION':
            m.setdefault('attributes', {})[a] = {'type': kind, 'domain': domain, 'size': 4, 'data': [x for _ in range(size[domain]) for x in unit(C.numbers(4, 0, 1))]}
            continue
        n = size[domain] * WIDTH[kind]
        m.setdefault('attributes', {})[a] = {'type': kind, 'domain': domain, 'size': WIDTH[kind], 'data': C.ints(n, 0, 1 if kind == 'BOOLEAN' else count - 1) if kind in ('INT', 'BOOLEAN') else C.numbers(n, 0, 1)}
    return C.shape(name, m)
marked = lambda name, kind, domain, count: dressed(name, 'suzanne', [(name, kind, domain)], count)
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

# --- nodes that change a mesh -------------------------------------------------------------------
KINDS = [('p float', 'FLOAT', 'point'), ('p int', 'INT', 'point'), ('p bool', 'BOOLEAN', 'point'), ('p quat', 'QUATERNION', 'point'), ('e vector', 'FLOAT_VECTOR', 'edge'), ('e bool', 'BOOLEAN', 'edge'), ('e int', 'INT', 'edge'),
    ('f float', 'FLOAT', 'face'), ('f bool', 'BOOLEAN', 'face'), ('f color', 'FLOAT_COLOR', 'face'), ('c vector', 'FLOAT_VECTOR', 'corner'), ('c uv', 'FLOAT2', 'corner'), ('c bool', 'BOOLEAN', 'corner'), ('c int', 'INT', 'corner')]
RICH, RICH_FINS, RICH_CYL, RICH_PARTS, RICH_CONCAVE, RICH_GRID = (dressed('rich_' + n, n, KINDS) for n in ('suzanne', 'three_fins', 'cylinder', 'loose_parts', 'concave', 'grid'))
RICHES = (RICH, RICH_FINS, RICH_CYL, RICH_PARTS, RICH_CONCAVE)
CUBES = {'instances': [RICH_CYL, './shapes/points.json'], 'handles': [0, 1, 0], 'matrices': [[1, 0, 0, k, 0, 1, 0, 2, 0, 0, 2, 0, 0, 0, 0, 1] for k in range(3)]}
ALL = {'join': [RICH_CYL, CRV, PTS, CUBES]}
def edit(n, cases, tolerance=NEAR, out='Mesh', props=None, menus=(), into='Mesh'):
    check(n, G + n, [result(G + n, {into: g, **i}, p or props, out, menus=menus) for g, i, p in [(c + (None,))[:3] for c in cases]], tolerance)
edit('FlipFaces', [(g, {}) for g in RICHES] + [(RICH, {'Selection': some(3)}), (ALL, {'Selection': some(4)})])
QUADS, NGONS = ('Beauty', 'Fixed', 'Fixed Alternate', 'Shortest Diagonal', 'Longest Diagonal'), ('Beauty', 'Clip')
edit('Triangulate', [(g, {'Quad Method': q, 'N-gon Method': n}) for q in QUADS for n in NGONS for g in (RICH, RICH_CYL, RICH_CONCAVE)] + [(RICH, {'Selection': some(3)}), (RICH_FINS, {}), (ALL, {})], menus=('Quad Method', 'N-gon Method'))
edit('SplitEdges', [(g, {}) for g in RICHES] + [(g, {'Selection': some(k, p)}) for g in RICHES for k, p in ((3, .5), (4, .2), (5, .8))] + [(ALL, {'Selection': some(6)})])
edit('MergeByDistance', [(g, {'Distance': d, 'Mode': m}) for g in (RICH, RICH_FINS, RICH_CYL) for m in ('All', 'Connected') for d in (.05, .15, .6)] + [(RICH, {'Distance': .2, 'Mode': m, 'Selection': some(3)}) for m in ('All', 'Connected')] + [(ALL, {'Distance': .7}), (C.points('id_points', 40, 1, id={'type': 'INT', 'domain': 'point', 'data': C.ints(40, 0, 9)}, w={'type': 'FLOAT', 'domain': 'point', 'data': C.numbers(40)}), {'Distance': .4, 'Selection': some(5)})], out='Geometry', into='Geometry', menus=('Mode',))
edit('DualMesh', [(g, {'Keep Boundaries': k}) for g in RICHES + (RICH_GRID, 'fixture:torus', ALL) for k in (False, True)], out='Dual Mesh')
edit('SubdivideMesh', [(g, {'Level': l}) for g in (RICH, RICH_FINS, RICH_CYL, RICH_PARTS) for l in (0, 1, 2)] + [(RICH_CONCAVE, {'Level': 3})], (2e-6, 2e-6))
UVS, ENDS = ('None', 'Keep Corners', 'Keep Corners, Junctions', 'Keep Corners, Junctions, Concave', 'Keep Boundaries', 'All'), ('Keep Corners', 'All')
edit('SubdivisionSurface', [(g, {'Level': 2, 'UV Smooth': u, 'Boundary Smooth': b}) for u in UVS for b in ENDS for g in (CUBE, RICH_GRID)] + [(RICH, {'Level': 1}), (RICH, {'Level': 1, 'Limit Surface': False}), (RICH_CYL, {'Level': 2, 'Edge Crease': Field('FLOAT', 3, Min=-.5, Max=1.2)}), (RICH_PARTS, {'Level': 2, 'Vertex Crease': Field('FLOAT', 3), 'Quality': 5}), (RICH_CYL, {'Level': 2, 'Edge Crease': .5, 'Limit Surface': False}), (RICH, {'Level': 0})], (2e-6, 4e-6), menus=('UV Smooth', 'Boundary Smooth'))

# --- from a mesh to something else --------------------------------------------------------------
edit('MeshToPoints', [(g, {}, {'mode': m}) for m in ('VERTICES', 'EDGES', 'FACES', 'CORNERS') for g in (RICH_CYL, RICH_PARTS)] + [(RICH, {'Selection': some(3), 'Radius': Field('FLOAT', 4, Min=-1, Max=1), 'Position': Field('FLOAT_VECTOR', 5)}, {'mode': m}) for m in ('VERTICES', 'EDGES', 'FACES', 'CORNERS')] + [(ALL, {}, {'mode': 'FACES'}), (CRV, {}, {'mode': 'VERTICES'})], out='Points')
PEN = C.shape('pencil', {'layers': [{'name': n, 'strokes': C.numbers(3 * k), 'offsets': [0, 4, k], 'attributes': {}} for n, k in (('Lines', 9), ('Fills', 12))], 'attributes': {}})
SIZED = C.points('sized', 20, 1, radius={'type': 'FLOAT', 'domain': 'point', 'data': C.numbers(20, 0, 1)})
box = G + 'BoundBox'
check('bounding box', box, [{'inputs': {'Geometry': g, 'Use Radius': r}} for g in (SUZ, SIZED, PTS, CRV, PEN, ALL) for r in (True, False)], NEAR, NODE)
edit('ConvexHull', [(g, {}) for g in (SUZ, RICH_CYL, RICH_GRID, PTS, CRV, PEN, {'join': [CUBE, PTS, CRV]}, ALL)], out='Convex Hull', into='Geometry')
edit('EdgePathsToCurves', [(g, {'Start Vertices': some(8, .1), 'Next Vertex Index': w}) for g in (RICH, RICH_PARTS) for w in (ways(.02), Field(I, 3, Min=-2, Max=600))] + [(ALL, {'Next Vertex Index': ways(.2)}), (RICH, {})], out='Curves')

# --- materials and shading ----------------------------------------------------------------------
def block(name):
    return {'data': 'MATERIAL', 'name': name}
def coloured(mesh, *materials):
    return {'mesh': mesh, 'materials': list(materials)}
TWO = coloured(SLOTS, 'a', 'b', 'a', 'c')
LINES = {**json.load(open(C.folder + '/shapes/curves.json')), 'materials': ['a']}
picked = lambda n, on='FACE': [node('mine', G + 'MaterialSelection', {}, {'Material': block(n)})]
def seen_as(names, case, domain='FACE'):
    """Stores which elements have each material, since materials themselves are not compared."""
    end = [l for l in case['links'] if l[2] == 'Group Output'][0]
    at = end[:2]
    for n in names:
        case['nodes'] += [node('is ' + n, G + 'MaterialSelection', {}, {'Material': block(n)}), node('mark ' + n, G + 'StoreNamedAttribute', {'data_type': 'BOOLEAN', 'domain': domain}, {'Name': 'has ' + n})]
        case['links'] += [at + ['mark ' + n, 'Geometry'], ['is ' + n, 'Selection', 'mark ' + n, 'Value']]
        at = ['mark ' + n, 'Geometry']
    case['links'] = [l for l in case['links'] if l is not end] + [at + end[2:]]
    return case
put = lambda g, name, domain='FACE', **i: seen_as('abcd', result(G + 'SetMaterial', {'Geometry': g, 'Material': block(name), **i}, out='Geometry'), domain)
check('set material', G + 'SetMaterial', [put(g, n) for g in (SUZ, TWO) for n in 'ad'] + [put(g, n, Selection=some(3)) for g in (SUZ, TWO, coloured(SUZ, 'b')) for n in 'ad'] + [put(LINES, n, 'CURVE', Selection=s) for n in 'ab' for s in (True, some(4))] + [result(G + 'SetMaterial', {'Geometry': ALL, 'Material': block('a')}, out='Geometry')])
swap = G + 'ReplaceMaterial'
check('replace material', swap, [seen_as('abcd', result(swap, {'Geometry': g, 'Old': block(a), 'New': block(b)}, out='Geometry'), d) for g, d in ((TWO, 'FACE'), (LINES, 'CURVE')) for a, b in ('ab', 'ad', 'da')])
pick = G + 'MaterialSelection'
check('material selection', pick, [table(pick, g, d, [('Selection', 'BOOLEAN')], {'Material': block(n)}) for n in 'abd' for g, d in ((TWO, 'FACE'), (TWO, 'POINT'), (TWO, 'CORNER'), (LINES, 'CURVE'), (LINES, 'POINT'), (SUZ, 'FACE'))])
mat = G + 'InputMaterial'
check('material', mat, [table(pick, TWO, 'FACE', [('Selection', 'BOOLEAN')], {'Material': Field('MATERIAL', nodes=[node('m', mat, {'material': block(n)})], out=['m', 'Material'])}) for n in 'abd'])
edit('SetMaterialIndex', [(g, {'Material Index': Field(I, 3, Min=-3, Max=9), **s}) for g in (RICH, CRV, PEN, ALL) for s in ({}, {'Selection': some(4)})] + [(RICH, {'Material Index': 2})], out='Geometry', into='Geometry')
edit('SetShadeSmooth', [(g, {'Shade Smooth': v, **s}, {'domain': d}) for d in ('FACE', 'EDGE') for g in (SHARP_FACE, SHARP_EDGE) for v in (True, False, some(5)) for s in ({}, {'Selection': some(4)}, {'Selection': False})] + [(ALL, {'Shade Smooth': False}, {'domain': 'FACE'})], out='Geometry', into='Geometry')

C.write()
