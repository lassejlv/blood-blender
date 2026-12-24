# sim.particles

Particle systems of Blender 5.3.1 on flat arrays: so far emission, distribution, Newtonian motion and collisions.

```blood
let s = sim.particles.System.new(sim.particles.Settings { count: 500, seed: 3 })?
let w = sim.particles.World { emitter: sim.particles.Mesh.new(positions, face_offsets, corner_verts, sharp, uv)?, matrix }
for frame in 1..251 { s.step(mut w, frame.to_f32()) { at => matrix_at(at) }? }
```

Step through every frame in order from the first, and move `World` (emitter, matrix, fields) on before each step. Objects to bounce off go in `World.colliders`; call `advance` on each with its new vertices before every step after the first. The closure gives the emitter's matrix at a moment between frames, for particles born there.

| Public | What it does | Blender source |
|---|---|---|
| `Settings`, `Settings.check` | settings with Python's names and defaults, plus the seeds | `DNA_particle_types.h`, `rna_particle.cc` |
| `Mesh.new`, `Mesh.move_to` | the emitter: faces, normals, texture space, places on faces, tangents | `mesh_legacy_convert.cc`, `mesh_normals.cc`, `mesh.cc`, `particle.cc` |
| `distribute` | jittered, random and grid (also hexagonal, inverted) over vertices, faces and volume; even, density | `particle_distribute.cc`, `jitter_2d.cc` |
| `System.new`, `step`, `save`, `load` | emission, lifetimes, birth velocity and rotation, Euler, midpoint, RK4, Verlet, subframes, drag, brownian, damping, size and mass, fields, turning | `particle_system.cc` |
| `System.collide` | collisions with moving, turning and bending meshes: swept Newton-Raphson, damping, friction, stickiness, permeability, killing, random parts, particle size | "Collisions" in `particle_system.cc` |
| `frand`, `frand_vec` | the random table of a system | `BKE_particle.h`, `particle.cc` |
| `Texture` | what textures do to a particle, sampled by the caller | `psys_get_texture` |
| `place`, `turn`, `compose`, `axis_angle`, `slerp`, `mat3_to_quat`, `mat4_to_quat`, `mat3_to_quat_legacy` | rotations that round as Blender's | `math_rotation_c.cc`, `math_matrix_c.cc` |


## How close it is

Every compared number equals Blender's, tolerance zero. `tests/oracle/particles_emit.py` makes 28 systems on the monkey mesh (quads and triangles, smooth and flat, a turned and scaled object):

- 14 distributions, 60 to 90 particles each or a grid: place, velocity, birth and death time, size.
- 14 systems of 24 particles run to frame 40, with six frames kept: the same, and alive state; for the eight that turn, rotation and angular velocity too. They cover the four integrators, subframes, a start before frame 1, five rotation modes, no physics, a noisy wind in half frames, and a moving emitter.

`tests/oracle/particles_collide.py` sprays 30 particles at a box that flies past while it turns about two axes, and at a floor that ripples (a shape key), and keeps seven frames up to frame 40. Eight cases cover the four integrators, each collision setting with its random part, dying on contact, particles as large as half a unit, subframes and a start before frame 1. All equal, tolerance zero: place, velocity, rotation, spin, alive state and time of death.

`tests/oracle/cmath.py` checks up to 460 arguments each of `sinf`, `cosf`, `atanf`, `acosf`, `atan2f`, `expf` and `powf`, asked from inside Blender.

Ported but not compared with Blender: `Texture`, fields other than wind (their forces are compared in `base/`), emitters without a UV map, `Mesh.move_to`, `display_percentage`, `show_unborn`, the rotation modes Global X and Y and Object X and Z.

Frame 1 has a trap. When Blender takes it from the point cache, unborn particles have a time, and Verlet skips its first step of Euler for those born before frame 2. This port behaves as if frame 1 was worked out, not read.

## Not ported yet

`step` or `new` refuses these: keyed, boid and fluid physics, hair. Also missing: children, paths, curve guides, particles that act on their own system, adaptive subframes (which only fluids use; the setting has no effect), faces with more than four corners, and an emitter whose modifiers change the topology (hand in the final mesh, as with "Use Modifier Stack").

## Speed

100,000 particles with drag, all flying: 11 ms a frame (`blood bench pkg/sim/particles`, one thread). Blender takes 23 ms for `frame_set` on the same scene and machine, and that includes writing its cache and updating the scene.
