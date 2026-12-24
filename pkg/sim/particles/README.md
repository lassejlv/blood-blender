# sim.particles

Particle systems of Blender 5.3.1 on flat arrays: emission, distribution, Newtonian motion, keyed physics, collisions, force fields between particles, curve guides, hair, children and instances.

```blood
let s = sim.particles.System.new(sim.particles.Settings { count: 500, seed: 3 })?
let w = sim.particles.World { emitter: sim.particles.Mesh.new(positions, face_offsets, corner_verts, sharp, uv)?, matrix }
for frame in 1..251 { s.step(mut w, frame.to_f32()) { at => matrix_at(at) }? }
```

Step through every frame in order from the first, and move `World` (emitter, matrix, fields) on before each step. Objects to bounce off go in `World.colliders`; call `advance` on each with its new vertices before every step after the first. The closure gives the emitter's matrix at a moment between frames, for particles born there.

Hair does not step with the scene. Grow it once, then ask for the paths on every frame:

```blood
let s = sim.particles.System.new(sim.particles.Settings { kind: .Hair, count: 500, child_type: .Interpolated })?
s.grow(mut w)?
s.make_children(w, false)?
let parents = s.paths(mut w, false)?
let children = s.child_paths(mut w, parents, false)?   // children.path(i) is a slice of PathKey
```

The last argument picks the settings of a final render (`render_step`, `rendered_child_count`) over those of the viewport.

| Public | What it does | Blender source |
|---|---|---|
| `Settings`, `Settings.check` | settings with Python's names and defaults, plus the seeds | `DNA_particle_types.h`, `rna_particle.cc` |
| `Mesh.new`, `Mesh.move_to` | the emitter: faces, normals, texture space, places on faces, tangents | `mesh_legacy_convert.cc`, `mesh_normals.cc`, `mesh.cc`, `particle.cc` |
| `distribute` | jittered, random and grid (also hexagonal, inverted) over vertices, faces and volume; even, density | `particle_distribute.cc`, `jitter_2d.cc` |
| `System.new`, `step`, `save`, `load` | emission, lifetimes, birth velocity and rotation, Euler, midpoint, RK4, Verlet, subframes, drag, brownian, damping, size and mass, fields, turning | `particle_system.cc` |
| `System.collide` | collisions with moving, turning and bending meshes: swept Newton-Raphson, damping, friction, stickiness, permeability, killing, random parts, particle size | "Collisions" in `particle_system.cc` |
| `System.sources`, `state_at` | particles as the source of a force field: charge, harmonic, Lennard-Jones and the others; where a particle was at a time. "Self Effect" is an effector that names the system itself (`World.system`) | `psys_get_particle_state`, `effect.cc` |
| `Guide`, `World.guides` | curves that lead particles, hair and children: falloff, tilt, radius, taper, clump, kink | `do_guides` in `particle.cc`, `anim_path.cc` |
| `System.grow`, `hair_matrix`, `Mesh.face_matrix` | hair keys, in the space of the face they grow on | `particle_system_update`, `save_hair`, `psys_mat_hair_to_global` |
| `System.paths`, `on_path` | the paths of the parents: cardinal or B-spline, start and end, random length, fields, guides, rotations | "Path Cache" in `particle.cc` |
| `System.make_children`, `child_paths` | simple and interpolated children, virtual parents, parting, long hair, clump with noise and curve, the kinks curl, radial, wave, braid and spiral, roughness, twist, length, vertex groups (`Groups`), curves as tables (`Curves`) | `particle_distribute.cc`, `particle_child.cc`, `particle.cc` |
| `Target`, `World.targets`, `System.states`, `keyed_at` | keyed physics: other systems as places to pass, loops, timing | `set_keyed_keys`, `do_particle_interpolation` |
| `System.instance`, `path_instance`, `child_state`, `child_size` | where objects go that are drawn in the place of particles, children and hair | `psys_get_particle_state`, `psys_get_particle_on_path`, `object_dupli.cc` |
| `invert` | Eigen's inverse of a matrix, bit for bit | `intern/eigen` |
| `frand`, `frand_vec` | the random table of a system | `BKE_particle.h`, `particle.cc` |
| `Texture` | what textures do to a particle, sampled by the caller | `psys_get_texture` |
| `place`, `turn`, `compose`, `axis_angle`, `slerp`, `mat3_to_quat`, `mat4_to_quat`, `mat3_to_quat_legacy` | rotations that round as Blender's | `math_rotation_c.cc`, `math_matrix_c.cc` |


## How close it is

Every compared number equals Blender's, tolerance zero. `tests/oracle/particles_emit.py` makes 28 systems on the monkey mesh (quads and triangles, smooth and flat, a turned and scaled object):

- 14 distributions, 60 to 90 particles each or a grid: place, velocity, birth and death time, size.
- 14 systems of 24 particles run to frame 40, with six frames kept: the same, and alive state; for the eight that turn, rotation and angular velocity too. They cover the four integrators, subframes, a start before frame 1, five rotation modes, no physics, a noisy wind in half frames, and a moving emitter.

`tests/oracle/particles_collide.py` sprays 30 particles at a box that flies past while it turns about two axes, and at a floor that ripples (a shape key), and keeps seven frames up to frame 40. Eight cases cover the four integrators, each collision setting with its random part, dying on contact, particles as large as half a unit, subframes and a start before frame 1. All equal, tolerance zero: place, velocity, rotation, spin, alive state and time of death.

`particles_fields.py`: five systems of 20 particles that push themselves (charge, two kinds of springs, Lennard-Jones with an effector amount, noise in half frames), one that pushes another with its own pace, and one that flies through eight other fields at once. `particles_hair.py`: nine ways to grow eight hairs, with their keys and paths. `particles_children.py`: 32 sets of 24 to 60 children, every point of every path. `particles_guide.py`: two guides, one a ring, on particles, hair and both kinds of children. `particles_keyed.py`: the matrices of instances on two swarms with children, five keyed systems (loops, timing, both kinds of children) and two kinds of hair. All of it is equal, tolerance zero.

Interpolated children of keyed particles have no rotation of their own: Blender never sets it, and they get that of the last particle drawn before them. `instance` does the same.

`tests/oracle/cmath.py` checks up to 460 arguments each of `sinf`, `cosf`, `atanf`, `acosf`, `atan2f`, `expf` and `powf`, asked from inside Blender.

Ported but not compared with Blender: `Texture`, the taper of a guide, paths with the settings of a final render, emitters without a UV map, `Mesh.move_to`, `display_percentage`, `show_unborn`, the rotation modes Global X and Y and Object X and Z.

Frame 1 has a trap. When Blender takes it from the point cache, unborn particles have a time, and Verlet skips its first step of Euler for those born before frame 2. This port behaves as if frame 1 was worked out, not read.

## Boids

Use `physics_type: .Boids, boids: .Some(sim.particles.Boids {})`. The default rules separate and flock; replace `System.rules` to change their order. `World.objects` supplies targets, `World.flocks` supplies the other systems and `System.wound` transfers damage after a fight. Boid settings and rules come from `boids.cc` and `rna_boid.cc`.

Regenerate `tests/oracle/particles_boids.py` with Blender 5.3.1 `--background --factory-startup --debug-depsgraph-no-threads`. The dormant distance limit makes the animated goal's transform a dependency, and the explicit update after editing rules prevents a stale evaluated state. The fixtures check moving targets, both signs of the boid field, and actual contact on a stationary surface. Climbing a moving attractive surface still diverges from Blender.

## Not ported yet

`new` refuses fluid physics and boid systems with no boid settings. Also missing: hair dynamics (the cloth solver), adaptive subframes (which only fluids use; the setting has no effect), force fields with a texture, lattices, faces with more than four corners, and an emitter whose modifiers change the topology (hand in the final mesh, as with "Use Modifier Stack").

## Speed

100,000 particles with drag, all flying: 11 ms a frame (`blood bench pkg/sim/particles`, one thread). Blender takes 23 ms for `frame_set` on the same scene and machine, and that includes writing its cache and updating the scene.
