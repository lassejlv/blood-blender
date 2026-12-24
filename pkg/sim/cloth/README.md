# sim.cloth

Blender 5.3.1's cloth and particle hair dynamics, with their collisions. No scenes or objects: a mesh, a matrix and settings go in, positions come out.

```blood
let c = sim.cloth.Cloth.new(mesh, matrix, settings, collision, move groups)?
// each frame: advance the colliders, then
c.step(mesh_now, matrix_now, world, mut effectors, mut colliders)?
let out = c.local_positions(inverse)
```

| File | What it is | Blender source |
|---|---|---|
| `cloth.blood` | `Cloth.new`, `new_hair`, `step`, `step_textured`, `positions`, `local_positions` | `blenkernel/intern/cloth.cc`, `simulation/intern/SIM_mass_spring.cc` |
| `settings.blood` | `Settings`, `Collision`, `Groups`, the five presets | `DNA_cloth_types.h`, `rna_cloth.cc`, `scripts/presets/cloth` |
| `springs.blood` | `Mesh`, and its springs: structural, shear, bending (linear, angular), sewing, internal | `cloth.cc`, `mesh_normals.cc` |
| `solver.blood` | `sim.cloth.solver`: forces, and the implicit step by conjugate gradients | `implicit_blender.cc` |
| `collide.blood`, `contact.blood` | collisions with objects and with itself | `blenkernel/intern/collision.cc`, `math_geom.cc` |
| `hair.blood`, `volume.blood` | `strands`, `move_roots`, hair bending, the grid that hairs share | `cloth.cc`, `hair_volume.cc`, `particle_system.cc`, Eigen |
| `state.blood` | `Cloth.save`, `load` | |

`implicit_eigen.cc` is switched off in Blender's build and is not ported.

## How close it is

Every coordinate of every stored frame has Blender's bits, in 47 scenes of 20 to 60 frames (every third to sixth frame is stored; of the large one every thirteenth, and of the presets the first and the last). Two more, on objects that move and turn, are within 9.4e-8 and 1.7e-7: Blender goes back to object space with Eigen's inverse matrix, and the tests with Blood's. With Eigen's inverse, all their stored frames after the first are equal as well, and in the first Blender returns the mesh untouched.

| Scenes | What |
|---|---|
| `cloth_springs` | hanging from pins with both kinds of bending, every weight group, soft pins, shrinking, a moving object, time scale, dynamic mesh, rest shape, sewing |
| `cloth_volume` | internal springs; pressure with uniform force, target volume, weights, fluid inside and outside; a rope; the presets |
| `cloth_collisions`, `cloth_modes` | a floor, balls, a moving ball, culling and normal modes, impulse clamp, left-out vertices |
| `cloth_self` | a strip that folds up, one and two trees, clamp, left-out vertices, a sewn bag under pressure |
| `cloth_large` | 1,296 vertices on a ball with self collision, where Blender uses threads |
| `cloth_wind` | wind with noise, turbulence, force, vortex, a wall that hides a field, wind on a rope |
| `cloth_hair` | free and stiff hair, a turning head, internal friction, density pressure, a ball, wind |

The folding strip was also run for 250 frames, all equal. That run is not in the repository.

Blender's cloth gives the same result with 1, 2, 3 and 4 threads. A **new** mesh of more than about a thousand vertices does not: Blender numbers its edges by thread, and springs follow that order. `cloth_wind.py` sorts the edges for this reason.

## Things to know

- `Mesh.edges` must be in Blender's order, and `tris` its triangulation (`corner_tris`). Another order is as good a cloth, but not the same bits.
- `quality` counts when the cloth is made, as in Blender. The other settings may change between frames.
- Blender 5.3.1 ignores the rest shape key unless a modifier that makes a new mesh comes before the cloth. This package always uses `Mesh.rest` when it is given; whoever connects it decides.
- Leave out effectors that `sim.effect.relevant` refuses, and make them anew each frame: their noise depends on it.

## Not here, or not compared

- The point cache, which belongs to the document.
- `Solver.external`, `moving_frame`, `keep_line`, `keep_plane` and `edge_wind` are ported, but Blender's cloth does not call them, so nothing has compared them.
- Ropes and hair in **several** fields at once can differ in the last bit, from the order of one sum. Textured fields, colliders with several moving parts and `World.frames` other than 1 are not compared.
- It runs on one thread.

## Speed

One frame of 10,000 vertices at quality 5, on a 4-core cloud machine. Blood is the median of `blood bench -k cloth`, which includes loading the state; Blender is `tests/oracle/cloth_time.py`, one `frame_set`, which includes its scene update.

| | Blood, 1 thread | Blender, 1 thread | Blender, 4 threads |
|---|---|---|---|
| hanging | 117 to 137 ms | 241 ms | 223 to 264 ms |
| on a ball | 722 to 732 ms | 1015 ms | 494 to 642 ms |
| on a ball, with self collision | 974 to 994 ms | 1323 ms | 607 to 608 ms |

With collisions, most of the time goes to the distance between triangles that are near and do not touch. Each pair is worked out on its own, so `Cloth.contacts` and `self_contacts` are the place for threads.
