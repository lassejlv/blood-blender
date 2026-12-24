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
    ("RigidBodyObject", "RigidBodyObject", "RigidBodyOb"),
    ("RigidBodyConstraint", "RigidBodyConstraint", "RigidBodyCon"),
    ("RigidBodyWorld", "RigidBodyWorld", "RigidBodyWorld"),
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

# What these two offer depends on the domain, so the running Blender names only some of it.
SOURCE = open(fields.SRC + "/source/blender/makesrna/intern/rna_fluid.cc").read()
for name, value in (("cache_mesh_format", "FLUID_DOMAIN_FILE_"), ("color_ramp_field", "FLUID_DOMAIN_FIELD_")):
    found = dict(re.findall(r'tmp\.value = (%s\w+);\s*tmp\.identifier = "(\w+)"' % value, SOURCE))
    items = " ".join("%s=%d" % (id, fields.CONST[c]) for c, id in found.items())
    fields.tables[:] = [re.sub(r'(id: "%s", .*Choice\(0, )"[^"]*"' % name, lambda m: m.group(1) + '"' + items + '"', t) for t in fields.tables]

fields.tables[:] = [t.replace('"EMITTER=0 HAIR=2"', '"EMITTER=0 HAIR=2 FLIP=%d"' % fields.CONST["PART_FLUID_FLIP"]) for t in fields.tables]

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "physics_fields.blood"), "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/gen_physics.py from makesrna and the real Blender 5.3.1. Do not edit.\n\nnamespace blend_ops\n\n" + "\n".join(fields.tables))
for m in fields.missing:
    print("MISSING", m)
print("DONE", sum(t.count("Field { id") for t in fields.tables))
