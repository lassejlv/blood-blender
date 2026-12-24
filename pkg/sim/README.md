# sim

The physics of Blender 5.3.1 on flat arrays, one solver at a time. The solvers know nothing about scenes, objects or files, and use only Blood's standard library and `math`. The `score/` entry point also uses the workspace parity runner.

| Folder | What it is | Blender source |
|---|---|---|
| `base/` | force fields (`sim.effect`), colliders, BVH, kd-tree, triangle queries, noise, random numbers, saving a state, test fixtures | `blenkernel/intern/effect.cc`, `collision.cc` (its start), `bvh.cc`; `blenlib/intern/BLI_kdopbvh.cc`, `BLI_kdtree.hh`, `noise_c.cc`, `rand.cc`, `math_*.cc` |
| `softbody/` | [soft bodies](softbody/README.md) | `blenkernel/intern/softbody.cc` |
| `cloth/` | [cloth, collision and hair dynamics](cloth/README.md) | `blenkernel/intern/cloth.cc`, `collision.cc`, `physics/intern/BPH_mass_spring.cc`, `implicit_blender.cc` |
| `dpaint/` | [dynamic paint](dpaint/README.md) | `blenkernel/intern/dynamicpaint.cc` |
| `ocean/` | [ocean waves, foam, spray and baking](ocean/README.md) | `blenkernel/intern/ocean.cc`, `ocean_spectrum.cc`, `modifiers/intern/MOD_ocean.cc` |
| `particles/` | [particles](particles/README.md) | `blenkernel/intern/particle*.cc` |
| `fluid/` | [smoke and liquid, the building blocks](fluid/README.md) | `extern/mantaflow` |

## Conventions

- Positions are `[math.Vec3]`, f32 where Blender uses `float`, f64 where it uses `double`. A `math.Mat4` holds Blender's `object_to_world`: `mat[0]` is `x_axis`, `mat[3]` is `w_axis`. A `math.Quat` names its parts: Blender's `q[0]` is `w`.
- A solver is a struct with its settings, its state, `step` and `save`/`load`. `save` gives bytes that keep every float exact, so a loaded state continues as if the run had never stopped.
- `sin`, `cos`, `acos`, `atan2`, `exp`, `ln`, `pow` and `tanh` on f32 come from `sim.cmath`, which is the C library Blender runs on. Blood's own differ in the last bit in up to one result in six.
- Same input, same output, with any number of threads. Random numbers take a seed.
- Settings carry Blender's names and defaults.

## Tests

The expected numbers come from the real Blender. `tests/oracle/NAME.py` runs in Blender 5.3.1 and writes `tests/data/NAME.fix`; the tests read those files with `sim.fixture`. To make them again:

```sh
~/blender/blender --background --factory-startup --python pkg/sim/tests/oracle/NAME.py
blood test pkg/sim
```
