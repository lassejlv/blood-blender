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

## Not ported

- Driver expressions that need Python.
- The key tools of `keyframes_general.cc` other than cleaning: decimate, breakdown, blend to neighbour and the rest of the graph editor's sliders.

## Tests

The numbers in `fixtures/` come from the real Blender 5.3.1. To record them again:

```sh
~/blender/blender --background --factory-startup --python pkg/anim/tools/math.py   # and curves.py, drivers.py
```

`blood bench pkg/anim` runs the timings.
