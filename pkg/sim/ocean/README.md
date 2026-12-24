# sim.ocean

Blender's Ocean modifier: waves of a chosen wind, on a generated grid or on a mesh of your own, with foam and spray.

| File | Blender source |
|---|---|
| `ocean.blood` | `blenkernel/intern/ocean.cc`: settings, simulation, sampling |
| `spectrum.blood` | `blenkernel/intern/ocean_spectrum.cc` (from EncinoWaves, Apache-2.0), `Ph` in `ocean.cc` |
| `modifier.blood` | `modifiers/intern/MOD_ocean.cc` |
| `bake.blood` | `BKE_ocean_bake`, `BKE_ocean_cache_eval_uv` |
| `fft.blood` | in place of FFTW: complex to real in two dimensions, any size |
| `../base/cmath.blood` | `sinf`, `cosf`, `expf`, `logf`, `powf`, `tanhf` of the GNU C Library 2.39, which Blender calls |

## Use

- `Ocean.new(settings)`, then `simulate(time, wave_scale, chop_amount)` for each frame. A simulation is a function of the time alone, so frames may come in any order.
- `generate(settings, source)` and `displace(settings, source, positions, face_offsets, corner_verts)` are the modifier. `source` is `.Live(ocean)` or `.Baked(frame)`.
- `eval_uv`, `eval_uv_catrom`, `eval_xz`, `eval_xz_catrom`, `eval_ij` read one place. In a `Sample` Y is up.
- `Baker.new(settings)`, then `step(time)` a frame. Only a bake has foam that lasts from one frame to the next, as in Blender. `save` and `load` continue it bit for bit.

Everything needs `std.tasks.Tasks`; the result does not depend on the number of threads.

## How close

Every float equals Blender's, bit for bit, in all that `tests/oracle/ocean_modifier.py` compares: 24 frames of the default ocean; the four spectra with foam, spray and choppiness at times 0, 1.7, 33.3 and 6000; a displaced mesh; the generated grid; and an eight-frame bake, both its images and the mesh made from them. FFTW and `fft.blood` round differently in the last bits of a double, so a rare difference in the last bit of a float is possible; none has been seen.

Blender's oddities are kept: negative wave numbers start at 0 and not 1, the z normal reads the wave number of its row, TMA applies the wind twice, and only the first corner of a face gets a spray colour (that of the last corner), the rest stay white.

`eval_uv_catrom` and `eval_xz_catrom` are not called by anything in Blender that Python reaches, so they are only checked at the grid points.

## Not here

- Edges of the generated grid: `mesh_calc_edges` belongs to the mesh package.
- Baked images as files. A `Frame` holds what Blender would read back from its 16-bit OpenEXR files.

## Speed

Milliseconds a frame on a 4-core AMD EPYC cloud machine, release build. Blender was timed as `frame_set` with the modifier's time animated, so its numbers also include finding edges and the dependency graph.

| Grid | Blender 5.3.1 | Blood, 4 threads | Blood, 1 thread |
|---|---|---|---|
| 49 x 49 (default) | 0.65 | 0.11 | 0.12 |
| 256 x 256 | 10.9 | 2.0 | 3.5 |
| 256 x 256, foam and normals | 31.2 | 3.5 | 7.1 |
| 1024 x 1024 | 223 | 38 | 85 |
