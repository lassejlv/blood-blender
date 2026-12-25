# sim.softbody

Blender's soft bodies: points tied by springs, pulled to a goal, stepped with Heun's method and a step size that follows the error.

```blood
let body = sim.softbody.Body.from_mesh(move settings, rest, start, edges, face_offsets, corner_verts, tris, groups, matrix)
for each frame { body.step(scene, goals, matrix, colliders, mut fields) }
let points = body.positions()   // world space
```

| Public | What it does | Blender source |
|---|---|---|
| `Settings`, `Groups` | the settings with Python's names and defaults, and the vertex groups | `DNA_object_force_types.h`, `sbNew` |
| `Body.from_mesh`, `from_lattice`, `from_curves` | points and springs: edges, stiff quads, bending, handles | `blenkernel/intern/softbody.cc`, "converters" |
| `Body.step` | one frame: goals, springs, gravity, drag, fields, aerodynamics, collisions with faces, edges and points, self collision, plasticity | `sbObjectStep`, `softbody_step`, `softbody_calc_forces`, `softbody_apply_forces` |
| `Body.save`, `load` | the whole state, to continue bit for bit | |
| `Body.estimate` | centre, rotation and scale that come closest to the motion | `SB_estimate_transform` |
| `Body.positions`, `velocities` | the result | |

## How close it is

Every frame of every case has the same bits as Blender 5.3.1, tolerance zero (`tests/oracle/softbody.py`): 16 mesh cases of 8 to 24 frames with a goal, vertex groups, stiff quads, bending, preloaded and plastic springs, drag and lift, wind with noise, turbulence, a ball bouncing on a floor, a rising floor, edge, face and self collision, a turned and scaled object, a moving object; two curves (10 frames) and a lattice (8 frames). The estimated transform is equal too.

Things Blender does that a caller should know:

- It builds the body on the first frame it *simulates*, so an animated object starts from where it is then, not on the start frame. Pass that frame's matrix and vertices.
- With several colliders Blender adds up their pushes in the order of a hash table. Here the order is the list's.
- With 200 points or more and a field with `noise`, Blender's threads share one random generator, so its own result changes from run to run. Here it does not.

## Speed

20 frames of a hanging sheet of 50 by 50 points, 4-core machine, release build, one thread here. Blender's time is `frame_set` (`tests/oracle/softbody_time.py`).

| Scene | here, 1 thread | Blender, 1 thread | Blender, 4 threads |
|---|---|---|---|
| springs, stiff quads, bending | 1.05 s | 5.62 s | 1.66 s |
| the same with self collision | 4.25 s | 16.5 s | 6.06 s |

## Not here

Threads. Collision collections (leave the others out of the list). The simulation cache.
