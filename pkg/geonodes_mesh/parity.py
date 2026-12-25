# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json and shapes/ of this package.

    python3 pkg/geonodes_mesh/parity.py     from the root of the repository
"""
import random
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
tops = {'VERTICES': ('POINT', 'EDGE'), 'EDGES': ('EDGE', 'FACE'), 'FACES': ('FACE', 'FACE')}
pull = lambda m, g, **i: result(G + 'ExtrudeMesh', {'Mesh': g, **{k.replace('_', ' '): v for k, v in i.items()}}, {'mode': m}, store=[('Top', 'BOOLEAN', tops[m][0]), ('Side', 'BOOLEAN', tops[m][1])])
AWAY = {'Offset': Field('FLOAT_VECTOR', 6), 'Offset_Scale': Field('FLOAT', 7)}
check('extrude mesh', G + 'ExtrudeMesh', [pull(m, g, **w, **k, **({'Selection': some(4, p)} if p else {})) for m, k in (('VERTICES', {}), ('EDGES', {}), ('FACES', {'Individual': True}), ('FACES', {'Individual': False})) for g, w, p in [(g, {'Offset_Scale': .3}, 0) for g in RICHES] + [(g, AWAY, .5) for g in RICHES] + [(RICH, AWAY, .1), (RICH_GRID, AWAY, .8), (SUZ, {}, -1)]] + [result(G + 'ExtrudeMesh', {'Mesh': g, 'Offset Scale': .3, 'Selection': some(4, .6)}, {'mode': m}) for m in tops for g in (ALL, CRV)], (2e-6, 2e-6))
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

# --- sampling a surface --------------------------------------------------------------------------
PLACES = C.points('places', 90, 1.4)
def sampling(n, cases, tolerance, outs, count=90, menus=()):
    check(n, G + n, [table(G + n, PLACES, 'POINT', [o if len(o) == 2 else (o[0], p.get('data_type', 'FLOAT')) for o in outs], i, p, count, menus) for i, p in cases], tolerance)
IDS, WHERE = Field(I, 6, Min=0, Max=2), Field('FLOAT_VECTOR', 9, Min=[-1.5] * 3, Max=[1.5] * 3)
PAIR = {'join': [RICH, C.points('few', 12, 1.2)]}
sampling('Proximity', [({'Target': g, **i}, {'target_element': t}) for t in ('POINTS', 'EDGES', 'FACES') for g in (RICH, RICH_CYL, PAIR) for i in ({}, {'Group ID': IDS, 'Sample Group ID': Field(I, 7, Min=0, Max=3), 'Source Position': WHERE})], (2e-6, 2e-6), [('Position', 'FLOAT_VECTOR'), ('Distance', 'FLOAT'), ('Is Valid', 'BOOLEAN')])
value = lambda t: Field(t, 11)
sampling('SampleNearestSurface', [({'Mesh': g, 'Value': value(t), **i}, {'data_type': t}) for t in VALUES for g, i in ((RICH, {}), (RICH_CYL, {'Group ID': IDS, 'Sample Group ID': Field(I, 7, Min=0, Max=3), 'Sample Position': WHERE}))] + [({'Mesh': RICH, 'Value': attribute(a, t)}, {'data_type': t}) for a, t in (('f float', 'FLOAT'), ('p quat', 'QUATERNION'), ('c vector', 'FLOAT_VECTOR'), ('e int', I), ('p bool', 'BOOLEAN'), ('f color', 'FLOAT_COLOR'))], (1e-5, 1e-5), [('Value',), ('Is Valid', 'BOOLEAN')])
sampling('SampleUVSurface', [({'Mesh': g, 'Value': value(t), 'Source UV Map': attribute(u, 'FLOAT_VECTOR'), 'Sample UV': Field('FLOAT_VECTOR', 9, Min=[-.1] * 3, Max=[1.1] * 3)}, {'data_type': t}) for t in VALUES for g, u in (('fixture:suzanne_uv', 'UVMap'), (CUBE, 'UVMap'))], (1e-5, 1e-5), [('Value',), ('Is Valid', 'BOOLEAN')])
rays = {'Ray Direction': Field('FLOAT_VECTOR', 21, Min=[-1] * 3, Max=[1] * 3)}
sampling('Raycast', [({'Target Geometry': g, 'Attribute': value(t), 'Interpolation': m, **rays}, {'data_type': t}) for t in VALUES for m in ('Interpolated', 'Nearest') for g in (RICH, RICH_CYL)] + [({'Target Geometry': RICH, 'Ray Length': Field('FLOAT', 4, Min=0, Max=1), 'Source Position': WHERE, **rays}, {}), ({'Target Geometry': 'fixture:grid'}, {})], (1e-5, 1e-5), [('Is Hit', 'BOOLEAN'), ('Hit Position', 'FLOAT_VECTOR'), ('Hit Normal', 'FLOAT_VECTOR'), ('Hit Distance', 'FLOAT'), ('Attribute',)], menus=('Interpolation',))

# --- points on a surface, and things on points ---------------------------------------------------
spread = G + 'DistributePointsOnFaces'
turns = [('Normal', 'FLOAT_VECTOR', 'POINT'), ('Rotation', 'QUATERNION', 'POINT')]
MIXED = dressed('mixed_shading', 'suzanne', [('sharp_face', 'BOOLEAN', 'face')])
check('distribute points on faces', spread, [result(spread, {'Mesh': g, 'Density': d, 'Seed': s, **i}, {'distribute_method': 'RANDOM', 'use_legacy_normal': l}, 'Points', turns) for g, d, s, l, i in ((RICH, 10, 0, False, {}), (RICH, Field('FLOAT', 3, Min=-3, Max=30), 7, False, {}), (RICH_CYL, 20, -3, True, {'Selection': some(4)}), (MIXED, 15, 2, False, {}), (SHARP_FACE, 5, 1, False, {}), (CUBE, 40, 1, False, {}), (ALL, 8, 0, False, {}), (SUZ, 10, 0, False, {'Selection': False}))]
    + [result(spread, {'Mesh': g, 'Distance Min': a, 'Density Max': d, 'Density Factor': f, 'Seed': s, **i}, {'distribute_method': 'POISSON', 'use_legacy_normal': False}, 'Points', turns) for g, a, d, f, s, i in ((RICH, .15, 60, 1, 0, {}), (RICH_CYL, .3, 30, Field('FLOAT', 5), 4, {}), (MIXED, 0, 20, .5, 1, {'Selection': some(4)}), (SUZ, .1, 0, 1, 0, {}), (ALL, .2, 20, 1, 3, {}), (CRV, .1, 10, 1, 0, {}))], (2e-6, 2e-6))
onto = G + 'InstanceOnPoints'
KIT = {'instances': [CUBE, './shapes/few.json', 'fixture:plane'], 'handles': [2, 0, 1, 0], 'matrices': [[1, 0, 0, k, 0, 0, -1, 0, 0, 1, 0, 2, 0, 0, 0, 1] for k in range(4)]}
turned = {'Rotation': Field('QUATERNION', 8), 'Scale': Field('FLOAT_VECTOR', 9)}
check('instance on points', onto, [result(onto, {'Points': g, 'Instance': x, **i}, None, 'Instances') for g in (RICH_CYL, SIZED, CRV, PEN) for x, i in ((CUBE, turned), (KIT, {'Pick Instance': True, **turned}), (KIT, {'Pick Instance': some(4), 'Instance Index': Field(I, 5, Min=-9, Max=9), 'Selection': some(6)}))]
    + [result(onto, {'Points': ALL, 'Instance': CUBE}, None, 'Instances'), result(onto, {'Points': PTS, 'Instance': {'join': [KIT, CUBE]}, 'Pick Instance': True}, None, 'Instances'), result(onto, {'Points': PTS, 'Instance': CUBE, 'Pick Instance': True}, None, 'Instances')], (2e-6, 2e-6))

# --- boolean --------------------------------------------------------------------------------------
def placed(shape, *at):
    """A shape moved and turned a little, as an instance."""
    a, b, x, y, z = at
    return {'instances': [shape], 'handles': [0], 'matrices': [[a, -b, 0, x, b, a, 0, y, 0, 0, 1, z, 0, 0, 0, 1]]}
BLOCK, BLOCKS = dressed('rich_cube', 'cube', KINDS), {'instances': ['fixture:cube', RICH_CYL], 'handles': [0, 1, 0], 'matrices': [[.8, -.6, 0, k - 1.13, .6, .8, 0, .37 - .19 * k, 0, 0, 1.3, .41 + .23 * k * k, 0, 0, 0, 1] for k in range(3)]}
NEXT, MIRROR = placed(RICH_CYL, .8, .6, .53, .31, .47), {'instances': [RICH_CYL], 'handles': [0], 'matrices': [[-.8, .6, 0, .53, .6, .8, 0, .31, 0, 0, 1, .47, 0, 0, 0, 1]]}
def cut(op, solver, a, *b, **i):
    first = {'Mesh 1': a} if op == 'DIFFERENCE' else {}
    return result(G + 'MeshBoolean', {**first, 'Mesh 2': b if first else (a,) + b, **{k.replace('_', ' '): v for k, v in i.items()}}, {'operation': op, 'solver': solver}, store=[] if solver == 'FLOAT' else [('Intersecting Edges', 'BOOLEAN', 'EDGE')])
OPS = ('INTERSECT', 'UNION', 'DIFFERENCE')
cuts = lambda s: [cut(o, s, a, *b) for o in OPS for a, b in ((BLOCK, [NEXT]), (BLOCK, [MIRROR]), (BLOCK, [NEXT, placed('fixture:cube', .6, .8, -.9, -.3, .2)]), (BLOCK, [BLOCKS]), (coloured(BLOCK, 'a', 'b'), [placed(coloured(RICH_CYL, 'b', 'c'), .8, .6, .53, .31, .47), placed(coloured(BLOCK, 'd'), .6, .8, -.9, -.3, .2)]), (BLOCK, []), (CRV, []))]
# The order of edges that Float gives hangs on addresses in memory: Blender itself gives another one each time.
check('mesh boolean, float', G + 'MeshBoolean', cuts('FLOAT'), (1e-5, 1e-5), any_order=True)
check('mesh boolean, exact', G + 'MeshBoolean', cuts('EXACT') + [cut(o, 'EXACT', BLOCK, NEXT, BLOCKS, Self_Intersection=a, Hole_Tolerant=b) for o in OPS for a, b in ((True, False), (False, True))], (2e-6, 2e-6))

check('mesh boolean, manifold', G + 'MeshBoolean', cuts('MANIFOLD') + [cut('DIFFERENCE', 'MANIFOLD', BLOCK, 'fixture:plane')], (2e-6, 2e-6))

# --- scaling, normals and UV maps ------------------------------------------------------------------
grow = G + 'ScaleElements'
check('scale elements', grow, [result(grow, {'Geometry': g, 'Scale': Field('FLOAT', 3), 'Scale Mode': m, 'Selection': some(k, p), **i}, {'domain': d}, 'Geometry', menus=('Scale Mode',)) for d in ('FACE', 'EDGE') for m in ('Uniform', 'Single Axis') for g in (RICH, RICH_PARTS) for k, p, i in ((4, .15, {}), (5, .5, {'Center': Field('FLOAT_VECTOR', 6), 'Axis': Field('FLOAT_VECTOR', 7)}))] + [result(grow, {'Geometry': ALL, 'Scale': .5}, {'domain': 'FACE'}, 'Geometry')], (3e-6, 3e-6))
shade = G + 'SetMeshNormal'
sharp = lambda g, **i: result(shade, {'Mesh': g, **{k.replace('_', ' '): v for k, v in i.items()}}, {'mode': 'SHARPNESS', 'domain': 'POINT'})
def normal_seen(case):
    """Keeps the normals that come out too."""
    end = case['links'].pop()
    case['nodes'] += [node('normal', G + 'InputNormal'), node('keep', G + 'StoreNamedAttribute', {'data_type': 'FLOAT_VECTOR', 'domain': 'CORNER'}, {'Name': 'the normal'})]
    case['links'] += [end[:2] + ['keep', 'Geometry'], ['normal', 'Normal', 'keep', 'Value'], ['keep', 'Geometry'] + end[2:]]
    return case
check('set mesh normal', shade, [sharp(g, Edge_Sharpness=a, Face_Sharpness=b, Remove_Custom=c) for g in (RICH, SHARP_EDGE, SHARP_FACE) for a, b, c in ((some(3), some(4), True), (True, False, False), (False, True, True))]
    + [normal_seen(result(shade, {'Mesh': g, 'Custom Normal': n}, {'mode': 'FREE', 'domain': d})) for d in ('POINT', 'FACE', 'CORNER') for g, n in ((SUZ, Field('FLOAT_VECTOR', 5)), (CUBE, [0, 0, 1]))]
    + [normal_seen(result(shade, {'Mesh': g, 'Custom Normal': n}, {'mode': 'TANGENT_SPACE', 'domain': 'POINT'})) for g, n in ((SUZ, attribute('position', 'FLOAT_VECTOR')), (RICH_CYL, [0, 0, 1]), (CUBE, attribute('position', 'FLOAT_VECTOR')))], (1e-5, 1e-5))
SUZUV = 'fixture:suzanne_uv'
unfold = G + 'UVUnwrap'
seams = lambda p: some(12, p)
def uneven(seed):
    """A cube with moved corners. With this many seams the angles of a perfect cube have no one best answer: moving its corners by
    1e-7 changes all of Blender's own UVs. With these seeds they hold still when the corners move by 1e-5."""
    m, r = json.load(open('tools/parity/fixtures/cube_uv.json')), random.Random(100 + seed)
    m['positions'] = [round(x + r.uniform(-.25, .25), 4) for x in m['positions']]
    return C.shape('uneven_%d' % seed, m)
def uv_table(n, g, i, out, menus, count=80):
    return table(n, g, 'CORNER', [(out, 'FLOAT_VECTOR')], i, count=count, menus=menus)
UNEVEN = [uneven(k) for k in (1, 5, 6)]
check('uv unwrap', unfold, [uv_table(unfold, g, {'Method': m, 'Seam': s, **i}, 'UV', ('Method',)) for m in ('Angle Based', 'Conformal', 'Minimum Stretch') for g, s, i in (*((g, seams(.5), {}) for g in (UNEVEN if m == 'Angle Based' else (CUBE,))), ('fixture:cylinder', seams(.6), {'Margin': .02}), ('fixture:grid', False, {'Fill Holes': False}))] + [uv_table(unfold, SUZ, {'Method': 'Conformal', 'Seam': seams(.9), 'Selection': False}, 'UV', ('Method',))], (1e-5, 1e-5))
tight = G + 'UVPackIslands'
check('uv pack islands', tight, [uv_table(tight, g, {'UV': attribute('UVMap', 'FLOAT_VECTOR'), 'Method': m, **i}, 'UV', ('Method',)) for m in ('Bounding Box', 'Convex Hull', 'Exact Shape') for g, i in ((SUZUV, {}), (CUBE, {'Rotate': False, 'Margin': .05}), (SUZUV, {'Selection': some(5), 'Bottom Left': [1, 2], 'Top Right': [3, 3]}))], (1e-5, 1e-5))
lean = G + 'UVTangent'
check('uv tangent', lean, [table(lean, g, d, [('Tangent', 'FLOAT_VECTOR')], {'UV': attribute('UVMap', 'FLOAT_VECTOR'), 'Method': m}, count=300, menus=('Method',)) for m in ('Exact', 'Fast') for g in (SUZUV, CUBE) for d in ('CORNER', 'POINT')], (4e-6, 4e-6))

# --- bevel ----------------------------------------------------------------------------------------
bevel = G + 'MeshBevel'
BEVELED = [('Vertex Face', 'BOOLEAN', 'FACE'), ('Edge Face', 'BOOLEAN', 'FACE'), ('Outer Edge', 'BOOLEAN', 'EDGE'), ('Mid Edge', 'BOOLEAN', 'EDGE')]
WIDTHS = ('Start Left Offset', 'Start Right Offset', 'End Left Offset', 'End Right Offset')
cut = lambda mesh, by=.1, **more: result(bevel, {'Mesh': mesh, 'Affect Kind': 'Edges', **{n: by if not isinstance(by, tuple) else by[i] for i, n in enumerate(WIDTHS)}, **{k.replace('_', ' '): v for k, v in more.items()}}, store=BEVELED, menus=('Affect Kind',))
nip = lambda mesh, by=.1, **more: result(bevel, {'Mesh': mesh, 'Affect Kind': 'Vertices', 'Offset': by, **{k.replace('_', ' '): v for k, v in more.items()}}, store=BEVELED, menus=('Affect Kind',))
VARIED = tuple(Field('FLOAT', 20 + i, Min=0, Max=.12) for i in range(4))
BOX = 'fixture:cube'
PROFILE = C.shape('profile', {'curves': [1, 0, 0, .9, .5, 0, .6, .4, 0, .5, .9, 0, 0, 1, 0], 'offsets': [0, 5], 'attributes': {'curve_type': {'type': 'INT8', 'domain': 'curve', 'size': 1, 'data': [1]}}})
SHAPES = (.5, .25, 1, 0, .1, .7)
NEARLY = (1e-5, 1e-5)
check('bevel, cube', bevel, [cut(BOX, .3, Segments=n, Shape=x) for n in (1, 2, 3, 4, 5, 8) for x in SHAPES], NEARLY)
check('bevel, some edges', bevel, [cut(g, .05, Segments=n, Shape=x, Selection=some(seed, p)) for g in (CUBE, SUZ, CYL) for n, x in ((1, .5), (2, .5), (3, .7), (4, 1)) for seed, p in ((3, .3), (5, .6))], NEARLY)
check('bevel, all edges', bevel, [cut(g, .01, Segments=n) for g in (SUZ, SUZUV, CYL, FINS, PARTS, CONCAVE) for n in (1, 2, 3)], NEARLY)
check('bevel, widths of their own', bevel, [cut(g, VARIED, Segments=n, Selection=some(8, .5)) for g in (CUBE, CYL) for n in (1, 2, 5)] + [cut(CUBE, (.1, .3, 0, .2), Segments=n) for n in (1, 4)], NEARLY)
check('bevel, miters', bevel, [cut(g, .06, Segments=n, Miter=m, Spread=x, Selection=some(4, .5)) for g in (CUBE, SUZ, CONCAVE) for n in (1, 2, 3) for m, x in ((True, .05), (some(9), Field('FLOAT', 11, Min=0, Max=.1)))], NEARLY)
check('bevel, profile', bevel, [cut(CUBE, .3, Segments=n, Profile=PROFILE) for n in (1, 2, 4, 7)] + [cut(CUBE, .2, Segments=n, Profile=PROFILE, Selection=some(3, .5), Miter=True) for n in (3, 4)] + [nip(CUBE, .3, Segments=4, Profile=PROFILE)], NEARLY)
check('bevel, vertices', bevel, [nip(g, w, Segments=n, Shape=x, Selection=y) for g, w in ((CUBE, .3), (SUZ, .02), (FINS, .1), (PARTS, .1)) for n, x in ((1, .5), (2, .5), (3, .25), (4, .8)) for y in (True, some(6))] + [nip(CUBE, Field('FLOAT', 3, Min=0, Max=.4), Segments=3)], NEARLY)
check('bevel, attributes', bevel, [cut(g, .02, Segments=n, Selection=y) for g in (RICH, RICH_CYL) for n in (1, 2, 3) for y in (True, some(6, .3))] + [nip(g, .02, Segments=n, Selection=some(6)) for g in (RICH, RICH_CYL) for n in (1, 2, 3)], NEARLY)
check('bevel, nothing', bevel, [cut(CUBE, 0), cut(CUBE, .1, Selection=False), nip({'join': [CUBE, C.points('bevel_dots', 5)]}, .1)], NEARLY)

# --- node tools ----------------------------------------------------------------------------------
TOOL = './../geonodes_check/oracle.py:tool'
def tooled(geometry, mode, inputs=None):
    """What Face Set reads on every domain, as attributes. With inputs, after Set Face Set."""
    nodes, links, at = [node('get', G + 'ToolFaceSet')], [], ['Group Input', 'Geometry']
    if inputs is not None:
        plain = {}
        for k, v in inputs.items():
            if isinstance(v, Field):
                ns, ls, out = v.make('f%d' % len(nodes))
                nodes += ns; links += ls + [out + ['set', k]]
            else:
                plain[k] = v
        nodes.append(node('set', G + 'ToolSetFaceSet', {}, plain))
        links.append(at + ['set', 'Mesh'])
        at = ['set', 'Mesh']
    for d in ('POINT', 'EDGE', 'FACE', 'CORNER'):
        for socket, kind in (('Face Set', I), ('Exists', 'BOOLEAN')):
            name = '%s %s' % (socket, d)
            nodes.append(node(name, G + 'StoreNamedAttribute', {'data_type': kind, 'domain': d}, {'Name': name.lower()}))
            links += [at + [name, 'Geometry'], ['get', socket, name, 'Value']]
            at = [name, 'Geometry']
    ends = [['Geometry', KIND['GEOMETRY']]]
    return {'interface': {'in': ends, 'out': ends}, 'nodes': nodes, 'links': links + [at + ['Group Output', 'Geometry']], 'geometry': geometry, 'tool': {'mode': mode}, 'inputs': {}, 'props': {}}
SETS = marked('.sculpt_face_set', I, 'face', 5)
with open('pkg/geonodes_mesh/' + SETS[2:]) as f:
    m = json.load(f)
m['attributes']['.sculpt_face_set']['data'] = [x + 1 for x in m['attributes']['.sculpt_face_set']['data']]  # Sculpt mode gives faces of set 0 a new one.
C.shape('.sculpt_face_set', m)
MODES = ('OBJECT', 'EDIT', 'SCULPT')
check('face set', G + 'ToolFaceSet', [tooled(g, m) for g in (SETS, SUZ) for m in MODES], driver=TOOL)
check('set face set', G + 'ToolSetFaceSet', [tooled(g, m, i) for g in (SETS, SUZ) for m in MODES for i in ({'Face Set': 3}, {'Face Set': 0, 'Selection': some(4)}, {'Face Set': 7, 'Selection': some(5)}, {'Face Set': Field(I, 6, Min=-2, Max=9)}, {'Face Set': Field(I, 6, Min=-2, Max=9), 'Selection': some(7)})], driver=TOOL)

C.write()
