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

## Not ported

- Driver expressions that need Python.
- The key tools of `keyframes_general.cc` other than cleaning: decimate, breakdown, blend to neighbour and the rest of the graph editor's sliders.

## Tests

The numbers in `fixtures/` come from the real Blender 5.3.1. To record them again:

```sh
~/blender/blender --background --factory-startup --python pkg/anim/tools/math.py   # and curves.py, drivers.py, actions.py, nla.py
```

`blood bench pkg/anim` runs the timings.
