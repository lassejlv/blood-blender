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
| `text/` | `font.*`: typing, the cursor and selection, styles, case, the clipboard, boxes and font files |
| `ball.blood` | `mball.*`: choosing, copying, deleting and hiding elements |

Some operators take from their properties what Blender takes from the mouse or a popup: `curve.select_linked_pick` and `curve.shortest_path_pick` the spline and point, `font.selection_set` the place that was clicked, `font.text_insert_unicode` the number of the character, and `font.unlink` works on the regular font of the active text.

Slips of Blender are copied where the result is usable, such as the way round a closed curve that Pick Shortest Path takes, which is not always the shorter one, poly splines that Select Similar never finds by type, or Toggle Case, which makes the selection small when the text has a letter from a to z in it and capital when it has none, so doing it twice does not go back. One is not: smoothing the radius, weight or tilt of the last point of a Bezier spline gives 1.7e38 there, and the value of the point before it here.

Not ported: `curve.draw`, `curve.pen`, and showing control points, handles and the text cursor in the 3D view in edit mode.

## Checks

`parity.json` runs every operator in Blender and here on the same objects and compares everything: points, handles, weights, flags, selection, the active point, names, and the evaluated geometry where a case says `show`. [`oracle.py`](oracle.py) says what a case can hold. `shapes.json` has the splines that cases share.

Seven operators need a window in Blender: the clipboard, the mouse or a popup. [`window.py`](window.py) runs those in a Blender on a screen in memory (`xvfb-run`), and moves the mouse and types there.

```sh
tools/parity/parity --from pkg/curve_edit
```

From 1000 faces on Blender orders edges by its number of threads, so the one check that is that large lets them come in any order.

`bfont.blood` is Blender's own font, written by `tools/bfont.py`. Characters it does not have show as boxes, because the fonts Blender falls back on are not part of the program.
