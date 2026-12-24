# anim

Blender's animation maths as a leaf package: it takes and returns numbers, matrices and small records, and knows nothing about the document.

Matrices are `[[f32; 4]; 4]`, `m[column][row]`: the bytes of `float[4][4]` in Blender and of `math.Mat4`. `anim.to_mat4` and `anim.from_mat4` convert.

## Files

| File | Ports |
|---|---|
| `math.blood` | blenlib `math_vector*.cc`, `math_matrix_c.cc`, Eigen's 4x4 inverse |
| `rotation.blood` | blenlib `math_rotation_c.cc`, Eigen's `JacobiSVD` for 3x3 |
| `rig.blood` | the records in makesdna `DNA_armature_types.h` and `DNA_action_types.h` |
| `fcurve.blood` | blenkernel `fcurve.cc`: keys, samples, finding a key, evaluating |
| `easing.blood` | blenlib `easing.cc` |
| `handles.blood` | the F-curve half of `calchandleNurb_intern` and `BKE_nurb_handle_smooth_fcurve` in blenkernel `curve.cc`, blenlib `math_solvers.cc` |
| `fmodifier.blood`, `noise.blood` | blenkernel `fmodifier.cc`, blenlib `noise.cc` and `noise_c.cc` |
| `keyframe.blood` | animrig `fcurve.cc`, `clean_fcurve` in editors `keyframes_general.cc` |
| `driver.blood` | blenkernel `fcurve_driver.cc` |
| `expression.blood` | blenlib `expr_pylike_eval.cc` |
| `action.blood` | animrig `action.cc`, `evaluation.cc`, and `default_channel_group_for_path` in `keyframing.cc` |
| `nla.blood` | blenkernel `anim_sys.cc`: evaluating a stack, and the values a key needs under it |
| `nla_edit.blood` | blenkernel `nla.cc`: strips, metas, pushing down, tweak mode |
| `armature.blood` | blenkernel `armature.cc` (rest pose), editors `armature_utils.cc`, blenlib `string_utils.cc` (names with a side) |
| `pose.blood`, `pose_blend.blood` | blenkernel `armature.cc` (poses, spaces), animrig `pose.cc` |
| `bbone.blood` | B-Bones in blenkernel `armature.cc`, `equalize_cubic_bezier` |
| `deform.blood`, `dualquat.blood` | blenkernel `armature_deform.cc`, dual quaternions in blenlib |
| `shapekey.blood` | blenkernel `key.cc` |
| `heat.blood`, `heat_cage.blood`, `heat_solver.blood` | editors `meshlaplacian.cc`, `armature_skinning.cc`, `MOD_meshdeform.cc`; the solver stands in for Eigen's SparseLU |
| `constraint.blood`, `constraint_solve.blood`, `constraint_space.blood`, `constraint_eval.blood` | blenkernel `constraint.cc`, makesdna `DNA_constraint_types.h` |
| `constraint_path.blood`, `constraint_shrinkwrap.blood`, `constraint_track.blood` | what those constraints use of blenkernel `anim_path.cc`, `shrinkwrap.cc`, `tracking.cc` |
| `ik_*.blood` | `intern/iksolver`, ikplugin `iksolver_plugin.cc` |
| `splineik.blood` | Spline IK in blenkernel `armature_update.cc` |
| `itasc*.blood` | `intern/itasc`, ikplugin `itasc_plugin.cc` |
| `rig_pose.blood` | the order of a rig: depsgraph `deg_builder_relations_rig.cc`, blenkernel `armature_update.cc` |

## F-curves

```blood
let f = anim.Fcurve { path: "location", index: 2 }
f.insert(1.0, 0.0, anim.KeySettings {}, anim.InsertOptions {})
f.insert(25.0, 4.0, anim.KeySettings {}, anim.InsertOptions {})
let z = f.evaluate(12.5)
```

| Function | What it does |
|---|---|
| `Fcurve.evaluate`, `evaluate_unmodified` | the value at a time, with and without modifiers |
| `Fcurve.insert`, `insert_key`, `delete_at`, `delete_selected`, `drop_keys` | add and remove keys as Blender's keying does |
| `Fcurve.update_handles`, `sort`, `deduplicate`, `update`, `merge_duplicates`, `test_handles` | put things right after keys were moved |
| `Fcurve.clean`, `bake`, `bake_segments`, `bake_modifiers`, `store_samples`, `samples_to_keys` | fewer keys, more keys, or samples |
| `Fcurve.cycle_type`, `find_key`, `split_bezier`, `merge_keys` | the parts other tools build on |
| `Fmodifier.new`, `insert_envelope_point` | modifiers with Blender's defaults |

## Drivers

An expression is parsed once and evaluated without allocating. It is the subset Blender runs without Python; `Driver.compile` gives false for anything else.

| Function | What it does |
|---|---|
| `Expression.parse`, `evaluate`, `uses`, `is_constant` | the expression language |
| `Driver.compile`, `evaluate`, `depends_on_time` | a driver over the values of its variables |
| `transform_channel`, `rotation_difference`, `location_difference` | the numbers a variable reads from matrices |
| `Fcurve.evaluate_driven` | the driver's value through the curve |

## Actions and NLA

Text is compared once: a plan maps every curve to a place in a flat array of values, and playing back writes numbers. Make the plan again when curves, slots, tracks or strips came or went.

```blood
let a = anim.Action {}
let slot = a.add_slot("OB", "Cube")
a.insert_key(slot, "location", 2, "", 1.0, 0.0, anim.KeySettings {}, anim.InsertOptions {}, .None)
let plan = a.plan(slot)
a.evaluate(plan, 12.5, mut values, mut set)
```

| Function | What it does |
|---|---|
| `Action.add_slot`, `remove_slot`, `duplicate_slot`, `find_slot`, `slot_to_assign` | slots, and the one Blender picks when an action is assigned |
| `Action.insert_key`, `bag`, `ensure_bag`, `Channelbag.ensure_curve`, `assign_group`, `remove_group` | keys, curves and groups of a slot |
| `Action.plan`, `evaluate`, `frame_range`, `key_range`, `slot_range` | layers and strips over time |
| `NlaPlan.new`, `NlaData.paths`, `evaluate`, `remap_time` | an NLA stack; the document describes each path with an `NlaProperty` |
| `NlaData.key_values` | what to key so that the stack shows the wanted value |
| `NlaData.push_down`, `enter_tweak`, `exit_tweak`, `validate`, `nla_add_strip`, `nla_make_metas`, ... | editing the stack |

A strip owns its curves; in Blender it refers to them by a number in the action. Blender 5.3 shows neither a second layer nor a layer's mix and influence to Python. The strip tests therefore take their numbers from Blender's own `evaluation_test.cc`, and the mix test from reading `blend_layer_results`.

## Armatures and deformation

A rig is a `[Bone]` and a `[PoseChannel]` with the same indices, parents before children.

```blood
anim.bones_from_edit(mut bones)            // from arm_head, arm_tail and arm_roll
let channels = anim.pose_channels(bones)
anim.pose_evaluate(bones, mut channels)
let d = anim.armature_deform_new(bones, channels, caches, group_names, armature_to_world, target_to_world, anim.DeformOptions {})
anim.armature_deform(d, groups, [], mut co)
```

With constraints, go through the bones one at a time, parents first: `pose_bone_start`, solve the constraints on `pose_mat`, `pose_bone_keep_joint`, `pose_bone_finish`. When nothing moves bones any more, `pose_bone_done` for each, then `bbone_caches`.

| Function | What it does |
|---|---|
| `rest_pose`, `bones_from_edit`, `armature_transform`, `flip_side_name` | armatures at rest |
| `pose_evaluate`, `set_pose_matrix`, `change_rotation_mode`, `blend_pose`, `pose_to_bone`, `bone_parent_space` | poses |
| `bbone_caches`, `bbone_spline_matrices`, `bbone_segment_at` | B-Bones |
| `armature_deform`, `armature_deform_matrices` | linear, dual quaternion, envelopes, masks |
| `shape_keys_evaluate`, `key_weights` | relative and absolute shape keys |
| `heat_weights`, `envelope_weights` | automatic weights |
| `mesh_deform_bind`, `mesh_deform` | the Mesh Deform cage |

Two places differ from Blender on purpose. A part of a mesh that no bone can see gets no heat weights; Blender mostly does the same, and sometimes gives up on the whole mesh. In a dented Mesh Deform cage Blender counts a few points in the dent as inside, depending on its search tree; here the nearest hit decides (6 of 1,800 compared positions).

`blood build anim.timing.main` and `tools/armature_timing.py` time the same rigs here and in Blender.

## Constraints

All 29 types. A constraint is plain settings; what it reads comes in beside it as matrices, paths and meshes.

```blood
let c = anim.new_constraint(.CopyLocation(anim.CopyLocationConstraint {}), false)
c.influence = 0.5
let input = anim.ConstraintInput { targets: [anim.ConstraintTarget { object: anim.ConstraintObject { world } }] }
let stack = [c]
let r = anim.solve_object_constraints(mut stack, [input], owner)   // r.matrix, r.inverse
```

| Function | What it does |
|---|---|
| `new_constraint`, `constraint_kinds` | constraints with Blender's defaults |
| `solve_object_constraints`, `solve_bone_constraints` | a whole stack; IK and Spline IK are left to their solvers |
| `apply_constraint`, `visual_object_channels`, `visual_bone_channels` | Apply Constraint and Apply Visual Transform |
| `constraint_bone`, `constraint_path`, `constraint_mesh_prepare`, `constraint_vertex_group_matrix` | make the inputs |

`set_inverse_pending` makes Child Of and Object Solver store their inverse at the next solve. Shrinkwrap reads marked-sharp faces the wrong way round, as Blender 5.3.1 does. The document undistorts tracking markers and reads the cache, attribute and action data itself.

## Whole rigs and IK

`RigPlan.new(rig, channels)` works out once in which order bones, constraints, IK, Spline IK and B-Bones are evaluated; `plan.evaluate(mut rig, mut channels, mut caches)` runs it for a frame. It uses the standard solver. `pose_with_itasc` is the iTaSC one, for rigs without other constraints. Make the plan again when bones, constraints, targets or chain lengths change.

When two IK chains overlap and the one with the deeper root belongs to an earlier bone, Blender 5.3.1 gives its solvers no order, and the same frame comes out in two or more poses depending on its threads. Here the chain nearer the root is always solved first. `tools/rig.py` leaves such rigs out.

## Not ported

- Driver expressions that need Python.
- Mirrored weights by mesh topology (by position works), editing shape keys, and the Outside option of lattices.
- The key tools of `keyframes_general.cc` other than cleaning: decimate, breakdown, blend to neighbour and the rest of the graph editor's sliders.

## Tests

The numbers in `fixtures/` come from the real Blender 5.3.1. To record them again:

```sh
~/blender/blender --background --factory-startup --python pkg/anim/tools/math.py   # and curves.py, drivers.py, actions.py, nla.py, armature.py, pose.py, bbone.py, deform.py, dualquat.py, shapekey.py, heat.py, heat_cage.py, ik.py, splineik.py, itasc.py, rig.py, and one constraint_*.py for each group of constraints
```

`blood bench pkg/anim` runs the timings.
