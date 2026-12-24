# anim

Blender's animation maths as a leaf package: it takes and returns numbers, matrices and small records, and knows nothing about the document.

Matrices are `[[f32; 4]; 4]`, `m[column][row]`: the bytes of `float[4][4]` in Blender and of `math.Mat4`. `anim.to_mat4` and `anim.from_mat4` convert.

## Files

| File | Ports |
|---|---|
| `math.blood` | blenlib `math_vector*.cc`, `math_matrix_c.cc`, Eigen's 4x4 inverse |
| `rotation.blood` | blenlib `math_rotation_c.cc`, Eigen's `JacobiSVD` for 3x3 |
| `rig.blood` | the records in makesdna `DNA_armature_types.h` and `DNA_action_types.h` |

## Tests

The numbers in `fixtures/` come from the real Blender 5.3.1. To record them again:

```sh
~/blender/blender --background --factory-startup --python pkg/anim/tools/math.py
```
