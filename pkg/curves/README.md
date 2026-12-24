<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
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
| `sinf`, `cosf`, `sincosf`, `tanf`, `asinf`, `acosf`, `atanf`, `atan2f` | glibc 2.39, which Blender calls |
| `sample_uniform`, `sample_at_length`, `interpolate_samples` | `length_parameterize.cc` |
| the `Blend` trait: how each attribute type is mixed | `BKE_attribute_math.hh` |

### Curve and surface objects (`curves.legacy`)

For a NURBS spline set the row-major control net and call `Nurb.update_knots()`. For a Bezier spline populate both handles, then call `Nurb.calc_handles(.Curve)` when automatic handles need updating. Use `c.mesh_from(c.evaluate(false).disps)` for a mesh, or `c.to_curves()` when `!c.becomes_mesh()`.

| Functions | From |
|---|---|
| `calc_knots`, `Nurb.update_knots`, `.make_curve`, `.make_faces`, `.length`, `.switch_direction`, `.calc_handles`, `.detect_handle_types`, `calc_handle`, `bezier_points`, `Curve.bevel_lists` | `curve.cc` |
| `Curve.bevel_shape`, `Profile.preset`, `.segments`, `.table`, `table_at_length`, `position_weights` | `curve_bevel.cc`, `curveprofile.cc`, `key.cc` |
| `Curve.evaluate`, `.fill_outlines`, `.bevel_range`, `.as_bevel_object`, `.as_taper`, `taper_at`, `scan.ScanFill`, `triangulate_outlines` | `displist.cc`, `scanfill.cc`, `delaunay_2d.cc`, `math_boolean.cc` |
| `Curve.mesh_from`, `.to_curves`, `.becomes_mesh`, `calc_edges` | `mesh_convert.cc`, `curve_legacy_convert.cc`, `displist.cc`, `mesh_calc_edges.cc` |
| `fit.segment`, `decimate`, `dissolve_span` | `curve_fit_cubic.c` of `curve_fit_nd`, `curve_decimate.cc`, `editcurve.cc` |
| `Curve.path`, `Path.at`, `.length`, `Curve.deform`, `.deform_point`, `quat_apply_track`, `vec_apply_track` | `anim_path.cc`, `curve_deform.cc`, `math_rotation_c.cc` |

### Metaballs (`curves.meta`)

| Functions | From |
|---|---|
| `Element.new`, `primitive`, `transform`, `center_median`, `center_bounds`, `center_box`, `split_name`, `same_family`, `is_basis`, `mother`, `family` | `mball.cc`, `mball_edit.cc`, `object_add.cc`, `string_utils.cc` |
| `Field.new`, `.value`, `polygonize`, `calc_edges` | `mball_tessellate.cc`, `mesh_calc_edges.cc` |

Pass elements in scene order, omitting objects with a zero-scale parent. `polygonize` returns mesh and normals. From 1,000 faces, Blender's edge ordering depends on thread count; the default here and in `legacy` matches Blender with eight threads. `meta` also accepts a smaller `edge_maps`.

### Fonts and text (`curves.font`, `curves.text`)

Pass font bytes to `font.text_font` and put the result in `text.Fonts.fonts`. The second argument is `true` only for Blender's built-in Bfont; register fallback files in order using `font.fallback_files` and `Stack.add`. `Text` takes Unicode code points (`chars_of`), optional per-character styles, and text boxes. `Text.to_curves` lays out the text and returns the contours. Call `TextCurves.settle_handles` only to reproduce conversion to an editable curve.

| Functions | From |
|---|---|
| `font.read`, `Font.metrics`, `.units`, `.glyph_of`, `.instance`, `.load`, `slot_curves`, `outline_curves` | `blf_font.cc`, `blf_glyph.cc`, FreeType's Type 1, TrueType, CFF and WOFF readers |
| `font.text_font`, `TextFont.ensure`, `.place`, `Stack.add` | `vfontdata_freetype.cc`, `vfont.cc`, `blf_font.cc` |
| `Text.layout`, `.outlines`, `.to_curves`, `.move_cursor`, `.index_at`, `Edit.selection`, `.clamp`, `no_width` | `vfont_curve.cc`, `vfont.cc` |
| `path_scale`, `Path.from_curve`, `.lengths`, `.at`, `TextCurves.settle_handles`, `.object` | `anim_path.cc`, `curve_convert.cc`, `curve.cc`, `displist.cc` |

To mesh the text directly, use `let obj = t.to_curves(mut fonts).object()`, set `obj.extrude` and `obj.bevel_radius`, then call `obj.mesh_from(obj.evaluate(false).disps)`. The curve object groups holes by character and material, so overlapping letters fill independently.

Text objects in 5.3.1 place glyphs in string order, even for Hebrew and Arabic. The port follows that behavior, including stacking combining marks and applying `CharStyle.kern` in fortieths of a glyph's width. It does not apply bidirectional reordering, OpenType shaping or automatic pair kerning.

## How close it is

`tools/parity/parity --from pkg/curves` compares the five object types live against Blender. `fixtures/` holds numbers written by the real Blender 5.3.1 with the scripts in `tools/`, and the tests compare with them.

The committed curve fixtures use zero numeric tolerance for positions, handles, frames, lengths, attributes and mesh order, including 87 surface objects and 312 bevel, taper and fill cases. Metaballs compare 3,308 faces directly, plus counts and hashes of 273,031 faces in 172 families. Regenerate from the repository root with `blender -t 8 --background --factory-startup --python pkg/curves/tools/NAME.py`.

Text tests compare contour positions and hashes for 260 layouts including accents, Hebrew, Arabic, multiline boxes and text on paths. Small test fonts are in `fixtures/fonts`. Testing Blender's own fonts also requires `BLENDER_SOURCE` (default `~/blender-src`) and `BLENDER_DATAFILES` (default `~/blender/5.3/datafiles`); those cases log a skip if the font files are absent.

That takes the C library's own rounding, so `libm.blood` has the algorithms of glibc 2.39 for `sinf`, `cosf`, `tanf`, `asinf`, `acosf` and `atan2f`, compared with the real ones on 1.2 million inputs. The fixtures come from an x86-64 Linux with that library; Blender on another system can differ from them in the last bit.

`operations.py`, `sweep.py` and `keep.py` take `SEEDS` to look for rare differences without committing the result.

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

Quaternion/matrix/integer-pair attributes, shape keys and pre-tessellation modifiers, old tube element types and metaball lattice deformation. WOFF2 collections and multiple-master Type 1 fonts are unsupported. Legacy profile presets, path weights, custom surface knots, handle detection and deform-without-rotation lack direct Blender fixtures.
