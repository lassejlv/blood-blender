# sim.fluid

Blender 5.3.1's smoke, fire and liquid solver (Mantaflow) on flat grids. `Domain` runs whole smoke and fire domains: give it meshes, force fields and settings, and call `step` once a frame. Liquid has its grid plugins only.

A grid is a flat array, x fastest, then y, then z, with its size in a `Dim`. Velocity is staggered. A grid that a function may do without is an empty slice. Domains are 3D, as Blender's always are.

| File | Functions | From (`extern/mantaflow/preprocessed/`) |
|---|---|---|
| `domain.blood` | `Domain` (`step`, `step_posed`, `save`, `load`), `Body`, `Moment` | `blenkernel/intern/fluid.cc` |
| `emit.blood` | `Flow`, `Obstacle` and their settings: what a mesh or particles do to the cells around them | `blenkernel/intern/fluid.cc` |
| `smoke.blood` | `Smoke` (`adapt`, `step`), the solver on its grids, `Inputs` | `intern/mantaflow/intern/strings/smoke_script.h`, `fluid_script.h`, `MANTA_main.cpp` |
| `settings.blood` | `Settings` with Blender's names and defaults, `Clock` (adaptive time steps) | `DNA_fluid_types.h`, `fluid_script.h`, `fluidsolver.cpp` |
| `space.blood` | `invert`, `tri_weights`, `vertex_normals` | `blenlib`, Eigen, `mesh_normals.cc` |
| `grid.blood` | `Dim`, sums and copies, `set_bound_neumann`, `resample_to_mac`, `centered`, `at_mac_x/y/z` | `grid.cpp`, `grid.h`, `helper/util/vectorbase.h` |
| `interp.blood` | `sample`, `sample_mac`, `splat`, `splat_mac`, `interpolate_grid`, `interpolate_mac` | `helper/util/interpol.h`, `plugin/waveletturbulence.cpp` |
| `flags.blood` | `init_domain`, `set_obstacle_flags`, `fill_fluid`, `flags_from_levelset`, `update_fractions` | `grid.cpp`, `plugin/initplugins.cpp` |
| `advect.blood` | `advect`, `advect3`, `advect_mac` (order 1 semi-Lagrangian, order 2 MacCormack) | `plugin/advection.cpp` |
| `levelset.blood` | `join`, `subtract`, `flood_fill`, `extrapolate_ls`, `extrapolate_vec3`, `extrapolate_mac`, `extrapolate_from_weight` | `levelset.cpp`, `fastmarch.cpp` |
| `forces.blood` | `add_gravity`, `add_buoyancy`, `add_force_field`, `vorticity_confinement`, `set_initial_velocity`, `set_wall_bcs`, `set_wall_bcs_frac`, `reset_outflow`, `apply_emission` | `plugin/extforces.cpp`, `commonkernels.h` |
| `fire.blood` | `process_burn`, `update_flame`, `dissolve`, `reset_in_obstacle` | `plugin/fire.cpp`, `plugin/extforces.cpp` |
| `pressure.blood` | `solve_pressure`, `diffuse` | `plugin/pressure.cpp`, `conjugategrad.cpp` |
| `multigrid.blood` | `Multigrid` with `save` and `load` | `multigrid.cpp` |

## How close it is

**Whole smoke domains are the same as Blender's, bit for bit**: every grid at the frames that `domain_tests.blood` compares, from the meshes on. `tests/oracle/fluid_domain.py` runs five real domains with `--threads 1`:

| Domain | Frames | What it covers |
|---|---|---|
| `plume`, 24 cells | 24 | open sides, smoke, heat and fuel from a sphere, adaptive time steps |
| `fire`, 16 cells | 16 | fire, two colours, vorticity, logarithmic dissolving, additive emission, 4 steps a frame |
| `closed`, 18 cells | 16 | closed sides, a turned and scaled box, a turned block, outflow, linear dissolving, initial velocity along normals, volume emission |
| `moving`, 16 cells | 10 | a moving source and block with subframes, wind and turbulence |
| `adaptive`, up to 22 x 21 x 39 cells | 16 | a domain that adapts and moves |

Every function that the tests call gives **the same bits** as Blender's plugin on the same grids of 14 x 12 x 11 cells: difference 0 in all 79 compared grids, proven by a hash of the whole grid (for the two changes of resolution, of every fifth slice). That covers the pressure solve with Cholesky, with the multigrid built anew, with the multigrid kept from an earlier solve after cells changed, on open and closed domains, with fractional obstacles, moving obstacles, ghost fluid and surface tension.

Not compared with Blender: `splat`, `splat_mac`, `set_bound`, `safe_divide`, `join_max`, `max_of3` and `clamp_grid`, which are ported but no test calls.

What had to be right for that: settings lose everything after six decimals on their way into Mantaflow's scripts; `pow(x, 0.5)` is not a square root; Blender's processor turns numbers below 1.2e-38 into zero, which thin smoke reaches; of coloured smoke, green and blue change places in the inflow grids where nothing flows in. A domain that moves is one frame late in Blender (with one thread), because its modifier does not ask for its own place first: `Domain` uses the matrix you give it.

Speed on 64 x 64 x 64 cells, on a 4-core cloud machine: `advect_mac` 26 ms and the smoke pressure solve 42 ms (median, `blood bench -k bench_fluid`, one thread). Blender's plugins take 54 and 106 ms with `--threads 1`, 16 and 27 ms with 4 threads (best of 9, `tests/oracle/fluid_time.py`).

## Not ported yet

Wavelet noise, guiding, level set marching (`reinitMarching`), particles (FLIP, APIC, resampling), the viscosity solver, secondary particles, the surface mesh. From `fluid.cc`: emission textures, and the shadow grid that only the viewport uses. Of advection, cubic interpolation and second order tracing are left out, because no Blender script uses them.

## Making the fixtures again

```sh
~/blender/blender --background --factory-startup --threads 1 --python pkg/sim/tests/oracle/fluid_smoke.py
~/blender/blender --background --factory-startup --threads 1 --python pkg/sim/tests/oracle/fluid_walls.py
~/blender/blender --background --factory-startup --threads 1 --python pkg/sim/tests/oracle/fluid_domain.py
```

`fluid_smoke.fix` comes out the same with 4 threads. `FLUID_STRIDE=1` stores whole grids, to look for a difference.
