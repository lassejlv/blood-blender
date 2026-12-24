<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# CPU path tracing

`trace` takes a triangulated `Scene`, not a Blender document. Positions and normals are `math.Vec3`. Geometry indices and shader slots are zero-based. The camera looks along its local +Z; lamps point along −Z. `Image.read(PASS_COMBINED)` returns scene-linear RGBA, rows from the bottom. Set `Scene.shaders` to `[b.shader() for b in materials.list]` for `BasicMaterials`. Other libraries implement `Materials` and supply matching shader metadata.

| Entry points | Blender 5.3.1 under `intern/cycles` |
|---|---|
| `Kernel.new`, `nearest`, `blocked`, `attribute`, `Shading.from_hit` | `scene/{geometry,object,mesh,hair,pointcloud}.cpp`, `kernel/{geom,bvh}`. Blood uses its own eight-wide SIMD BVH instead of Embree. |
| `Sampler.new`, `pixel`, `d1/d2/d3`, `KCamera.new`, `sample`, `filter_table` | `scene/{integrator,tabulated_sobol,camera,film}.cpp`, `kernel/{sample,camera}` |
| `Kernel.sample_light`, `tree_pdf_from`, `background_pdf`, `triangle_pdf` | `scene/{light,light_tree}.cpp`, `kernel/light` |
| `render`, `Session.new`, `Session.area`, `step`, `move_to`, `is_done`, `tiles` | `session/session.cpp`, `integrator/{path_trace_work_cpu,adaptive_sampling}.cpp`, `kernel/integrator` |
| `Materials.volume`, `phase_sample`, `phase_eval`, `Shading.add_phase`, `add_extinction` | `kernel/integrator/{shade_volume,volume_stack,volume_shader}.h`, `kernel/film/volume_guiding_denoise.h` |
| `FilmSettings`, `Image.channels`, `Image.read` | `scene/pass.cpp`, `kernel/film/{data_passes,light_passes,read,adaptive_sampling}.h` |

Provide `std.tasks.PoolTasks` at the caller. `session.step(materials, 4)` adds up to four samples per pixel. Read `session.image` between steps. `Session.area` uses full-frame pixel coordinates; adaptive filtering only sees neighbors within that area. Supply valid, aligned arrays and in-range indices. Motion steps omit the center for geometry and include it for transforms.

## Reproducing the comparisons

From the repository root:

```sh
blood test -k trace.
tools/parity/parity --from pkg/trace
blood build trace.compare.main -o /tmp/trace
~/blender/blender -b --python-exit-code 3 -P pkg/trace/tools/scenes.py -- /tmp/frames point_light garden primary
/tmp/trace /tmp/frames point_light garden primary
python3 pkg/trace/tools/show.py /tmp/frames /tmp/pair.png garden
```

The last step needs NumPy. The columns are Cycles, Blood and 10× absolute difference, with sRGB display conversion. Omit the scene names in the Blender command to regenerate the small fixtures. Each `.trace` stores the scene and its 32-bit multilayer EXR passes, compressed. This is a test format for trusted inputs only.

`tests/fixtures_tests.blood` compares all pixels at equal sample counts. Default absolute RGB RMS limit: 0.00002. Hair, instances and edge-sensitive scenes have separate limits (up to 0.01 for ribbons). The adaptive sample-count pass must match exactly. Tests also compare serial versus pooled execution and full frames versus progressive tiles.

`parity.json` checks individual settings against a fresh Blender render, including every enabled pass. `tools/oracle.py` exports the text scenes under `inputs/` when run directly with Blender. These inputs contain no reference pixels. The live checks allow 1e-4 absolute plus 2e-5 relative error per channel for accumulated float operations, no outlying pixels, and at most 2e-5 RMS over the image.

## Limits

The built-in materials are for exercising the integrator, not a node graph. The mirror stays sharp when Filter Glossy is on. Uniform media support analytical scattering with probability guiding and ray marching; varying fields use ray marching, not Cycles' octree null scattering. No VDB loader or velocity advection. Avoid coincident volume boundaries and opaque faces: tie breaking differs from Embree. No subsurface, MNEE, surface path guiding, spectral dispersion, custom cameras, baking, motion-vector or arbitrary shader-output passes. Cryptomatte takes supplied IDs; no manifest. No GPU or final-image denoising.
