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
| `sweep` (caps, scales, miter limit, attributes), `wire` | `curve_to_mesh_convert.cc` |
| `Curves.resample_count`, `.resample_length`, `.resample_evaluated` | `resample_curves.cc` |
| `Curves.points_by_count`, `.points_by_length`, `.points_evaluated`, `frame_rotation` | `node_geo_curve_to_points.cc` |
| `Curves.subdivide` | `subdivide_curves.cc` |
| `Curves.fillet` | `fillet_curves.cc` |
| `Curves.trim` | `trim_curves.cc` |
| `Curves.convert` | `set_curve_type.cc` |
| `Curves.reverse`, `.keep_points`, `.keep_curves`, `.bounds` | `curves_geometry.cc` |
| `curves_of_edges` | `mesh_to_curve_convert.cc` |
| `circle`, `circle_through`, `arc`, `arc_through`, `line`, `line_along`, `quad`, `rectangle`, `parallelogram`, `trapezoid`, `kite`, `quadratic_bezier`, `bezier_curve`, `spiral`, `star` | `node_geo_curve_primitive_*.cc` |
| `Curves.sample` | `node_geo_curve_sample.cc` |
| `sample_uniform`, `sample_at_length`, `interpolate_samples` | `length_parameterize.cc` |
| the `Blend` trait: how each attribute type is mixed | `BKE_attribute_math.hh` |

## How close it is

`fixtures/` holds numbers written by the real Blender 5.3.1 with the scripts in `tools/`, and the tests compare with them.

| What | Largest difference |
|---|---|
| primitives, samples along a curve | 3e-7 |
| deleting points and curves, bounds, mesh edges to curves | none |
| curve to mesh: vertices, edges, faces, corners, attributes | same order, positions 2.4e-7 |
| resample, subdivide, fillet, trim, reverse, convert | same points and handle types, positions 5e-7 |
| evaluated points (custom knots too), Bezier handles, lengths, attributes | none, equal to the last bit |
| tangents | 1.2e-7 |
| normals with tilt | 2.5e-7 (`sin`, `cos` and `asin` round differently) |

The scripts take `SEEDS=300` to look for rare differences without committing the result.

Where Blender 5.3.1 crashes or gives infinite numbers, this does not: one NURBS point with Bezier knots turned into a Bezier curve stays one point, and a miter at a corner that turns back on itself stays as wide as the profile.

`blood bench pkg/curves` and `tools/bench.py` time the same 1000 curves of 8 points on one thread:

| | Blood | Blender |
|---|---|---|
| Catmull-Rom points | 0.36 ms | 0.69 ms |
| Bezier points | 0.19 ms | 0.42 ms |
| NURBS points | 0.50 ms | 0.82 ms |
| resample to 50 points | 1.1 ms | 1.3 ms |
| curve to mesh, 680,000 vertices | 14 ms | 14 ms |

Blender's evaluation times also hold the bounds of the evaluated points, so the first three flatter this port a little.

## Not ported yet

Bevel and extrude of curve objects, NURBS surfaces, metaballs, text. Attributes that hold quaternions, matrices and pairs of integers.
