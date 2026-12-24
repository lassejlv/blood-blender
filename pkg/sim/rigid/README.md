# sim.rigid

Rigid bodies as Blender 5.3.1 simulates them: a port of the parts of Bullet 3.07 that Blender reaches, and of `rigidbody.cc` around it. Blender builds Bullet with double precision and without SIMD, so everything here is plain f64; poses become f32 only on the way out, as in Blender.

```blood
let r = sim.rigid.Rigid.new(sim.rigid.Settings {}, bodies)?
r.step(sim.rigid.Frame { matrices, deformed: [] }) { body, place, speed => math.Vec3.ZERO }?
let p = r.pose(0)
```

| Public | What it is | Blender |
|---|---|---|
| `Settings` | gravity, frame rate, speed, substeps, solver iterations, split impulse | `RigidBodyWorld` |
| `BodyInput`, `CollisionShape` | one body with its mesh and settings, Blender's defaults | `RigidBodyOb` |
| `Rigid.new` | builds the world | `rigidbody_update_simulation(rebuild)` |
| `Rigid.step` | one frame; the closure answers what force fields do, once every substep | `BKE_rigidbody_do_simulation` |
| `Rigid.pose`, `Pose.matrix`, `is_moved` | where the body is, as location and quaternion or as `object_to_world` | `BKE_rigidbody_sync_transforms` |
| `velocity`, `angular_velocity`, `is_asleep` | | `btRigidBody` |
| `Rigid.save`, `Rigid.load` | the whole state as bytes | |

`matrices` holds every body's `object_to_world` as its animation has it: animated ("kinematic") bodies follow it through the substeps, the others take their size from it. A child of a `Compound` is a body with `parent` set, as in Blender.

## How close it is

Equal to Blender to the last bit of the f64 transforms inside Bullet, in every frame that was compared. The tests read `tests/data/rigid_*.fix`, made by `tests/oracle/rigid_*.py`, and allow no difference.

| Fixture | Scenes | Frames |
|---|---|---|
| `rigid_contacts` | free fall; box, sphere, capsule, cylinder, cone and hull on a floor | 48 to 60, every one compared |
| `rigid_meshes` | seven shapes on a hilly mesh, a moving torus on box, hull, sphere and torus, compounds, animated bodies, sizes, margins, a deforming mesh | 40 to 60, every second |
| `rigid_world` | a stack of 8 (120 frames), 14 dominoes (150), a pile of 42 mixed bodies (120), sleeping, friction and restitution, split impulse, collections, locked axes | every third to twentieth |

Two things can still part a long run from Blender's:

- **The C library.** `trig.blood` gives the bits of glibc 2.39's `sin`, `cos`, `asin`, `acos`, `atan2` and `pow` on a processor without fused multiply-add. With it, glibc rounds about one result in a thousand differently. No scene above notices.
- **Addresses.** Bullet's tree of boxes compares the addresses of its nodes when it tidies itself. Here a node made later counts as the lower address, which holds in the scenes above but depends on Blender's allocator.

## Not here

- Constraints: they come next.
- Changing a body's settings in the middle of a run. Blender starts the simulation again after most of them.
- Convex decomposition and a plane shape: Blender 5.3.1 has neither (`intern/rigidbody` offers a convex hull only).

## Licence

Bullet's zlib licence is in `LICENSE-BULLET`; `trig*.blood` and `pow_tables.blood` come from glibc (LGPL 2.1 or later).
