# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json of this package.

    python3 pkg/volumes/parity.py     from the root of the repository

A tolerance of (0, 0) means that every bit agrees.
"""
import json
import os

G = 'GeometryNode'
CHECKS = []
SUZ, CUBE, SPHERE, TORUS, PARTS, FINS = ('fixture:' + n for n in ('suzanne', 'cube', 'uv_sphere', 'torus', 'loose_parts', 'three_fins'))


def check(name, feature, cases, tolerance=(0, 0), sweep=None, **shared):
    c = {'name': name, 'driver': './../geonodes_check/oracle.py:node', 'feature': feature,
         'tolerance': {'abs': tolerance[0], 'rel': tolerance[1]}, 'cases': cases}
    if sweep:
        c['sweep'] = sweep
    if shared:
        c['case'] = shared
    CHECKS.append(c)


def tree_check(name, feature, cases, tolerance=(0, 0)):
    CHECKS.append({'name': name, 'driver': './../geonodes_check/oracle.py:tree', 'feature': feature, 'tolerance': {'abs': tolerance[0], 'rel': tolerance[1]}, 'cases': cases})


def node(kind, inputs=None, output=None, **props):
    """Another node as the maker of an input."""
    n = {'node': G + kind, 'inputs': inputs or {}, 'props': props}
    if output:
        n['output'] = output
    return n


def case(inputs, outputs=None, **props):
    c = {'inputs': inputs}
    if props:
        c['props'] = props
    if outputs:
        c['outputs'] = outputs
    return c


def sdf(mesh=SUZ, size=.1, band=3):
    return node('MeshToSDFGrid', {'Mesh': mesh, 'Voxel Size': size, 'Band Width': band})


def fog(mesh=SUZ, size=.1, width=.2, density=1.0):
    return node('MeshToDensityGrid', {'Mesh': mesh, 'Voxel Size': size, 'Gradient Width': width, 'Density': density})


def given(g):
    return g['inputs']


# --- from meshes -----------------------------------------------------------------------------------
check('mesh to sdf grid', 'node.' + G + 'MeshToSDFGrid', [case(given(sdf(*a))) for a in (
    (SUZ, .1), (SUZ, .05, 2), (SUZ, .2, 1), (SUZ, .07, 7), (CUBE, .13), (CUBE, .02, 4), (SPHERE, .08), (TORUS, .09, 5), (PARTS, .1), (FINS, .1))])
check('mesh to density grid', 'node.' + G + 'MeshToDensityGrid', [case(given(fog(*a))) for a in (
    (SUZ, .1), (SUZ, .04, .1, 3.0), (CUBE, .05, .5), (CUBE, .02, .1), (SPHERE, .1, 5), (TORUS, .1, .01), (PARTS, .1), (CUBE, .01, .05))])
amount = lambda mesh, n, **k: case({'Mesh': mesh, 'Resolution Mode': 'Amount', 'Voxel Amount': n, **k})
size = lambda mesh, n, **k: case({'Mesh': mesh, 'Resolution Mode': 'Size', 'Voxel Size': n, **k})
check('mesh to volume', 'node.' + G + 'MeshToVolume', [amount(SUZ, 64), amount(SUZ, 40, **{'Density': .3}), amount(CUBE, 33, **{'Interior Band Width': .6}), amount(SUZ, 0), size(SUZ, .1), size(TORUS, .06, **{'Density': 2})])

# --- values on grids ------------------------------------------------------------------------------
MATH = lambda grid, op='MULTIPLY', by=2.0: {'node': 'ShaderNodeMath', 'inputs': {'Value': grid, 'Value_001': by}, 'props': {'operation': op}}
POSITION = {'node': G + 'InputPosition', 'inputs': {}}
INDEX = lambda out: {'node': G + 'InputVoxelIndex', 'inputs': {}, 'output': out}
def to_grid(topology, value, kind='FLOAT', grid='FLOAT'):
    return {'node': G + 'FieldToGrid', 'props': {'data_type': grid, 'grid_items': [{'name': 'a', 'data_type': kind}]}, 'inputs': {'Topology': topology, 'Field_0': value}, 'output': 'Grid_0'}
# One grid of each type, with voxels and tiles.
KINDS = {'FLOAT': fog(CUBE, .06, .3), 'INT': to_grid(fog(CUBE, .06, .3), INDEX('Y'), 'INT'), 'BOOLEAN': to_grid(fog(CUBE, .06, .3), INDEX('Is Tile'), 'BOOLEAN'), 'VECTOR': to_grid(fog(CUBE, .06, .3), POSITION, 'VECTOR')}
STORED = {'FLOAT': 'FLOAT', 'INT': 'INT', 'BOOLEAN': 'BOOLEAN', 'VECTOR': 'VECTOR_FLOAT'}
def volume(**grids):
    at = None
    for name, (kind, grid) in grids.items():
        at = node('StoreNamedGrid', {**({'Volume': at} if at else {}), 'Name': name, 'Grid': grid}, data_type=STORED[kind])
    return at
ALL = volume(density=('FLOAT', KINDS['FLOAT']), c=('INT', KINDS['INT']), b=('BOOLEAN', KINDS['BOOLEAN']), a=('VECTOR', KINDS['VECTOR']))
TYPES = ('FLOAT', 'INT', 'BOOLEAN', 'VECTOR')

check('store named grid', 'node.' + G + 'StoreNamedGrid', [case({'Volume': ALL, 'Name': n, 'Grid': KINDS[t]}, data_type=STORED[t]) for t in TYPES for n in ('density', 'new')] + [case({'Name': 'alone', 'Grid': sdf()})])
check('get named grid', 'node.' + G + 'GetNamedGrid', [case({'Volume': ALL, 'Name': n, 'Remove': r}, data_type=t) for t in TYPES for n, r in (('density', True), ('a', False), ('b', True), ('c', False), ('none', True))])
check('get grid names', 'node.' + G + 'GetGridNames', [case({'Volume': ALL}), case({'Volume': SUZ}), case({'Volume': volume(x=('FLOAT', sdf()))})])
items = lambda *kinds: [{'name': 'g%d' % i, 'data_type': k} for i, k in enumerate(kinds)]
check('field to grid', 'node.' + G + 'FieldToGrid', [case({'Topology': KINDS[t], 'Field_0': POSITION, 'Field_1': MATH(POSITION, 'SINE'), 'Field_2': INDEX('Z'), 'Field_3': INDEX('Is Tile')}, data_type=t, grid_items=items('VECTOR', 'FLOAT', 'INT', 'BOOLEAN')) for t in TYPES]
    + [case({'Topology': sdf(), 'Field_0': 3.5}, data_type='FLOAT', grid_items=items('FLOAT'))])
OUTS = ('X', 'Y', 'Z', 'Is Tile', 'Extent X', 'Extent Y', 'Extent Z')
KINDS_OF = ['BOOLEAN' if o == 'Is Tile' else 'INT' for o in OUTS]
SOCKETS = {'INT': 'NodeSocketInt', 'BOOLEAN': 'NodeSocketBool'}
tree_check('voxel index', 'node.' + G + 'InputVoxelIndex', [{
    'interface': {'in': [['Mesh', 'NodeSocketGeometry']], 'out': [['Volume', 'NodeSocketGeometry']] + [[o, SOCKETS[k]] for o, k in zip(OUTS, KINDS_OF)]},
    'nodes': [{'name': 'fog', 'type': G + 'MeshToDensityGrid', 'inputs': {'Voxel Size': .06}}, {'name': 'index', 'type': G + 'InputVoxelIndex'},
              {'name': 'grids', 'type': G + 'FieldToGrid', 'props': {'grid_items': items(*KINDS_OF)}}]
             + [{'name': 's%d' % i, 'type': G + 'StoreNamedGrid', 'props': {'data_type': k}, 'inputs': {'Name': o}} for i, (o, k) in enumerate(zip(OUTS, KINDS_OF))],
    'links': [['Group Input', 'Mesh', 'fog', 'Mesh'], ['fog', 'Density Grid', 'grids', 'Topology']] + [['index', o, 'grids', 'Field_%d' % i] for i, o in enumerate(OUTS)]
             + [['grids', 'Grid_%d' % i, 's%d' % i, 'Grid'] for i in range(7)] + [['s%d' % i, 'Volume', 's%d' % (i + 1), 'Volume'] for i in range(6)] + [['s6', 'Volume', 'Group Output', 'Volume']]
             + [['index', o, 'Group Output', o] for o in OUTS],
    'inputs': {'Mesh': CUBE}}])
check('grid info', 'node.' + G + 'GridInfo', [case({'Grid': KINDS[t]}, data_type=t) for t in TYPES] + [case({'Grid': sdf()}), case({})])
def matrix(rows):
    # The sockets of Combine Matrix go down the columns.
    return {'node': 'FunctionNodeCombineMatrix', 'inputs': {'Column %d Row %d' % (c + 1, r + 1): rows[r * 4 + c] for c in range(4) for r in range(4)}}
MATRICES = ([2, 0, 0, 1, 0, 2, 0, -1, 0, 0, 2, 3, 0, 0, 0, 1], [1, .5, 0, 0, -.5, 1, 0, 0, 0, 0, .3, 0, 0, 0, 0, 1], [1, 0, 0, 0, 0, 2, 0, 0, 0, 0, 3, 0, 0, 0, 0, 1])
check('set grid transform', 'node.' + G + 'SetGridTransform', [case({'Grid': KINDS[t], 'Transform': matrix(m)}, data_type=t) for t in TYPES for m in MATRICES])
check('set grid background', 'node.' + G + 'SetGridBackground', [case({'Grid': KINDS[t], 'Background': x, 'Update Inactive': u}, data_type=t) for t, x in (('FLOAT', .5), ('INT', 7), ('BOOLEAN', True), ('VECTOR', [1, 2, 3])) for u in (False, True)] + [case({'Grid': sdf(), 'Background': 2})])

# --------------------------------------------------------------------------------------------------
if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, 'parity.json'), 'w') as f:
        f.write('{\n  "port": {"entry": "geonodes_check.main"},\n  "checks": [\n')
        f.write(',\n'.join('    ' + json.dumps(c) for c in CHECKS))
        f.write('\n  ]\n}\n')
