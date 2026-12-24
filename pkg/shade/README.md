# shade

The shading half of Cycles, ported from Blender 5.3.1: BSDFs, procedural textures, colour and maths nodes.

The package takes flat inputs, not a document or scene. Directions point away from the surface: `wi` towards the viewer, `wo` towards the light. A closure's value `f` includes the cosine at `wo`, as in Cycles.

## Evaluating a material

Build a `Graph` with `add`, `set`, `set_number`, `option` and `link`, or `Graph.parse` a tab-separated tree from `tests/ref/dump_graph.py`. Use Blender's `bl_idname`, socket identifiers and RNA property names. Expand groups first. Compile once per output and stage (`Surface`, `Volume`, `Displacement`). Supply `ShadeInput.attributes` in `Program.attributes` order; use `Attribute {}` for missing values. For IES pass file contents as the `profile` option, not a path.

```blood
let g = shade.Graph.new()
let material = g.add("ShaderNodeOutputMaterial")?
let bsdf = g.add("ShaderNodeBsdfPrincipled")?
let noise = g.add("ShaderNodeTexNoise")?
g.link(noise, "Color", bsdf, "Base Color")?
g.link(bsdf, "BSDF", material, "Surface")?
let program = g.compile(material, .Surface, true)?
let scratch = shade.Scratch.new()
let out = shade.Shading.new()
let input = shade.ShadeInput.new(shade.ShadePoint {})
program.eval(mut input, mut scratch, mut out)
let response = out.eval(input.point, math.Vec3.Z)
```

Share the program, not `scratch` or `out`. Reset the input normal per point: displacement-as-bump changes it. `Shading.sample` combines angular closures; `pick` exposes subsurface and portal events for the caller to handle separately. `Shading.lcg` supplies Huang's additional random draws.

## How it is tested

Every expected number comes from the real Blender 5.3.1:

- `tests/ref/blender_ref.py` renders nodes in the Blender binary, one independent case per pixel, and reads the outputs back as 32-bit floats: `~/blender/blender --background --python pkg/shade/tests/ref/gen_X.py`
- `tests/ref/cycles_ref.h` compiles the Cycles kernel headers of the `v5.3.1` tag and calls single functions, for what a render cannot show (densities, sampled directions): `pkg/shade/tests/ref/build_ref.sh ref_X`

Both write tables into `tests/data`. Run `blood test pkg/shade --show-output`. `shade.fixture` reports error absolute below 1 and relative above, with separate checks for sharp lobes. Regenerate graph fixtures with `gen_graphs.py` followed by `tests/ref/build_ref.sh ref_graph` for subsurface entry (a render also includes the random walk) and GGX integrals. `build_exact.sh` supplies the SSE4.2 closure oracle. `blood bench pkg/shade` builds release benchmarks; `tests/ref/bench_*.cpp` times corresponding kernels.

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
| `graph`, `catalog`, `program`, `point`, `evaluate` | `Graph.compile`, `Program.eval`, `bump_normal`, `surface_dudv` | `blender/shader.cpp`, `scene/shader_{graph,nodes}.cpp`, `kernel/svm/*.h` |
| `principled`, `shading` | `Shading.add_principled`, `Bsdf` and `Shading` `eval`/`sample` | `kernel/svm/closure.h`, `kernel/closure/bsdf.h`, `kernel/integrator/surface_shader.h` |
| `ashikhmin_shirley`, `sheen`, `velvet`, `toon`, `burley_diffuse`, `ramp` | closure `new`, `eval`, `sample` | `kernel/closure/bsdf_*.h` |
| `hair*` | `HairLobe`, `ChiangHair.from_node`, `HuangHair.from_node`, `hair_sigma_*` | `kernel/closure/bsdf_*hair*.h`, `bsdf_util.h` |
| `bssrdf`, `volume` | `Bssrdf.new`, `medium`, `bssrdf_{eval,pdf,sample}`, `Phase.eval`/`sample`, `MieFit.new`, `principled_volume` | `kernel/closure/bssrdf.h`, `volume*.h`, `kernel/integrator/subsurface_random_walk.h` |
| `noise*`, `voronoi`, `wave`, `magic`, `brick`, `checker`, `gradient`, `gabor`, `radial_tiling` | `perlin_*`, `noise_*`, `*Texture.eval`, `RadialTiling.eval` | `kernel/svm/{noise,fractal_noise,noisetex,voronoi,wave,magic,brick,checker,gradient,gabor,radial_tiling}.h` |
| `sky*`, `spectrum`, `ies` | `Sky.new`/`new_serial`/`eval`/`sun`, `blackbody`, `wavelength`, `Ies.parse`, `tex_ies` | `kernel/svm/{sky,blackbody,wavelength,ies}.h`, `util/ies.cpp`, `../sky/source` |

## Coverage and limits

**95 of 101 catalog types** have graph implementations, including reroutes and outputs. The denominator is the Cycles translator's node types available in Blender 5.3.1 plus output nodes and reroutes, not every editor node. `catalog.blood` lists all identifiers and sockets. The six returning `GraphError.NotPorted` are Image Texture, Environment Texture, Ambient Occlusion, Bevel, Raycast and Script. Supply mapped coordinates via Mapping, not implicit per-texture mapping. No image loading, OSL, ray queries, lighting, path integration or subsurface traversal.

The 32 graph fixtures use 196 points each (tolerances `2e-5` flat and `3e-4` smooth with packed corner normals). Standalone Principled covers 1,800 cases at `1e-4`. See tests for per-node bounds, including Gabor and radial tiling outliers, and the sampled-direction and grazing-angle exclusions.

**Parity is not a conservation guarantee.** `Microfacet.eval` preserves Cycles' unchecked refraction configurations: the kernel fixture integrates to 1.044 energy for GGX refraction. `eval_sampleable` excludes directions the visible-normal sampler cannot produce. Tests compare angular histograms with integrated densities (60,000 draws per case). Cycles itself has exceptions: grazing rough Ashikhmin-Shirley, legacy hair reflection, white diffuse ramps and Burley diffuse. Huang returns a unit placeholder PDF, so its test compares sampled and evaluated energy separately with Cycles, not a density histogram. The statistical tests document the exact domains.
