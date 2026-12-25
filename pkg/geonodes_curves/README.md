<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# geonodes_curves

Geometry nodes over curves and text, ported from Blender 5.3.1 for the evaluator in [geonodes](../geonodes/README.md). The curve maths is in [curves](../curves/README.md).

`python3 pkg/geonodes_curves/parity.py` writes `parity.json` and `shapes/`, and `tools/parity/parity --from pkg/geonodes_curves` compares every node with the real Blender. The short ways to write test trees are in `pkg/geonodes_mesh/cases.py`.

| File | Nodes |
|---|---|
| `inputs.blood` | Curve Handle Positions, Curve Length, Curve Tangent, Curve Tilt, Curve of Point, Endpoint Selection, Handle Type Selection, Is Spline Cyclic, NURBS Order, NURBS Weight, Offset Point in Curve, Points of Curve, Spline Length, Spline Parameter, Spline Resolution |
| `setters.blood` | Set Curve Normal, Radius and Tilt, Set Handle Positions and Type, Set NURBS Order and Weight, Set Point Radius, Set Spline Cyclic, Resolution and Type |
| `primitives.blood` | Arc, Bézier Segment, Curve Circle, Curve Line, Quadratic Bézier, Quadrilateral, Spiral, Star |
| `edits.blood` | Fillet Curve, Resample Curve, Reverse Curve, Subdivide Curve, Trim Curve |
| `surfaces.blood` | Curve to Mesh, Curve to Points, Fill Curve |
| `to_curves.blood` | Construct Curves, Mesh to Curve, Points to Curves |
| `sample.blood` | Sample Curve |
| `interpolate.blood` | Interpolate Curves |
| `text.blood` | String to Curves, Font |
| `pencil.blood` | Curves to Grease Pencil |
| `deform.blood` | Deform Curves on Surface |

Every node counts as done. What the checks leave out on purpose:

- Blender crashes when it trims NURBS curves with matrices on their points, when it sweeps a profile along smooth curves with them, and when only the remainder of String to Curves is read in a mode other than Truncate.
- Blender reads or leaves memory that nothing wrote: Points of Curve on curves has one entry too many, a varying "Relative" of Curve Handle Positions on curves, and the handles and weights that Set Spline Type adds.
- Mixing matrices goes over Euler angles and an arc cosine, so test rotations stay away from the poles and from each other.
- Curves to Grease Pencil loses the transform of an instance, because a layer of `core.GreasePencil` has none.
- Deform Curves on Surface needs a surface with the attribute `rest_position`. The object setting "Add Rest Position" that makes it is not ported.
