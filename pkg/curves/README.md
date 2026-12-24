# curves

Curves, surfaces, metaballs and text for Blood Blender, ported from Blender 5.3.1. It knows nothing about the document: everything goes in and out as flat arrays laid out as Blender does.

```blood
let e = c.evaluate()                          // offsets and NURBS bases, once
let points = c.evaluated_positions(e)
let tangents = c.evaluated_tangents(e, points)
let normals = c.evaluated_normals(e, tangents)
```

## What is here

| Functions | From |
|---|---|
| `Curves`, `Mesh`, `Attribute` | `DNA_curves_types.h`, `BKE_curves.hh` |
| `Curves.evaluate`, `.evaluated_positions`, `.evaluated_tangents`, `.evaluated_normals`, `.evaluated_lengths`, `.interpolate`, `.calculate_auto_handles`, `.calculate_aligned_handles` | `curves_geometry.cc` |
| `poly_tangents`, `normals_minimum`, `normals_z_up` | `curve_poly.cc` |
| `catmull_basis`, `catmull_interpolate` | `curve_catmull_rom.cc` |
| `bezier_positions`, `bezier_insert`, `auto_handles`, `aligned_handle`, `set_handle_position` | `curve_bezier.cc` |
| `nurbs_knots`, `nurbs_custom_knots`, `nurbs_basis`, `nurbs_interpolate` | `curve_nurbs.cc` |
| `sample_uniform`, `sample_at_length`, `interpolate_samples` | `length_parameterize.cc` |
| the `Blend` trait: how each attribute type is mixed | `BKE_attribute_math.hh` |

## How close it is

`fixtures/` holds numbers written by the real Blender 5.3.1 with the scripts in `tools/`, and the tests compare with them.

| What | Largest difference |
|---|---|
| evaluated points, Bezier handles, lengths, attributes | none, equal to the last bit |
| tangents | 1.2e-7 |
| normals with tilt | 2.5e-7 (`sin`, `cos` and `asin` round differently) |

## Not ported yet

Curve to mesh, resampling, fillet, trim, subdivide and reverse, bevel and extrude of curve objects, NURBS surfaces, metaballs, text. Attributes that hold quaternions, matrices and pairs of integers.
