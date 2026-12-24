# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json and shapes/ of this package.

    python3 pkg/geonodes_curves/parity.py     from the root of the repository
"""
import math
import random
import sys
sys.path.insert(0, 'pkg/geonodes_mesh')
from cases import *

C = Checks('pkg/geonodes_curves', 11)
check = C.check
NEAR, SOFT = (1e-6, 2e-6), (4e-6, 4e-6)
I, V, B, R = 'INT', 'FLOAT_VECTOR', 'BOOLEAN', 'FLOAT'
some = lambda seed, p=.5: Field(B, seed, Probability=p)

# --- shapes ---------------------------------------------------------------------------------------
SIZES = [4, 5, 1, 3, 2, 7]
WIDTH = {R: 1, I: 1, B: 1, V: 3, 'FLOAT2': 2, 'FLOAT_COLOR': 4, 'INT8': 1, 'QUATERNION': 4, 'FLOAT4X4': 16}
rng = random.Random(28)
def turns(n):
    q = [[rng.gauss(0, 1) for _ in range(4)] for _ in range(n)]
    return [round(x / sum(y * y for y in r) ** .5, 6) for r in q for x in r]
def places(n):
    """Matrices with a rotation, a scale, some shear and a place. The rotations are far apart: Blender
    finds the angle between two of them with an arc cosine, which loses half of the digits near zero."""
    out = []
    for _ in range(n):
        s, r = [[0] * 3] * 3, [[0] * 3] * 3
        while math.dist([sum(s[0][k] * r[k][c] for k in range(3)) for c in range(2)], (0, 0)) < .5:  # Mixing goes over Euler angles, which are no good near a pole.
            w, x, y, z = turns(1)
            r = [[1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)], [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)], [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]]
            s = [[(1.5 if a == b else 0) + rng.uniform(-.4, .4) for a in range(3)] for b in range(3)]
        for a in range(3):
            out += [round(sum(s[a][k] * r[k][c] for k in range(3)), 4) for c in range(3)] + [0]
        out += [round(rng.uniform(-3, 3), 4) for _ in range(3)] + [1]
    return out
def shape(name, sizes, types, extra=(), cyclic=True, size=2):
    """Curves of these types with attributes of every kind on points and curves."""
    n, k, a = sum(sizes), len(sizes), {}
    def put(name, kind, domain, data):
        a[name] = {'type': kind, 'domain': domain, 'size': WIDTH[kind], 'data': data}
    count = lambda d: n if d == 'point' else k
    if any(types):  # Blender does not write down that all are Catmull-Rom curves.
        put('curve_type', 'INT8', 'curve', types)
    if cyclic:
        put('cyclic', B, 'curve', [i % 2 for i in range(k)])
        put('resolution', I, 'curve', C.ints(k, 1, 7))
        put('tilt', R, 'point', C.numbers(n, -2, 2))
        put('radius', R, 'point', C.numbers(n, .1, 1))
    if 2 in types:
        put('handle_type_left', 'INT8', 'point', C.ints(n, 0, 3)); put('handle_type_right', 'INT8', 'point', C.ints(n, 0, 3))
        put('handle_left', V, 'point', C.numbers(3 * n, -2, 2)); put('handle_right', V, 'point', C.numbers(3 * n, -2, 2))
    if 3 in types:
        put('nurbs_order', 'INT8', 'curve', C.ints(k, 2, 4)); put('knots_mode', 'INT8', 'curve', C.ints(k, 0, 3)); put('nurbs_weight', R, 'point', C.numbers(n, .2, 2))
    if 3 in types:  # Blender reads past the end of a single point in the two Bezier modes.
        a['knots_mode']['data'] = [0 if s == 1 else m for s, m in zip(sizes, a['knots_mode']['data'])]
    for d in ('point', 'curve'):
        for kind in extra:
            m = count(d) * WIDTH[kind]
            put('%s %s' % (d[0], kind.lower()), kind, d, turns(count(d)) if kind == 'QUATERNION' else places(count(d)) if kind == 'FLOAT4X4' else C.ints(m, 0, 1 if kind == B else 9) if kind in (I, B) else C.numbers(m, 0, 1))
    offsets = [0]
    for s in sizes:
        offsets.append(offsets[-1] + s)
    return C.shape(name, {'curves': C.numbers(3 * n, -size, size), 'offsets': offsets, 'attributes': a})
KINDS = (R, I, B, V, 'FLOAT2', 'FLOAT_COLOR', 'QUATERNION', 'FLOAT4X4')
CATMULL, POLY, BEZIER, NURBS = (shape(name, SIZES, [t] * 6, KINDS) for t, name in enumerate(('catmull', 'poly', 'bezier', 'nurbs')))
MIXED = shape('mixed', [4, 6, 5, 7, 3, 4, 5, 1], [0, 1, 2, 3, 0, 1, 2, 3], KINDS)
BARE = shape('bare', [4, 3], [0, 0], cyclic=False)
PENCIL = C.shape('pencil', {'layers': [{'name': n, 'strokes': C.numbers(3 * k), 'offsets': [0, 4, k], 'attributes': {}} for n, k in (('Lines', 9), ('Fills', 12))], 'attributes': {}})
PTS = C.points('points', 30, 1)
KINDS4 = (CATMULL, POLY, BEZIER, NURBS)
EACH = KINDS4 + (MIXED, BARE)
INSIDE = {'instances': [POLY, BEZIER], 'handles': [0, 1, 0], 'matrices': [[1, 0, 0, k, 0, 1, 0, 2, 0, 0, 2, 0, 0, 0, 0, 1] for k in range(3)]}
ALL = {'join': [MIXED, PTS, 'fixture:cube', INSIDE]}
# Blender crashes when it trims NURBS curves, or sweeps a profile along smooth ones, that have matrices on points.
PLAIN4 = [shape(name + '_no_matrix', SIZES, [t] * 6, KINDS[:-1]) for t, name in ((0, 'catmull'), (2, 'bezier'), (3, 'nurbs'))]
MIXED_ = shape('mixed_no_matrix', [4, 6, 5, 7, 3, 4, 5, 1], [0, 1, 2, 3, 0, 1, 2, 3], KINDS[:-1])
CALM = [(CATMULL, PLAIN4[0]), (BEZIER, PLAIN4[1]), (NURBS, PLAIN4[2]), (MIXED, MIXED_), (ALL, {'join': [MIXED_, PTS, 'fixture:cube', {**INSIDE, 'instances': [POLY, PLAIN4[1]]}]})]
calm = lambda g: next((b for a, b in CALM if a == g), g)

# --- fields ---------------------------------------------------------------------------------------
def read(n, outs, tolerance=(0, 0), inputs=None, props=None, shapes=EACH, domains=('POINT', 'CURVE'), more=(), **k):
    check(n, G + n, [table(G + n, g, d, outs, inputs, props, **k) for g in shapes + ('fixture:cube',) for d in domains] + list(more), tolerance)
at = G + 'CurveEndpointSelection'
check('endpoint selection', at, [table(at, g, d, [('Selection', B)], {'Start Size': a, 'End Size': b}) for g in (POLY, MIXED) for d, a, b in (('POINT', 1, 1), ('POINT', 2, 0), ('POINT', Field(I, 3, Min=-1, Max=3), Field(I, 4, Min=-1, Max=9)), ('CURVE', 1, 1))])
hold = G + 'CurveHandleTypeSelection'
check('handle type selection', hold, [table(hold, g, 'POINT', [('Selection', B)], {}, {'handle_type': t, 'mode': m}) for g in (BEZIER, MIXED, POLY) for t in ('FREE', 'AUTO', 'VECTOR', 'ALIGN') for m in (['LEFT', 'RIGHT'], ['LEFT'], ['RIGHT'])])
read('CurveOfPoint', [('Curve Index', I), ('Index in Curve', I)], more=[table(G + 'CurveOfPoint', MIXED, d, [('Curve Index', I), ('Index in Curve', I)], {'Point Index': Field(I, 2, Min=-3, Max=40)}) for d in ('POINT', 'CURVE')])
check('points of curve, on curves', G + 'PointsOfCurve', [table(G + 'PointsOfCurve', g, 'CURVE', [('Point Index', I), ('Total', I)], count=n) for g, n in zip(EACH, (6, 6, 6, 6, 8, 2))])  # Blender's list has one more, the end of the last curve.
read('PointsOfCurve', [('Point Index', I), ('Total', I)], domains=('POINT',), more=[table(G + 'PointsOfCurve', MIXED, d, [('Point Index', I), ('Total', I)], {'Curve Index': Field(I, 2, Min=-1, Max=9), 'Sort Index': s, 'Weights': w}) for d in ('POINT', 'CURVE') for s, w in ((2, 0), (Field(I, 4, Min=-9, Max=9), Field(R, 5)), (-1, Field(I, 6, Min=0, Max=1)))])
offs = [('Is Valid Offset', B), ('Point Index', I)]
check('offset point in curve', G + 'OffsetPointInCurve', [table(G + 'OffsetPointInCurve', g, d, offs, i) for g in (MIXED, POLY) for d, i in (('POINT', {'Offset': 1}), ('POINT', {'Offset': -3}), ('POINT', {'Point Index': Field(I, 2, Min=-3, Max=40), 'Offset': Field(I, 3, Min=-9, Max=9)}), ('CURVE', {'Offset': 1}))])
check('curve length', G + 'CurveLength', [{'inputs': {'Curve': g}} for g in EACH + (PTS, PENCIL, ALL)], SOFT, NODE)
read('SplineLength', [('Length', R), ('Point Count', I)], SOFT)
read('SplineParameter', [('Factor', R), ('Length', R), ('Index', I)], SOFT)
read('InputTangent', [('Tangent', V)], SOFT)
read('InputCurveHandlePositions', [('Left', V), ('Right', V)], NEAR, more=[table(G + 'InputCurveHandlePositions', g, d, [('Left', V), ('Right', V)], {'Relative': r}) for g in (BEZIER, MIXED, POLY) for d, r in (('POINT', True), ('POINT', some(3)), ('CURVE', True))])  # On curves Blender reads a varying "Relative" from memory that nobody wrote.
read('InputCurveTilt', [('Tilt', R)])
read('InputSplineCyclic', [('Cyclic', B)])
read('InputSplineResolution', [('Resolution', I)])
read('NURBSOrder', [('Order', I)])
read('NURBSWeight', [('Weight', R)])

# --- setters --------------------------------------------------------------------------------------
def edit(n, cases, tolerance=NEAR, geo='Curve', out=None, props=None, menus=()):
    check(n, G + n, [result(G + n, {geo: g, **i}, p or props, out or geo, menus=menus) for g, i, p in [(c + (None,))[:3] for c in cases]], tolerance)
def write(n, socket, field, value, geo='Curve', shapes=(MIXED, BARE, POLY, PENCIL, ALL)):
    edit(n, [(g, {socket: v, 'Selection': s}) for g in shapes for v, s in ((field, True), (field, some(5)), (value, True), (value, some(6)), (value, False))], geo=geo)
write('SetCurveRadius', 'Radius', Field(R, 3, Min=-1, Max=2), .3)
write('SetCurveTilt', 'Tilt', Field(R, 3, Min=-1, Max=2), .3)
write('SetSplineCyclic', 'Cyclic', some(3), True, 'Geometry')
write('SetSplineResolution', 'Resolution', Field(I, 3, Min=-2, Max=9), 5, 'Geometry')
write('SetNURBSOrder', 'Order', Field(I, 3, Min=-2, Max=300), 5, 'Curves', (NURBS, MIXED, POLY, PENCIL, ALL))
write('SetNURBSWeight', 'Weight', Field(R, 3, Min=-1, Max=2), .3, 'Curves', (NURBS, MIXED, POLY, PENCIL, ALL))
write('SetPointRadius', 'Radius', Field(R, 3, Min=-1, Max=2), .3, 'Points', (PTS, POLY, ALL))
edit('SetCurveNormal', [(g, {'Mode': m, 'Selection': s, **({'Normal': Field(V, 4)} if m == 'Free' else {})}) for g in (MIXED, BARE, PENCIL, ALL) for m in ('Minimum Twist', 'Z Up', 'Free') for s in (True, some(5))] + [(POLY, {'Mode': 'Free'})], menus=('Mode',))
SIDES = (['LEFT', 'RIGHT'], ['LEFT'], ['RIGHT'], [])
edit('CurveSetHandles', [(g, {'Selection': s}, {'handle_type': t, 'mode': m}) for g in (BEZIER, MIXED) for t in ('FREE', 'AUTO', 'VECTOR', 'ALIGN') for m, s in zip(SIDES, (True, some(4), some(5), True))] + [(g, {}, {'handle_type': 'VECTOR', 'mode': ['LEFT']}) for g in (POLY, ALL)], SOFT)
edit('SetCurveHandlePositions', [(g, i, {'mode': m}) for g in (BEZIER, MIXED, ALL, POLY) for m in ('LEFT', 'RIGHT') for i in ({'Position': Field(V, 3), 'Selection': some(4)}, {'Offset': Field(V, 5)}, {'Position': [1, 2, 3], 'Offset': [0, 0, 1]})], SOFT)
def without(case, *names):
    """Takes away attributes of the result that Blender makes and does not fill."""
    end = case['links'].pop()
    for i, name in enumerate(names):
        case['nodes'].append(node('drop%d' % i, G + 'RemoveAttribute', {}, {'Name': name}))
        case['links'].append(end[:2] + ['drop%d' % i, 'Geometry'])
        end[:2] = ['drop%d' % i, 'Geometry']
    case['links'].append(end)
    return case
STALE = {'BEZIER': ('nurbs_weight',), 'NURBS': ('handle_left', 'handle_right', 'handle_type_left', 'handle_type_right')}
check('spline type', G + 'CurveSplineType', [without(result(G + 'CurveSplineType', {'Curve': g, 'Selection': s}, {'spline_type': t}, 'Curve'), *STALE.get(t, ())) for g in EACH + (ALL,) for t in ('CATMULL_ROM', 'POLY', 'BEZIER', 'NURBS') for s in (True, some(5))], SOFT)

# --- primitives -----------------------------------------------------------------------------------
def make(n, cases, props=None, store=(), tolerance=SOFT):
    return [result(G + n, {k.replace('_', ' '): v for k, v in i.items()}, props, 'Curve', store) for i in cases]
P3 = [('Point 1', 'Point 2', 'Point 3'), ('Start', 'Middle', 'End')]
three = lambda names, *points: {a.replace(' ', '_'): p for a, p in zip(names, points)}
ROWS = [([1, 2, 3], [-1, 0, .5], [.3, -2, 1]), ([0, 0, 0], [1, 0, 0], [2, 0, 0]), ([0, 0, 0], [0, 0, 0], [2, 0, 0]), ([-1, 0, 0], [0, 2, 0], [1, 0, 0]), ([1, 0, 0], [0, -2, 0], [-1, 0, 0])]
def values(n, cases, outs, props):
    """Outputs that are single values."""
    return [{'inputs': {k.replace('_', ' '): v for k, v in i.items()}, 'props': props, 'outputs': outs} for i in cases]
check('curve circle', G + 'CurvePrimitiveCircle', make('CurvePrimitiveCircle', [dict(Resolution=n, Radius=r) for n, r in ((32, 1), (2, .4), (7, -2))], {'mode': 'RADIUS'}) + make('CurvePrimitiveCircle', [dict(Resolution=9, **three(P3[0], *r)) for r in ROWS], {'mode': 'POINTS'}), SOFT)
check('curve circle, center', G + 'CurvePrimitiveCircle', values('CurvePrimitiveCircle', [dict(Resolution=9, **three(P3[0], *r)) for r in ROWS], ['Center'], {'mode': 'POINTS'}), SOFT, NODE)
WAYS = [dict(Connect_Center=a, Invert_Arc=b) for a in (True, False) for b in (True, False)]
check('arc', G + 'CurveArc', make('CurveArc', [dict(Resolution=n, Radius=r, Start_Angle=a, Sweep_Angle=s, **w) for n, r, a, s in ((16, 1, 0, 5.4), (1, .4, 1, -2)) for w in WAYS], {'mode': 'RADIUS'}) + make('CurveArc', [dict(Resolution=n, Offset_Angle=.3 * k, **three(P3[1], *r), **WAYS[k % 4]) for k, r in enumerate(ROWS * 2) for n in (9, 2)], {'mode': 'POINTS'}), SOFT)
check('arc, values', G + 'CurveArc', values('CurveArc', [dict(Resolution=9, **three(P3[1], *r)) for r in ROWS], ['Center', 'Normal', 'Radius'], {'mode': 'POINTS'}), SOFT, NODE)
check('curve line', G + 'CurvePrimitiveLine', make('CurvePrimitiveLine', [dict(Start=[1, 2, 3], End=[-1, .5, 0])], {'mode': 'POINTS'}) + make('CurvePrimitiveLine', [dict(Start=[1, 2, 3], Direction=d, Length=l) for d, l in (([1, 2, 0], 3), ([0, 0, 0], 1), ([0, 0, 1], -2))], {'mode': 'DIRECTION'}), SOFT)
SPANS = {'RECTANGLE': dict(Width=2.5, Height=-1), 'PARALLELOGRAM': dict(Width=2, Height=1, Offset=.7), 'TRAPEZOID': dict(Bottom_Width=3, Top_Width=1, Offset=-.4, Height=2), 'KITE': dict(Width=2, Bottom_Height=3, Top_Height=-1), 'POINTS': dict(Point_1=[1, 2, 3], Point_2=[0, 1, 0], Point_3=[-1, -1, 2], Point_4=[2, 0, 0])}
check('quadrilateral', G + 'CurvePrimitiveQuadrilateral', [c for m, i in SPANS.items() for c in make('CurvePrimitiveQuadrilateral', [i, {}], {'mode': m})], SOFT)
check('quadratic bezier', G + 'CurveQuadraticBezier', make('CurveQuadraticBezier', [dict(Resolution=n, **three(P3[1], *r)) for n, r in ((16, ROWS[0]), (1, ROWS[3]), (5, ROWS[1]))]), SOFT)
check('bezier segment', G + 'CurvePrimitiveBezierSegment', [c for m in ('POSITION', 'OFFSET') for c in make('CurvePrimitiveBezierSegment', [dict(Resolution=n, Start=[1, 2, 3], Start_Handle=[0, 1, .5], End_Handle=[-.5, .2, 0], End=[-2, 0, 1]) for n in (12, 0)], {'mode': m})], SOFT)
check('spiral', G + 'CurveSpiral', make('CurveSpiral', [dict(Resolution=n, Rotations=t, Start_Radius=a, End_Radius=b, Height=h, Reverse=r) for n, t, a, b, h, r in ((32, 2, 1, 2, 2, False), (5, .7, -1, 0, -3, True), (0, 3.5, 1, 1, 0, False), (8, 0, 1, 2, 1, False))]), SOFT)
check('star', G + 'CurveStar', make('CurveStar', [dict(Points=n, Inner_Radius=a, Outer_Radius=b, Twist=t) for n, a, b, t in ((8, 1, 2, 0), (1, .3, 1, .4), (5, -1, 2, -3))], store=[('Outer Points', B, 'POINT')]), SOFT)

# --- edits ----------------------------------------------------------------------------------------
SHAPES = EACH + (PENCIL, ALL)
LONG = Field(R, 3, Min=-.1, Max=1)
def many(n, inputs, props=None, shapes=SHAPES, tolerance=SOFT, menus=(), drop=(), geo='Curve', out=None):
    check(n, G + n, [without(result(G + n, {geo: g, **i}, p, out or geo, menus=menus), *drop) for p in (props or [None]) for i in (inputs(p) if callable(inputs) else inputs) for g in shapes], tolerance)
many('ReverseCurve', [{}, {'Selection': some(5)}])
many('SubdivideCurve', [{}, {'Cuts': 3}, {'Cuts': 0}, {'Cuts': Field(I, 4, Min=-1, Max=4)}])
many('ResampleCurve', [{'Mode': 'Count', 'Count': 7}, {'Mode': 'Count', 'Count': Field(I, 4, Min=-1, Max=9), 'Selection': some(5)}, {'Mode': 'Length', 'Length': .4}, {'Mode': 'Length', 'Length': Field(R, 4, Min=.1, Max=5), 'Selection': some(5)}, {'Mode': 'Evaluated'}, {'Mode': 'Evaluated', 'Selection': some(5)}], [{'keep_last_segment': True}, {'keep_last_segment': False}], menus=('Mode',))
many('TrimCurve', lambda p: [{'Start' + s: a, 'End' + s: b, 'Selection': c} for s in ['' if p['mode'] == 'FACTOR' else '_001'] for a, b, c in ((.2, .7, True), (Field(R, 3, Min=-.1, Max=1), Field(R, 4, Min=0, Max=1.2), some(5)), (.8, .3, True), (.5, .5, True))], [{'mode': 'FACTOR'}, {'mode': 'LENGTH'}], shapes=tuple(g if g in (CATMULL, BEZIER) else calm(g) for g in SHAPES))
many('FilletCurve', [{'Mode': m, 'Radius': r, 'Limit Radius': l, **({'Count': c} if m == 'Poly' else {})} for m in ('Bézier', 'Poly') for r, l, c in ((.25, False, 1), (Field(R, 3, Min=0, Max=1), True, Field(I, 4, Min=0, Max=5)), (.6, True, 3))], menus=('Mode',))

# --- to something else ----------------------------------------------------------------------------
RING, BAR = shape('ring', [5], [1], (R, V)), C.shape('bar', {'curves': [-.1, 0, 0, .1, .05, 0], 'offsets': [0, 2], 'attributes': {'curve_type': {'type': 'INT8', 'domain': 'curve', 'size': 1, 'data': [1]}}})
LOOP = C.shape('loop', {'curves': [.1, 0, 0, 0, .12, 0, -.1, 0, 0, 0, -.1, 0], 'offsets': [0, 4], 'attributes': {'curve_type': {'type': 'INT8', 'domain': 'curve', 'size': 1, 'data': [2]}, 'cyclic': {'type': B, 'domain': 'curve', 'size': 1, 'data': [1]},
    'q vector': {'type': V, 'domain': 'point', 'size': 3, 'data': C.numbers(12)}, 'handle_type_left': {'type': 'INT8', 'domain': 'point', 'size': 1, 'data': [1, 1, 2, 1]}, 'handle_type_right': {'type': 'INT8', 'domain': 'point', 'size': 1, 'data': [1, 2, 2, 1]},
    'handle_left': {'type': V, 'domain': 'point', 'size': 3, 'data': C.numbers(12, -.1, .1)}, 'handle_right': {'type': V, 'domain': 'point', 'size': 3, 'data': C.numbers(12, -.1, .1)}}})
check('curve to mesh', G + 'CurveToMesh', [result(G + 'CurveToMesh', {'Curve': calm(g) if i else g, **i}) for g in SHAPES + (PTS,) for i in ({}, {'Profile Curve': LOOP, 'Fill Caps': True, 'Scale': Field(R, 4, Min=.1, Max=2)}, {'Profile Curve': BAR, 'Fill Caps': True}, {'Profile Curve': LOOP, 'Miter Scale': True}, {'Profile Curve': MIXED_, 'Scale': .1, 'Miter Scale': True, 'Miter Scale Limit': 1})], (6e-6, 6e-6))
frame = [('Tangent', V, 'POINT'), ('Normal', V, 'POINT'), ('Rotation', 'QUATERNION', 'POINT')]
check('curve to points', G + 'CurveToPoints', [result(G + 'CurveToPoints', {'Curve': g, **i}, {'mode': m}, 'Points', frame if g != ALL else ()) for g in EACH + (ALL, PENCIL) for m, i in (('EVALUATED', {}), ('COUNT', {'Count': 7}), ('COUNT', {'Count': Field(I, 4, Min=-1, Max=9)}), ('LENGTH', {'Length': .4}), ('LENGTH', {'Length': Field(R, 4, Min=.1, Max=5)}))], (6e-6, 6e-6))
check('fill curve', G + 'FillCurve', [result(G + 'FillCurve', {'Curve': g, 'Mode': m, 'Fill Rule': r, 'Group ID': i}, menus=('Mode', 'Fill Rule')) for g in SHAPES + (LOOP,) for m in ('Triangles', 'N-gons') for r in ('Even-Odd', 'Non-Zero') for i in (0, Field(I, 3, Min=0, Max=2))], SOFT)

# --- from something else --------------------------------------------------------------------------
RICH, FINS, PARTS = ('./../geonodes_mesh/shapes/rich_%s.json' % n for n in ('suzanne', 'three_fins', 'loose_parts'))
check('mesh to curve', G + 'MeshToCurve', [result(G + 'MeshToCurve', {'Mesh': g, 'Selection': s}, {'mode': m}, 'Curve') for m in ('EDGES', 'FACES') for g in (RICH, FINS, PARTS, 'fixture:grid', {'join': ['fixture:cube', PTS, INSIDE]}, PTS) for s in (True, some(5), some(6, .1), False)], NEAR)
DOTS = C.points('dots', 40, 1, radius={'type': R, 'domain': 'point', 'data': C.numbers(40, 0, 1)}, a={'type': V, 'domain': 'point', 'size': 3, 'data': C.numbers(120)}, b={'type': B, 'domain': 'point', 'data': C.ints(40, 0, 1)})
check('points to curves', G + 'PointsToCurves', [result(G + 'PointsToCurves', {'Points': g, 'Curve Group ID': a, 'Weight': w}, None, 'Curves') for g in (DOTS, PTS, POLY, ALL) for a, w in ((0, 0), (3, Field(R, 4)), (Field(I, 5, Min=-3, Max=4), 0), (Field(I, 5, Min=-3, Max=4), Field(R, 4)), (Field(I, 5, Min=-30000, Max=40000), Field(I, 4, Min=0, Max=3)))], NEAR)
make_lists = lambda n, m, start=0, step=3: {'interface': {'in': [], 'out': [['Curves', KIND['GEOMETRY']]]}, 'inputs': {}, 'props': {}, 'nodes': [
    node('i', 'GeometryNodeInputIndex'), node('v', F + 'RandomValue', {'data_type': V}), node('m', 'ShaderNodeMath', {'operation': 'MULTIPLY_ADD'}, {'Value_001': step, 'Value_002': start}),
    node('p', G + 'FieldToList', {'list_items': [{'name': 'a', 'socket_type': 'VECTOR'}]}, {'Count': n}), node('o', G + 'FieldToList', {'list_items': [{'name': 'b', 'socket_type': 'INT'}]}, {'Count': m}), node('c', G + 'ConstructCurves')],
    'links': [['v', 'Value', 'p', 'a'], ['i', 'Index', 'm', 'Value'], ['m', 'Value', 'o', 'b'], ['p', 'a', 'c', 'Positions'], ['o', 'b', 'c', 'Curve Offsets'], ['c', 'Curves', 'Group Output', 'Curves']]}
check('construct curves', G + 'ConstructCurves', [make_lists(12, 5), make_lists(2, 2, 0, 2), make_lists(7, 8, 0, 1)], NEAR)  # What is wrong with other lists is an error, which the port refuses to answer.

STRANDS = shape('strands', [4, 5, 3, 6], [1] * 4, KINDS)
SEEDS = C.points('seeds', 25, 1, **{'s float': {'type': R, 'domain': 'point', 'data': C.numbers(25)}, 's int': {'type': I, 'domain': 'point', 'data': C.ints(25, 0, 9)}})
UPS = {'Guide Up': Field(V, 3), 'Point Up': Field(V, 4)}
GROUPS = {'Guide Group ID': Field(I, 5, Min=0, Max=2), 'Point Group ID': Field(I, 6, Min=0, Max=3)}
check('interpolate curves', G + 'InterpolateCurves', [result(G + 'InterpolateCurves', {'Guide Curves': g, 'Points': p, **i}, None, 'Curves', s) for g in (STRANDS, POLY, CATMULL, BEZIER, MIXED) for p in (SEEDS, 'fixture:cube')
    for i, s in (({}, ()), ({'Max Neighbors': 1}, ()), ({'Max Neighbors': 2, **UPS}, ()), (GROUPS, ()), ({'Max Neighbors': 9, **GROUPS, **UPS}, [('Closest Index', I, 'CURVE'), ('Closest Weight', R, 'CURVE')]))], SOFT)
check('curves to grease pencil', G + 'CurvesToGreasePencil', [result(G + 'CurvesToGreasePencil', {'Curves': g, **i}, None, 'Grease Pencil') for g in (POLY, MIXED, INSIDE, ALL, BARE) for i in ({}, {'Instances as Layers': False}, {'Selection': some(5)}, {'Selection': some(5), 'Instances as Layers': False}) if g != BARE or len(i) < 2], NEAR)  # Nothing is left of BARE, which cannot be read back.

# --- on a surface ---------------------------------------------------------------------------------
SIDE = 7
sheet = [(i, j) for j in range(SIDE) for i in range(SIDE)]
grid = [k for j in range(SIDE - 1) for i in range(SIDE - 1) for k in (j * SIDE + i, j * SIDE + i + 1, (j + 1) * SIDE + i + 1, (j + 1) * SIDE + i)]
sides = [tuple(sorted((grid[f * 4 + k], grid[f * 4 + (k + 1) % 4]))) for f in range(len(grid) // 4) for k in range(4)]
edges = sorted(set(sides))
flat = [x for i, j in sheet for x in (i / 3 - 1, j / 3 - 1, round(.3 * math.sin(i) + .1 * j, 6))]
SKIN = C.shape('skin', {'positions': flat, 'edges': [v for e in edges for v in e], 'face_offsets': list(range(0, len(grid) + 1, 4)), 'corner_verts': grid, 'corner_edges': [edges.index(e) for e in sides], 'attributes': {
    'map': {'type': 'FLOAT2', 'domain': 'corner', 'size': 2, 'data': [x for v in grid for x in (round(sheet[v][0] / SIDE + .05, 6), round(sheet[v][1] / SIDE + .03 * math.sin(sheet[v][0]), 6))]},
    'rest_position': {'type': V, 'domain': 'point', 'size': 3, 'data': flat}}})
HAIR = C.shape('hair', {'curves': C.numbers(120, -1, 1), 'offsets': list(range(0, 41, 4)), 'attributes': {'surface_uv_coordinate': {'type': 'FLOAT2', 'domain': 'curve', 'size': 2, 'data': [round(rng.uniform(.1, .8), 6) for _ in range(18)] + [2, 2]}}})  # The last curve is attached nowhere.
def grown(modifiers, hair={}, skin={}):
    return {'interface': {'in': [['Curves', KIND['GEOMETRY']]], 'out': [['Curves', KIND['GEOMETRY']]]}, 'nodes': [node('n', G + 'DeformCurvesOnSurface')], 'links': [['Group Input', 'Curves', 'n', 'Curves'], ['n', 'Curves', 'Group Output', 'Curves']], 'on': 'hair',
        'scene': {'objects': {'skin': {'geometry': SKIN, 'props': skin, 'modifiers': modifiers}, 'hair': {'geometry': HAIR, 'props': hair, 'data': {'surface': {'data': 'OBJECT', 'name': 'skin'}, 'surface_uv_map': 'map'}}}}}
CAST = {'type': 'CAST', 'props': {'factor': .7}}
TWIST = {'type': 'SIMPLE_DEFORM', 'props': {'deform_method': 'TWIST', 'angle': 1.2, 'deform_axis': 'Z'}}
SPOT = {'location': [1, -.5, .3], 'rotation_euler': [.3, 1, -.4], 'scale': [1, 2, .7]}
check('deform curves on surface', G + 'DeformCurvesOnSurface', [grown(*x) for x in (([],), ([CAST],), ([TWIST],), ([TWIST, CAST], SPOT), ([CAST], {}, SPOT), ([TWIST, {'type': 'TRIANGULATE'}], SPOT, {'location': [0, 0, 1]}))], SOFT, './../geonodes_check/oracle.py:modifier')

# --- text -----------------------------------------------------------------------------------------
def font(name, file):
    with open('pkg/curves/fixtures/fonts/' + file, 'rb') as f:
        return {'data': 'FONT', 'name': C.shape(name, {'font': list(f.read())})}
PLAIN, BOLD = font('plain_font', 'plain.ttf'), font('bold_font', 'bold.ttf')
TEXT = 'Two words,\nand a third line'
text = lambda extra, store=(): result(G + 'StringToCurves', {'String': TEXT, 'Font': PLAIN, **extra}, None, 'Curve Instances', store, ('Align X', 'Align Y', 'Pivot Point', 'Overflow'))
BOX = {'Text Box Width': 3, 'Text Box Height': 1.6}
check('string to curves', G + 'StringToCurves', [text(e) for e in [{}, {'Font': BOLD, 'Size': .4}, {'String': '  '}, {'String': 'a\n\nb a'}, {'Character Spacing': 1.5, 'Word Spacing': 2, 'Line Spacing': .7}]
    + [{'Align X': a, 'Text Box Width': w} for a in ('Left', 'Center', 'Right', 'Justify', 'Flush') for w in (0, 4)] + [{'Align Y': a, **b} for a in ('Top', 'Top Baseline', 'Middle', 'Bottom Baseline', 'Bottom') for b in ({}, BOX)]
    + [{'Overflow': o, **b} for o in ('Overflow', 'Scale To Fit', 'Truncate') for b in (BOX, {'Text Box Width': 2, 'Text Box Height': .5})]]
    + [text({'Pivot Point': p}, [('Line', I, 'INSTANCE'), ('Word', I, 'INSTANCE'), ('Pivot Point', V, 'INSTANCE')]) for p in ('Midpoint', 'Top Left', 'Top Center', 'Top Right', 'Bottom Left', 'Bottom Center', 'Bottom Right')], SOFT)
def rest(extra):
    case = text({'String': TEXT.replace('\n', ' '), **extra})  # The oracle cannot read a new line back.
    case['interface']['out'] = [['Remainder', KIND['STRING']]]
    case['links'][-1] = ['n', 'Remainder', 'Group Output', 'Remainder']
    return case
check('string to curves, remainder', G + 'StringToCurves', [rest({'Overflow': o, 'Text Box Width': w, 'Text Box Height': h}) for o in ('Truncate',) for w, h in ((3, 1.6), (2, .5), (9, 9))])  # Blender crashes when only the remainder is asked for and nothing is cut off by the mode.
used = text({})
used['nodes'][-1]['inputs'].pop('Font')
used['nodes'].append(node('font', G + 'InputFont', {'font': BOLD}))
used['links'].append(['font', 'Font', 'n', 'Font'])
check('font', G + 'InputFont', [used], SOFT)

# --- sampling -------------------------------------------------------------------------------------
take = G + 'SampleCurve'
def sample(g, i, mode, t, whole=False):
    return table(take, 'fixture:suzanne', 'POINT', [('Value', t), ('Position', V), ('Tangent', V), ('Normal', V)], {'Curves': g, 'Value': Field(t, 9), **i}, {'mode': mode, 'data_type': t, 'use_all_curves': whole}, count=60)
FAR = Field(R, 3, Min=-.1, Max=1.1)
check('sample curve', take, [sample(g, {n: f, 'Curve Index': k}, m, V) for g in EACH + (LOOP,) for m, n, f in (('FACTOR', 'Factor', FAR), ('LENGTH', 'Length', Field(R, 3, Min=-.1, Max=6))) for k in (0, Field(I, 4, Min=-1, Max=8))]
    + [sample(g, {n: f}, m, V, True) for g in EACH + (LOOP,) for m, n, f in (('FACTOR', 'Factor', FAR), ('LENGTH', 'Length', Field(R, 3, Min=-.1, Max=20)))]
    + [sample(MIXED, {'Factor': FAR, 'Curve Index': 3}, 'FACTOR', t) for t in (R, I, B, 'FLOAT_COLOR', 'QUATERNION', 'FLOAT4X4')] + [sample(PTS, {'Factor': .5}, 'FACTOR', V)], (6e-6, 6e-6))

C.write()
