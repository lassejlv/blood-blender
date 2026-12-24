# SPDX-License-Identifier: GPL-3.0-or-later
"""The Principled BSDF with every input varied, lit by one sun, in the real Cycles.

Columns of principled_{ggx,multi}.tab: the inputs in the order of INPUTS, then normal, true
normal, tangent, position, backfacing, the direction to the sun, and the radiance."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_ref import lit, np, save

rng = np.random.default_rng(11)
N = 900
INPUTS = [
    ("Base Color", 3), ("Metallic", 1), ("Roughness", 1), ("IOR", 1), ("Alpha", 1), ("Diffuse Roughness", 1),
    ("Specular IOR Level", 1), ("Specular Tint", 3), ("Anisotropic", 1), ("Anisotropic Rotation", 1),
    ("Transmission Weight", 1), ("Coat Weight", 1), ("Coat Roughness", 1), ("Coat IOR", 1), ("Coat Tint", 3),
    ("Sheen Weight", 1), ("Sheen Roughness", 1), ("Sheen Tint", 3), ("Emission Color", 3), ("Emission Strength", 1),
    ("Thin Film Thickness", 1), ("Thin Film IOR", 1), ("Thin Wall", 1), ("Subsurface Weight", 1), ("Subsurface Anisotropy", 1),
]


def some(p, on, off=0.0):
    """`on` for a share `p` of the rows, `off` for the others."""
    return np.where(rng.uniform(size=N) < p, on, off)


def cases(sheen):
    u = lambda lo=0.0, hi=1.0: rng.uniform(lo, hi, N)
    thin = some(0.2, 1.0)
    return {
        "Base Color": rng.uniform(0, 1, (N, 3)),
        "Metallic": some(0.4, np.where(u() < 0.5, 1.0, u())),
        "Roughness": np.where(u() < 0.1, 0.12, u(0.12, 1)),
        "IOR": np.where(u() < 0.3, 1.5, u(0.6, 2.6)),
        "Alpha": some(0.3, u(), 1.0),
        "Diffuse Roughness": some(0.4, u()),
        "Specular IOR Level": some(0.5, u(), 0.5),
        "Specular Tint": np.where(u()[:, None] < 0.5, 1.0, rng.uniform(0, 1.2, (N, 3))),
        "Anisotropic": some(0.4, u()),
        "Anisotropic Rotation": some(0.5, u()),
        "Transmission Weight": some(0.4, np.where(u() < 0.5, 1.0, u())),
        "Coat Weight": some(0.4, u(0, 1.2)),
        "Coat Roughness": u(0.1, 1),
        "Coat IOR": u(1, 2.2),
        "Coat Tint": np.where(u()[:, None] < 0.5, 1.0, rng.uniform(0.05, 1, (N, 3))),
        "Sheen Weight": some(0.4, u()) if sheen else np.zeros(N),
        "Sheen Roughness": u(0.05, 1),
        "Sheen Tint": rng.uniform(0, 1, (N, 3)),
        "Emission Color": rng.uniform(0, 1, (N, 3)),
        "Emission Strength": some(0.3, u(0, 2)),
        "Thin Film Thickness": some(0.4, u(0.05, 1200)),
        "Thin Film IOR": u(1, 2),
        "Thin Wall": thin,
        "Subsurface Weight": np.where(thin > 0, some(0.5, u()), 0),
        "Subsurface Anisotropy": u(-0.9, 0.9),
    }


for name, dist in (("ggx", "GGX"), ("multi", "MULTI_GGX")):
    c = cases(True)
    z = rng.uniform(0.08, 1, N)
    phi = rng.uniform(0, 6.2831853, N)
    r = np.sqrt(1 - z * z)
    normals = np.stack([r * np.cos(phi), r * np.sin(phi), z], 1)
    sun = np.array([0.55, -0.2, 0.81]) if dist == "GGX" else np.array([-0.3, 0.4, 0.3])
    sun /= np.linalg.norm(sun)
    build = lambda b: b.node("ShaderNodeBsdfPrincipled", {"distribution": dist}, {k: k for k, _ in INPUTS}).outputs[0]
    i, g, o = lit(c, normals, rng.uniform(size=N) < 0.3, sun, build)
    save("principled_" + name, i, g, np.tile(sun, (N, 1)), o)
