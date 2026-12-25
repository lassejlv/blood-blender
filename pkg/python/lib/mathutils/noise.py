# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/mathutils/mathutils_noise.cc.
"""The Blender noise module"""
from _blood import call

from ._base import parse
from ._vector import make as vector, normal

BASES = {"BLENDER": 0, "PERLIN_ORIGINAL": 1, "PERLIN_NEW": 2, "VORONOI_F1": 3, "VORONOI_F2": 4, "VORONOI_F3": 5,
         "VORONOI_F4": 6, "VORONOI_F2F1": 7, "VORONOI_CRACKLE": 8, "CELLNOISE": 14}
METRICS = {"DISTANCE": 0, "DISTANCE_SQUARED": 1, "MANHATTAN": 2, "CHEBYCHEV": 3, "MINKOVSKY": 6, "MINKOVSKY_HALF": 4,
           "MINKOVSKY_FOUR": 5}


def compute(name, *args):
    return list(memoryview(call("noise." + name, *args)).cast("f"))


def choice(table, value, name):
    if value not in table:
        raise ValueError("%s: '%s' not found in (%s)" % (name, value, list(table)))
    return table[value]


def basis(name, position, noise_basis, *more):
    return compute(name, parse(position, 3, 3, "%s: invalid 'position' arg" % name), choice(BASES, noise_basis, name), more)


def seed_set(seed, /):
    if not hasattr(seed, "__index__"):
        raise TypeError("'%s' object cannot be interpreted as an integer" % type(seed).__name__)
    if seed == 0:
        from time import time
        seed = int(time())
    call("noise.seed", seed)


seed_set(0)


def random():
    return compute("random", 1)[0]


def _signed(n):
    return [2.0 * x - 1.0 for x in reversed(compute("random", n))]


def random_unit_vector(*, size=3):
    if not 2 <= size <= 4:
        raise ValueError("Vector(): invalid size")
    from ._base import single
    while True:
        v = single(_signed(size))
        n = sum(x * x for x in v) ** 0.5
        if n != 0.0 and n <= 1.0:
            return vector(normal(v))


def random_vector(*, size=3):
    if size < 2:
        raise ValueError("Vector(): invalid size")
    from ._base import single
    return vector(single(_signed(size)))


def noise(position, /, *, noise_basis="PERLIN_ORIGINAL"):
    return basis("noise", position, noise_basis)[0]


def noise_vector(position, /, *, noise_basis="PERLIN_ORIGINAL"):
    return vector(basis("noise_vector", position, noise_basis))


def turbulence(position, octaves, hard, /, *, noise_basis="PERLIN_ORIGINAL", amplitude_scale=0.5, frequency_scale=2.0):
    return basis("turbulence", position, noise_basis, octaves, hard, amplitude_scale, frequency_scale)[0]


def turbulence_vector(position, octaves, hard, /, *, noise_basis="PERLIN_ORIGINAL", amplitude_scale=0.5, frequency_scale=2.0):
    return vector(basis("turbulence_vector", position, noise_basis, octaves, hard, amplitude_scale, frequency_scale))


def fractal(position, H, lacunarity, octaves, /, *, noise_basis="PERLIN_ORIGINAL"):
    return basis("fractal", position, noise_basis, H, lacunarity, octaves)[0]


def multi_fractal(position, H, lacunarity, octaves, /, *, noise_basis="PERLIN_ORIGINAL"):
    return basis("multi_fractal", position, noise_basis, H, lacunarity, octaves)[0]


def variable_lacunarity(position, distortion, /, *, noise_type1="PERLIN_ORIGINAL", noise_type2="PERLIN_ORIGINAL"):
    return basis("variable_lacunarity", position, noise_type1, distortion, choice(BASES, noise_type2, "variable_lacunarity"))[0]


def hetero_terrain(position, H, lacunarity, octaves, offset, /, *, noise_basis="PERLIN_ORIGINAL"):
    return basis("hetero_terrain", position, noise_basis, H, lacunarity, octaves, offset)[0]


def hybrid_multi_fractal(position, H, lacunarity, octaves, offset, gain, /, *, noise_basis="PERLIN_ORIGINAL"):
    return basis("hybrid_multi_fractal", position, noise_basis, H, lacunarity, octaves, offset, gain)[0]


def ridged_multi_fractal(position, H, lacunarity, octaves, offset, gain, /, *, noise_basis="PERLIN_ORIGINAL"):
    return basis("ridged_multi_fractal", position, noise_basis, H, lacunarity, octaves, offset, gain)[0]


def voronoi(position, /, *, distance_metric="DISTANCE", exponent=2.5):
    p = parse(position, 3, 3, "voronoi: invalid 'position' arg")
    r = compute("voronoi", p, choice(METRICS, distance_metric, "voronoi"), exponent)
    return [r[:4], [vector(r[i:i + 3]) for i in range(4, 16, 3)]]


def cell(position, /):
    return compute("cell", parse(position, 3, 3, "cell: invalid 'position' arg"))[0]


def cell_vector(position, /):
    return vector(compute("cell_vector", parse(position, 3, 3, "cell_vector: invalid 'position' arg")))


def __dir__():
    return ["__doc__", "__loader__", "__name__", "__package__", "__spec__"] + NAMES


NAMES = """
cell cell_vector fractal hetero_terrain hybrid_multi_fractal multi_fractal noise noise_vector random random_unit_vector random_vector
ridged_multi_fractal seed_set turbulence turbulence_vector variable_lacunarity voronoi""".split()
