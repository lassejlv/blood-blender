# SPDX-License-Identifier: GPL-3.0-or-later
"""What the parity.py of geonodes_mesh and geonodes_curves share: short ways to write test trees.

A tree is a case of the driver `tree` of ../geonodes_check/oracle.py.
"""
import json
import os
import random

F, G = 'FunctionNode', 'GeometryNode'
TREE, NODE = './../geonodes_check/oracle.py:tree', './../geonodes_check/oracle.py:node'
KIND = {'FLOAT': 'NodeSocketFloat', 'INT': 'NodeSocketInt', 'BOOLEAN': 'NodeSocketBool', 'FLOAT_VECTOR': 'NodeSocketVector', 'FLOAT_COLOR': 'NodeSocketColor',
        'QUATERNION': 'NodeSocketRotation', 'FLOAT4X4': 'NodeSocketMatrix', 'FLOAT2': 'NodeSocketVector', 'STRING': 'NodeSocketString', 'GEOMETRY': 'NodeSocketGeometry'}
VALUES = ['FLOAT', 'INT', 'BOOLEAN', 'FLOAT_VECTOR', 'FLOAT_COLOR', 'QUATERNION', 'FLOAT4X4']


class Checks:
    """The checks of one package, and the shapes they use."""

    def __init__(self, folder, seed=5):
        self.folder, self.random, self.checks = folder, random.Random(seed), []
        os.makedirs(folder + '/shapes', exist_ok=True)

    def number(self, a=-3, b=3):
        return round(self.random.uniform(a, b), 4)

    def numbers(self, n, a=-3, b=3):
        return [self.number(a, b) for _ in range(n)]

    def ints(self, n, a, b):
        return [self.random.randint(a, b) for _ in range(n)]

    def vectors(self, n, a=-3, b=3):
        return [self.numbers(3, a, b) for _ in range(n)]

    def shape(self, name, spec):
        with open('%s/shapes/%s.json' % (self.folder, name), 'w') as f:
            json.dump(spec, f, separators=(',', ':'))
        return './shapes/%s.json' % name

    def points(self, name, n, size=3, **attributes):
        return self.shape(name, {'points': self.numbers(3 * n, -size, size), 'attributes': attributes})

    def curves(self, name, sizes, size=3, **attributes):
        offsets = [0]
        for k in sizes:
            offsets.append(offsets[-1] + k)
        return self.shape(name, {'curves': self.numbers(3 * offsets[-1], -size, size), 'offsets': offsets, 'attributes': attributes})

    def check(self, name, feature, cases, tolerance=(0, 0), driver=TREE, any_order=False, **more):
        self.checks.append({'name': name, 'driver': driver, 'feature': 'node.' + feature, 'tolerance': {'abs': tolerance[0], 'rel': tolerance[1], **({'any_order': True} if any_order else {})}, **more, 'cases': cases})

    def write(self):
        parts = []
        for c in self.checks:
            head = {k: v for k, v in c.items() if k != 'cases'}
            cases = ',\n'.join('   ' + json.dumps(x, separators=(',', ':')) for x in c['cases'])
            parts.append('  {' + json.dumps(head)[1:-1] + ', "cases": [\n' + cases + '\n  ]}')
        with open(self.folder + '/parity.json', 'w') as f:
            f.write('{\n "port": {"entry": "geonodes_check.main"},\n "checks": [\n' + ',\n'.join(parts) + '\n ]\n}\n')


def node(name, type, props=None, inputs=None):
    return {'name': name, 'type': type, 'props': props or {}, 'inputs': inputs or {}}


def noise(type, name, seed=0, **inputs):
    """A field with a different value for each element: nodes, links and where it comes out."""
    if type in ('FLOAT', 'INT', 'BOOLEAN', 'FLOAT_VECTOR'):
        return [node(name, F + 'RandomValue', {'data_type': type}, {'Seed': seed, **inputs})], [], [name, 'Value']
    if type in ('FLOAT_COLOR', 'FLOAT2'):
        return noise('FLOAT_VECTOR', name, seed, **inputs)
    if type == 'QUATERNION':
        ns, ls, o = noise('FLOAT_VECTOR', name + '0', seed)
        return ns + [node(name, F + 'EulerToRotation')], ls + [o + [name, 'Euler']], [name, 'Rotation']
    ns, ls, o = noise('QUATERNION', name + 'q', seed)
    ms, ks, p = noise('FLOAT_VECTOR', name + 'l', seed + 7)
    return ns + ms + [node(name, F + 'CombineTransform')], ls + ks + [o + [name, 'Rotation'], p + [name, 'Translation']], [name, 'Transform']


class Field:
    """An input that varies: `noise`, or the output of nodes that are given."""

    def __init__(self, type, seed=0, nodes=None, links=(), out=None, **inputs):
        self.type, self.seed, self.nodes, self.links, self.out, self.inputs = type, seed, nodes, links, out, inputs

    def make(self, name):
        return (self.nodes, list(self.links), self.out) if self.nodes else noise(self.type, name, self.seed, **self.inputs)


def attribute(name, type):
    return Field(type, nodes=[node('read ' + name, G + 'InputNamedAttribute', {'data_type': type}, {'Name': name})], out=['read ' + name, 'Attribute'])


def _core(type, props, inputs):
    """The node with its inputs: values, fields, or geometry, which is a path or a dict."""
    nodes, links, sides, given = [], [], [], {}
    plain = {}
    for k, v in inputs.items():
        if isinstance(v, Field):
            ns, ls, o = v.make('f%d' % len(nodes))
            nodes += [n for n in ns if n not in nodes]
            links += [l for l in ls if l not in links] + [o + ['n', k]]
        elif is_geometry(v) or isinstance(v, tuple):  # Several go to an input that takes many.
            for g in v if isinstance(v, tuple) else (v,):
                name = 'G%d' % len(sides)
                sides.append([name, KIND['GEOMETRY']])
                given[name] = g
                links.append(['Group Input', name, 'n', k])
        else:
            plain[k] = v
    return nodes + [node('n', type, props, plain)], links, sides, given


def is_geometry(v):
    return isinstance(v, dict) and 'data' not in v or isinstance(v, str) and (v.startswith('fixture:') or v.startswith('./'))


def result(type, inputs, props=None, out='Mesh', store=(), menus=()):
    """The geometry that comes out. `store` keeps outputs that are fields: (socket, type, domain)."""
    nodes, links, sides, given = _core(type, props, inputs)
    outs = [out] if isinstance(out, str) else out
    ends = {o: ['n', o] for o in outs}
    for i, (socket, kind, domain, *on) in enumerate(store):
        at = on[0] if on else outs[0]
        nodes.append(node('k%d' % i, G + 'StoreNamedAttribute', {'data_type': kind, 'domain': domain}, {'Name': 'out %s %s' % (socket.lower(), domain.lower())}))
        links += [ends[at] + ['k%d' % i, 'Geometry'], ['n', socket, 'k%d' % i, 'Value']]
        ends[at] = ['k%d' % i, 'Geometry']
    links += [ends[o] + ['Group Output', o] for o in outs]
    return {'interface': {'in': sides, 'out': [[o, KIND['GEOMETRY']] for o in outs]}, 'nodes': nodes, 'links': links, 'inputs': {**given, **{m: inputs[m] for m in menus if m in inputs}}, 'props': props or {}}


def table(type, geometry, domain, outs, inputs=None, props=None, count=48, menus=()):
    """Fields of the node on a domain of a geometry, one row for each element. `outs`: (socket, type)."""
    inputs = inputs or {}
    nodes, links, sides, given = _core(type, props, inputs)
    sides = sides + [['On', KIND['GEOMETRY']], ['At', KIND['INT']]]
    out = []
    for i, (socket, kind) in enumerate(outs):
        nodes.append(node('s%d' % i, G + 'SampleIndex', {'data_type': kind, 'domain': domain}))
        links += [['Group Input', 'On', 's%d' % i, 'Geometry'], ['n', socket, 's%d' % i, 'Value'], ['Group Input', 'At', 's%d' % i, 'Index'], ['s%d' % i, 'Value', 'Group Output', 'R%d' % i]]
        out.append(['R%d' % i, KIND[kind]])
    return {'interface': {'in': sides, 'out': out}, 'nodes': nodes, 'links': links, 'inputs': {**given, 'On': geometry, 'At': list(range(count)), **{m: inputs[m] for m in menus if m in inputs}}, 'props': props or {}}
