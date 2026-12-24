# shade

The shading half of Cycles, ported from Blender 5.3.1: BSDFs, procedural textures, colour and maths nodes.

It knows nothing about rays, lights or the document. Directions point away from the surface: `wi` towards the viewer, `wo` towards the light. A closure's value `f` includes the cosine at `wo`, as in Cycles.

## How it is tested

Every expected number comes from the real Blender 5.3.1:

- `tests/ref/blender_ref.py` renders nodes in the Blender binary, one independent case per pixel, and reads the outputs back as 32-bit floats: `~/blender/blender --background --python pkg/shade/tests/ref/gen_X.py`
- `tests/ref/cycles_ref.h` compiles the Cycles kernel headers of the `v5.3.1` tag and calls single functions, for what a render cannot show (densities, sampled directions): `pkg/shade/tests/ref/build_ref.sh ref_X`

Both write small tables into `tests/data`. `shade.fixture` reads them and reports the worst difference.
