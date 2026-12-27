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
| `surface.blood` | `curves.surface_set`, `snap_curves_to_surface`, `object.curves_random_add`, `object.curves_empty_hair_add` | `curves_ops.cc`, `curves_add.cc` |
| `sculpt.blood` | `curves.sculptmode_toggle`, `sculpt_curves.select_random` | `sculpt_ops.cc` |
| `window.blood` | `sculpt_curves.brush_stroke`, `select_grow`, `min_distance_edit`, `curves.select_linked_pick` | `sculpt_ops.cc`, `select_linked_pick.cc` |
| `draw.blood` | `curves.draw`, with `pkg/curve_fit` | `curves_draw.cc` |
| `pen.blood` | `curves.pen` | `curves_pen.cc` |
| `pkg/physics/hair_curves.blood` | `curves.convert_to_particle_system`, `convert_from_particle_system` | `curves_ops.cc` |
| `stroke.blood`, `brushes.blood` | the brushes Selection Paint, Comb, Snake Hook, Grow/Shrink, Pinch, Smooth, Cut and Delete | `sculpt_brush.cc`, `sculpt_*.cc` |
| `ground.blood` | the brushes Puff and Slide, the surface that hides hair, and hair that collides with it | `sculpt_puff.cc`, `sculpt_slide.cc`, `curve_constraints.cc` |
| `grow.blood` | the brushes Add and Density | `sculpt_add.cc`, `sculpt_density.cc`, `add_curves_on_mesh.cc` |

```blood
let stroke = hair.Stroke.new(hair.Brush { tool: .Comb, size: 120 })
let ground = hair.Ground.of(surface_mesh, "UVMap", ways)              // or hair.Ground {} without a surface
stroke.dab(mut curves, view, object_to_world, ground, mouse, pressure)     // once for each place of the mouse
```

The operators that follow the mouse take what the mouse would say as properties: a view and places in it (`brush_stroke`, `pen`), places in the scene (`draw`), a distance (`select_grow`, `min_distance_edit`) or the number of a curve (`select_linked_pick`). For a window there are `begin_stroke`, `drawn_line`, `Pen.press` and `Pen.drag`, `growth_per_pixel`, `dragged_distance` and `curve_at`.

The selection is in the attributes `.selection`, `.selection_handle_left` and `.selection_handle_right`, on points or curves, as true and false or as strengths. A missing one means that everything is selected.

`python3 pkg/hair/parity.py` writes the shapes and cases. `oracle.py` runs them in Blender, `checks.blood` in the port, and `pkg/hair_check` those that need every node. `window.py` paints with the brushes in a Blender window that exists only in memory; `views.json` holds the views it uses.

## Not compared with Blender

- Custom knots of NURBS curves. They are ported, but Python can neither set nor read them on hair curves.
- After a change of curve type, handles on curves that are not Bezier curves and weights on those that are not NURBS curves. Blender leaves them unset.
- The brush Cut below full strength. Chance decides there which hairs stay, and it hangs on the last bit of a distance.
- Add and Density with the brush as a ball, on a ground of several triangles. Blender visits them in the order of an outside library's search tree, and each takes its random numbers in turn. The checks use one triangle there, and the whole ground with the brush as a circle. Blender's random number is fixed by `fixed_random.c`.
- After Draw, `cyclic` of a new open curve when other curves have that attribute, and a line of two points with the method Refit. Blender reads memory there that was never set.
- The pen's double click, and how far it moves whole points and free handles. A simulated mouse cannot click twice, and says that it was already where it is. `pen_tests.blood` covers both.
- `curves.convert_to_particle_system` for a root whose nearest place on the surface is an edge: it may go to the face on either side.
- From edit to sculpt mode with several objects: Blender leaves the others in edit mode.

## Not ported yet

- The brushes see the hair and its surface as the data has them, not as modifiers change them.
- Drawing on surfaces: a line lies in the plane of the 3D cursor or of the object.
- Hair that `object.curves_empty_hair_add` made does not follow its surface yet. The operator adds Blender's node groups Capture Rest Geometry and Hair Dynamics (`pkg/node_assets`), but these hand the surface along in a bundle on the geometry, and the evaluator in `pkg/geonodes` drops bundles between modifiers.
- `curves.convert_from_particle_system` takes hair that was edited without what the settings do to it (children, kink, length).
