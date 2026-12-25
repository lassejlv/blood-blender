# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_driver.cc.
"""Driver expressions."""
_space = {}

SAFE = ("False", "None", "True", "abs", "bool", "complex", "divmod", "enumerate", "filter", "float", "int", "len", "list", "map", "max", "min", "pow", "range", "round",
        "set", "sorted", "str", "sum", "tuple", "zip")


def safe_names():
    import bl_math
    import math
    from mathutils import noise
    names = [n for n in dir(math) if not n.startswith("_")] + [n for n in dir(bl_math) if not n.startswith("_")]
    return list(SAFE) + names + ["noise"] + [n for n in dir(noise) if not n.startswith("_")]


def namespace():
    """The names that expressions can use, and that scripts can add to."""
    if not _space:
        import bl_math
        import bpy
        import math
        from mathutils import noise
        _space.update({"__builtins__": __builtins__, "bpy": bpy, "noise": noise})
        _space.update({k: v for k, v in vars(math).items() if not k.startswith("_")})
        _space.update({k: v for k, v in vars(bl_math).items() if not k.startswith("_")})
    return _space
