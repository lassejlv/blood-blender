# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = r"""
import math, random as R
from mathutils import Vector as V, geometry as G, noise as N, interpolate as I
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
R.seed(5); P=[(R.uniform(-2,2),R.uniform(-2,2),R.uniform(-2,2)) for _ in range(60)]
P2=[p[:2] for p in P]
p=(0.7,-1.3,2.45)
"""
CASES = {
    "cell": r"""
N.cell(p)
N.cell((1,2))
""",
    "cell_vector": r"""
N.cell_vector(p)
""",
    "fractal": r"""
N.fractal(p,0.8,2.1,4.5,noise_basis='BLENDER')
N.fractal(p,0.8,2.1,4.5,noise_basis='PERLIN_ORIGINAL')
N.fractal(p,0.8,2.1,4.5,noise_basis='PERLIN_NEW')
N.fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F1')
N.fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F2')
N.fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F3')
N.fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F4')
N.fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F2F1')
N.fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_CRACKLE')
N.fractal(p,0.8,2.1,4.5,noise_basis='CELLNOISE')
""",
    "hetero_terrain": r"""
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='BLENDER')
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='PERLIN_ORIGINAL')
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='PERLIN_NEW')
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='VORONOI_F1')
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='VORONOI_F2')
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='VORONOI_F3')
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='VORONOI_F4')
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='VORONOI_F2F1')
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='VORONOI_CRACKLE')
N.hetero_terrain(p,0.8,2.1,4.5,0.3,noise_basis='CELLNOISE')
""",
    "hybrid_multi_fractal": r"""
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='BLENDER')
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='PERLIN_ORIGINAL')
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='PERLIN_NEW')
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='VORONOI_F1')
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='VORONOI_F2')
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='VORONOI_F3')
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='VORONOI_F4')
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='VORONOI_F2F1')
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='VORONOI_CRACKLE')
N.hybrid_multi_fractal(p,0.8,2.1,4.5,0.3,1.5,noise_basis='CELLNOISE')
""",
    "multi_fractal": r"""
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='BLENDER')
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='PERLIN_ORIGINAL')
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='PERLIN_NEW')
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F1')
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F2')
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F3')
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F4')
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_F2F1')
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='VORONOI_CRACKLE')
N.multi_fractal(p,0.8,2.1,4.5,noise_basis='CELLNOISE')
""",
    "noise": r"""
N.noise(p,noise_basis='BLENDER')
N.noise(p,noise_basis='PERLIN_ORIGINAL')
N.noise(p,noise_basis='PERLIN_NEW')
N.noise(p,noise_basis='VORONOI_F1')
N.noise(p,noise_basis='VORONOI_F2')
N.noise(p,noise_basis='VORONOI_F3')
N.noise(p,noise_basis='VORONOI_F4')
N.noise(p,noise_basis='VORONOI_F2F1')
N.noise(p,noise_basis='VORONOI_CRACKLE')
N.noise(p,noise_basis='CELLNOISE')
N.noise(p,noise_basis='X')
""",
    "noise_vector": r"""
N.seed_set(42); N.noise_vector(p,noise_basis='BLENDER')
N.seed_set(42); N.noise_vector(p,noise_basis='PERLIN_ORIGINAL')
N.seed_set(42); N.noise_vector(p,noise_basis='PERLIN_NEW')
N.seed_set(42); N.noise_vector(p,noise_basis='VORONOI_F1')
N.seed_set(42); N.noise_vector(p,noise_basis='VORONOI_F2')
N.seed_set(42); N.noise_vector(p,noise_basis='VORONOI_F3')
N.seed_set(42); N.noise_vector(p,noise_basis='VORONOI_F4')
N.seed_set(42); N.noise_vector(p,noise_basis='VORONOI_F2F1')
N.seed_set(42); N.noise_vector(p,noise_basis='VORONOI_CRACKLE')
N.seed_set(42); N.noise_vector(p,noise_basis='CELLNOISE')
""",
    "random": r"""
N.seed_set(42); [N.random() for _ in range(700)]
""",
    "random_unit_vector": r"""
N.seed_set(3); N.random_unit_vector(size=4)
N.seed_set(3); N.random_unit_vector()
N.random_unit_vector(size=9)
""",
    "random_vector": r"""
N.seed_set(3); N.random_vector(size=6)
N.seed_set(3); N.random_vector()
""",
    "ridged_multi_fractal": r"""
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='BLENDER')
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='PERLIN_ORIGINAL')
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='PERLIN_NEW')
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='VORONOI_F1')
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='VORONOI_F2')
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='VORONOI_F3')
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='VORONOI_F4')
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='VORONOI_F2F1')
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='VORONOI_CRACKLE')
N.ridged_multi_fractal(p,0.8,2.1,4.5,0.9,1.5,noise_basis='CELLNOISE')
""",
    "seed_set": r"""
N.seed_set(7); N.random()
N.seed_set("a")
""",
    "turbulence": r"""
N.seed_set(42); N.turbulence(p,4,False,noise_basis='BLENDER',amplitude_scale=0.6,frequency_scale=1.9)
N.seed_set(42); N.turbulence(p,4,False,noise_basis='PERLIN_ORIGINAL',amplitude_scale=0.6,frequency_scale=1.9)
N.seed_set(42); N.turbulence(p,4,False,noise_basis='PERLIN_NEW',amplitude_scale=0.6,frequency_scale=1.9)
N.seed_set(42); N.turbulence(p,4,False,noise_basis='VORONOI_F1',amplitude_scale=0.6,frequency_scale=1.9)
N.seed_set(42); N.turbulence(p,4,False,noise_basis='VORONOI_F2',amplitude_scale=0.6,frequency_scale=1.9)
N.seed_set(42); N.turbulence(p,4,False,noise_basis='VORONOI_F3',amplitude_scale=0.6,frequency_scale=1.9)
N.seed_set(42); N.turbulence(p,4,False,noise_basis='VORONOI_F4',amplitude_scale=0.6,frequency_scale=1.9)
N.seed_set(42); N.turbulence(p,4,False,noise_basis='VORONOI_F2F1',amplitude_scale=0.6,frequency_scale=1.9)
N.seed_set(42); N.turbulence(p,4,False,noise_basis='VORONOI_CRACKLE',amplitude_scale=0.6,frequency_scale=1.9)
N.seed_set(42); N.turbulence(p,4,False,noise_basis='CELLNOISE',amplitude_scale=0.6,frequency_scale=1.9)
""",
    "turbulence_vector": r"""
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='BLENDER')
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='PERLIN_ORIGINAL')
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='PERLIN_NEW')
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='VORONOI_F1')
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='VORONOI_F2')
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='VORONOI_F3')
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='VORONOI_F4')
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='VORONOI_F2F1')
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='VORONOI_CRACKLE')
N.seed_set(42); N.turbulence_vector(p,3,True,noise_basis='CELLNOISE')
""",
    "variable_lacunarity": r"""
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='BLENDER',noise_type2='BLENDER')
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='PERLIN_ORIGINAL',noise_type2='BLENDER')
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='PERLIN_NEW',noise_type2='BLENDER')
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='VORONOI_F1',noise_type2='BLENDER')
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='VORONOI_F2',noise_type2='BLENDER')
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='VORONOI_F3',noise_type2='BLENDER')
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='VORONOI_F4',noise_type2='BLENDER')
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='VORONOI_F2F1',noise_type2='BLENDER')
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='VORONOI_CRACKLE',noise_type2='BLENDER')
N.seed_set(42); N.variable_lacunarity(p,0.5,noise_type1='CELLNOISE',noise_type2='BLENDER')
""",
    "voronoi": r"""
N.voronoi(p,distance_metric='DISTANCE',exponent=2.2)
N.voronoi(p,distance_metric='DISTANCE_SQUARED',exponent=2.2)
N.voronoi(p,distance_metric='MANHATTAN',exponent=2.2)
N.voronoi(p,distance_metric='CHEBYCHEV',exponent=2.2)
N.voronoi(p,distance_metric='MINKOVSKY',exponent=2.2)
N.voronoi(p,distance_metric='MINKOVSKY_HALF',exponent=2.2)
N.voronoi(p,distance_metric='MINKOVSKY_FOUR',exponent=2.2)
N.voronoi(p,distance_metric='X',exponent=2.2)
""",
}
