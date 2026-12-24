# SPDX-License-Identifier: GPL-3.0-or-later
"""The settings of simulations in the file, for physics_fields.blood:
blender -b --factory-startup -P pkg/blend_ops/tools/gen_physics.py -- ~/blender-src
"""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_fields as fields

DECLARED = {}
for path in glob.glob(fields.TOP + "/pkg/physics/*.blood"):
    for name, body in re.findall(r"^pub struct (\w+) \{\n(.*?)^\}", open(path).read(), flags=re.S | re.M):
        DECLARED[name] = re.findall(r"^    (?:pub )?(\w+): ([^=]+?)(?: = .*)?,$", body, flags=re.M)

# Any of the baked parts, a macro in the sources.
fields.CONST["FLUID_DOMAIN_BAKED_ALL"] = sum(fields.CONST["FLUID_DOMAIN_BAKED_" + part] for part in ("DATA", "NOISE", "MESH", "PARTICLES", "GUIDE"))

# The struct in pkg/physics, Blender's type and the struct in the file.
for ours, rna, dna in [
    ("ClothSettings", "ClothSettings", "ClothSimSettings"),
    ("ClothCollisionSettings", "ClothCollisionSettings", "ClothCollSettings"),
    ("CollisionSettings", "CollisionSettings", "PartDeflect"),
    ("SoftSettings", "SoftBodySettings", "SoftBody"),
    ("FieldSettings", "FieldSettings", "PartDeflect"),
    ("ParticleSettings", "ParticleSettings", "ParticleSettings"),
    ("ParticleSystem", "ParticleSystem", "ParticleSystem"),
    ("ParticleTarget", "ParticleTarget", "ParticleTarget"),
    ("BoidSettings", "BoidSettings", "BoidSettings"),
    ("BoidState", "BoidState", "BoidState"),
    ("FluidDomainSettings", "FluidDomainSettings", "FluidDomainSettings"),
    ("FluidFlowSettings", "FluidFlowSettings", "FluidFlowSettings"),
    ("FluidEffectorSettings", "FluidEffectorSettings", "FluidEffectorSettings"),
]:
    # These are kept as text, but are one of several.
    found = [(name, "ENUM" if name in ("guide_kink_type", "guide_kink_axis") else kind) for name, kind in DECLARED[ours]]
    fields.table(ours, rna, re.sub(r"(?<!^)(?=[A-Z])", "_", ours).upper(), found, dna)

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "physics_fields.blood"), "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/gen_physics.py from makesrna and the real Blender 5.3.1. Do not edit.\n\nnamespace blend_ops\n\n" + "\n".join(fields.tables))
for m in fields.missing:
    print("MISSING", m)
print("DONE", sum(t.count("Field { id") for t in fields.tables))
