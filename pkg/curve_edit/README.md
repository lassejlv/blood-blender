<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# curve_edit

Curves, surfaces, texts and metaballs of the document, ported from Blender 5.3.1.

`evaluate.blood` turns them into geometry for the dependency graph, with the algorithms of `pkg/curves`: bevel, taper and profile, fill, texts along a curve, and metaballs that melt together by name. A curve without thickness gives curves, and a mesh when a modifier needs one. `curve.primitive_bezier_curve_add` hands the evaluator to the registry, so a session needs that operator for curves to show.

The rest are the operators, one file for each group. They work on the splines of the document directly; there is no copy for edit mode.

| File | Operators |
|---|---|
| `add.blood` | `curve.primitive_*`, `surface.primitive_*` |
| `select.blood` | choosing control points |
| `points.blood` | weight, radius, tilt, smoothing, hiding, handles, spline types, cyclic, direction, texture space |
| `splines.blood` | delete, duplicate, split, separate, make segment, subdivide, extrude, add a point, spin |
| `dissolve.blood` | dissolve and decimate, with the curve fitting of `curves.fit` |

Slips of Blender are copied where the result is usable, such as poly splines that Select Similar never finds by type. One is not: smoothing the radius, weight or tilt of the last point of a Bezier spline gives 1.7e38 there, and the value of the point before it here.

## Checks

`parity.json` runs every operator in Blender and here on the same objects and compares everything: points, handles, weights, flags, selection, the active point, names, and the evaluated geometry where a case says `show`. [`oracle.py`](oracle.py) says what a case can hold. `shapes.json` has the splines that cases share.

```sh
tools/parity/parity --from pkg/curve_edit
```

From 1000 faces on Blender orders edges by its number of threads, so the one check that is that large lets them come in any order.

`bfont.blood` is Blender's own font, written by `tools/bfont.py`. Characters it does not have show as boxes, because the fonts Blender falls back on are not part of the program.
