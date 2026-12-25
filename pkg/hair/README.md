<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# hair

Hair curves (the `Curves` object): editing them and attaching them to a surface, ported from Blender 5.3.1.

| File | Operators | From |
|---|---|---|
| `selection.blood` | `curves.select_all`, `select_random`, `select_ends`, `select_linked`, `select_more`, `select_less`, `set_selection_domain` | `curves_selection.cc` |
| `cut.blood` | `curves.duplicate`, `split`, `delete`, `separate` | `curves_edit.cc`, `separate.cc` |
| `extrude.blood` | `curves.extrude` | `curves_extrude.cc` |
| `operators.blood` | `curves.tilt_clear`, `cyclic_toggle`, `curve_type_set`, `switch_direction`, `subdivide`, `handle_type_set`, `add_circle`, `add_bezier` | `curves_ops.cc` |
| `attributes.blood` | `curves.attribute_set` | `curves_attribute_set.cc` |
| `surface.blood` | `curves.surface_set`, `snap_curves_to_surface`, `object.curves_random_add` | `curves_ops.cc`, `curves_add.cc` |
| `sculpt.blood` | `curves.sculptmode_toggle`, `sculpt_curves.select_random` | `sculpt_ops.cc` |

| `stroke.blood`, `brushes.blood` | the brushes Selection Paint, Comb, Snake Hook, Grow/Shrink, Pinch, Smooth, Cut and Delete | `sculpt_brush.cc`, `sculpt_*.cc`, `curve_constraints.cc` |

```blood
let stroke = hair.Stroke.new(hair.Brush { tool: .Comb, size: 120 })
stroke.dab(mut curves, view, object_to_world, mouse, pressure)     // once for each place of the mouse
```

The selection is in the attributes `.selection`, `.selection_handle_left` and `.selection_handle_right`, on points or curves, as true and false or as strengths. A missing one means that everything is selected.

`python3 pkg/hair/parity.py` writes the shapes and cases. `oracle.py` runs them in Blender, `checks.blood` in the port. `window.py` paints with the brushes in a Blender window that exists only in memory; `views.json` holds the views it uses.

## Not compared with Blender

- Custom knots of NURBS curves. They are ported, but Python can neither set nor read them on hair curves.
- After a change of curve type, handles on curves that are not Bezier curves and weights on those that are not NURBS curves. Blender leaves them unset.

- The brush Cut below full strength. Chance decides there which hairs stay, and it hangs on the last bit of a distance.

## Not ported yet

The brushes Add, Density, Slide and Puff. The other brushes see the hair as the data has it, not as modifiers change it, find the hair behind a surface too, and do not collide with the surface. `sculpt_curves.brush_stroke`, drawing, the pen, picking with the mouse, conversion from and to particle hair, and `object.curves_empty_hair_add`.
