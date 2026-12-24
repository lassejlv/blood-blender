# shade

The shading half of Cycles, ported from Blender 5.3.1: BSDFs, procedural textures, colour and maths nodes.

It knows nothing about rays, lights or the document. Directions point away from the surface: `wi` towards the viewer, `wo` towards the light. A closure's value `f` includes the cosine at `wo`, as in Cycles.

## How it is tested

Every expected number comes from the real Blender 5.3.1:

- `tests/ref/blender_ref.py` renders nodes in the Blender binary, one independent case per pixel, and reads the outputs back as 32-bit floats: `~/blender/blender --background --python pkg/shade/tests/ref/gen_X.py`
- `tests/ref/cycles_ref.h` compiles the Cycles kernel headers of the `v5.3.1` tag and calls single functions, for what a render cannot show (densities, sampled directions): `pkg/shade/tests/ref/build_ref.sh ref_X`

Both write small tables into `tests/data`. `shade.fixture` reads them and reports the worst difference.

## What is here

| File | Public | From `intern/cycles` |
|---|---|---|
| `closure.blood` | `Eval`, `Sample`, `LABEL_*` | `kernel/types.h` |
| `diffuse.blood` | `diffuse_*`, `translucent_*`, `OrenNayar` | `kernel/closure/bsdf_diffuse.h`, `bsdf_oren_nayar.h` |
| `microfacet.blood` | `Microfacet`, `Fresnel`, `thin_glass_fresnel` | `kernel/closure/bsdf_microfacet.h` |
| `fresnel.blood` | `fresnel_*`, `ThinFilm`, `ensure_valid_specular_reflection` | `kernel/closure/bsdf_util.h` |
| `color.blood` | HSV and HSL, `mix_color`, `color_ramp`, `color_curves`, ... | `util/color.h`, `kernel/svm/color_util.h`, `ramp.h`, ... |
| `maths_nodes.blood` | `math_op`, `vector_math`, `integer_op`, `boolean_op`, `map_range`, `mapping`, `vector_rotate`, ... | `kernel/svm/math_util.h`, `map_range.h`, ... |
| `white_noise.blood`, `hash.blood` | `tex_white_noise`, `hash_*` | `kernel/svm/white_noise.h`, `util/hash.h` |
| `math.blood`, `fast.blood`, `colorspace.blood`, `lookup.blood`, `tables.blood` | sampling maps, frames, `xyz_to_rgb` | `util/math*.h`, `kernel/sample/mapping.h`, `scene/shader.tables` |

## Not ported yet

Textures, sky, hair, subsurface, volumes, bump and normal maps, the Principled BSDF and the graph evaluator are being ported now.
