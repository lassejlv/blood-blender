# SPDX-License-Identifier: GPL-3.0-or-later
"""Tables for the procedural textures: some rows of random inputs for every choice of enums."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_ref import evaluate, np, save


def table(name, seed, combos, columns, build):
    """One row per case: the numbers of the combination, the inputs, then the outputs.

    `combos` lists (numbers, argument) pairs. `columns(rng, argument)` gives the inputs as
    {name: array}; `build(b, argument)` makes the node and returns its output sockets."""
    rng = np.random.default_rng(seed)
    rows = []
    for numbers, arg in combos:
        inputs, outputs = evaluate(columns(rng, arg), lambda b: build(b, arg))
        head = np.tile(np.array(numbers, np.float32), (len(inputs), 1))
        rows.append(np.concatenate([head, inputs, outputs], 1))
    save(name, np.concatenate(rows))


def pick(rng, n, usual, *edges):
    """`usual(n)` with every fourth value or so replaced by one of the edge cases."""
    v = np.asarray(usual(n), np.float32)
    at = rng.random(n) < 0.25
    v[at] = np.asarray(edges, np.float32)[rng.integers(0, len(edges), n)][at]
    return v


def points(rng, n, span, *edges):
    """Points in a box, some of them with components from the edge cases."""
    return pick(rng, n * 3, lambda k: rng.uniform(-span, span, k), *edges).reshape(n, 3)
