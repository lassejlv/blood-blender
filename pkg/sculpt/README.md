<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Sculpt

The brush circle uses pixels. `sculpt.brush(context).size` is the **diameter**
in Blender 5.3. Use `sculpt.set_size(mut context, diameter)` for F,
`sculpt.set_strength(mut context, strength)` for Shift-F and
`sculpt.circle_radius(context)` for drawing. `brush.scale_size` changes both
the pixel and scene diameters.

## Window

Run `sculpt.sculptmode_toggle` on an active mesh. Keep the surface between
drags. Rebuild it after undo, redo, swapping objects or any external edit.

```blood
let surface = sculpt.prepare(c)?
let options = sculpt.Settings {
    tool: .Draw, brush: sculpt.brush(c), radius: object_radius, view: toward_eye
}
let live = sculpt.begin(mut c, options)?
```

On button down and each move, supply a point and view direction in object
space. For Grab continue projecting onto the plane through the first hit
even if the cursor leaves the object. Do not run other operators during a drag.

```blood
let sample = sculpt.stroke.Sample { mouse: pixel_xy, location: hit, pressure }
if sculpt.drag(mut c, mut surface, mut live, sample) {
    // Read changed positions and normals at surface.updated, faces at surface.updated_faces.
}
let committed = sculpt.finish(mut c, mut surface, move live, cancel)
```

`finish` takes the whole drag back on cancellation. Otherwise the undo stack
holds one position snapshot for the stroke, not one per pointer event. Use
`.Plane` for Flatten, `.Smooth` for Shift, `.Invert` in `mode` for Ctrl. Clay
Strips uses a plane offset (e.g. `0.25`); both plane tools need motion.

For ordinary solid meshes, use `renderer.patch_surface(mut view_mesh,
mesh.positions, surface.normals, surface.face_normals, surface.faces.span(),
surface.updated)` before drawing. Bump the geometry revision when the stroke
ends, when patching fails or when `surface.topology_changed` is true.

`sculpt.dynamic_topology_toggle` triangulates the active mesh. Re-run `prepare`
after toggling. `resolution` in `Settings` and `sculpt.detail_flood_fill` is
edges per object-space unit. Dyntopo strokes take a full undo snapshot and
rebuild the spatial index on connectivity changes. Splitting and collapsing
currently convert a complete BMesh, so they do not have the fixed-topology
benchmark's latency. A flood is bounded to 24 passes and 250,000 changes.
For a voxel remesh use the registered `object.voxel_remesh` in Sculpt Mode.

With an active Multires modifier, the joined grid mesh in `surface.grid`
is the preview target instead of the coarse mesh. `finish` reshapes the
stored displacement grids only on release. Read `surface.grid.positions`
when `surface.limit` is nonempty. The Displacement Eraser and Smear brushes
require a sculpt level. Mask painting and persistent Layer on the grid
are not supported; mask the base first. Multires and dynamic topology are
mutually exclusive.

## Recorded dabs

The operator accepts **already spaced** samples, just as Blender's exec path
does. No view, ray cast or screen projection is needed. For example, after
entering sculpt mode on a unit sphere, send the following operator and args:

```json
{"op":"sculpt.brush_stroke","args":{"settings":{"tool":"GRAB","mirror":1,"radius":0.4,"brush":{"strength":0.75}},"stroke":[{"location":[0.6,0,0.8]},{"location":[0.75,0,1.2]}]}}
```

To resample pointer data in other paint modes use `sculpt.stroke.Stroke.feed`
and consume the appended `Dab`s; no document or mesh is required. For custom
falloffs or tablet response supply initialized `pixels.curve.Mapping`s in
`sculpt.stroke.Curves`. `sculpt.stroke.symmetry` returns mirror and radial
passes. The X, Y and Z mirror bits are 1, 2 and 4.

`paintcurve.new`, `paintcurve.add_point`, `paintcurve.select` and
`paintcurve.delete_point` edit the current curve. `paintcurve.draw` projects
the curve through `projection` and accepts the same `settings` as a stroke.
Supply the view's `width`, `height` and object-to-clip `matrix`; screen
coordinates are measured from the bottom left. The window can edit the
handles with `paint_curve` and `save_curve`. `curve_dabs` exposes the resampled
points to other painting modes without requiring an object.

Palettes, stencils and the current paint curve are saved as scene properties
for undo; they are not standalone `.blend` data-blocks. Set the current
`brush.color` before `palette.color_add`. `palette.extract_from_image`
accepts `image_name` and `pixels` (sRGB triples). For `brush.stencil_fit_image_aspect`
use `set_stencil` to provide the image aspect, texture scale and repeats.

## Brush assets

`brush.asset_activate` accepts a document brush, an Essentials name such as
`Brush/Clay Strips`, or `filepath` plus an optional brush name from an
existing `.blend`. `active_settings(context)` returns the current preset
with the edited size and strength. An otherwise default `sculpt.brush_stroke`
uses this preset. Run Blender with `-b --factory-startup -P
pkg/sculpt/essentials.py` to regenerate the bundled numeric settings and
descriptions from its sculpt Essentials file. Textures and curves attached
to Blender's assets are not bundled.

`brush.asset_save_as`, `brush.asset_save`, `brush.asset_edit_metadata`,
`brush.asset_load_preview`, `brush.asset_revert` and `brush.asset_delete`
operate on the document library. An explicit `filepath` for Save, Save As
or Edit Metadata exports a native brush `.blend` through `run_with_files`.
Load Preview reads an image; the saved preview is RGBA with Blender's
8-bit premultiplication. The writer exports the common sculpt parameters,
not arbitrary sub-data-blocks. Catalog names are embedded but there is no
external catalog index, online download or automatic library discovery.
Delete never removes an external file.

## Verification

Run `tools/parity/parity --from pkg/sculpt` on Linux with Blender 5.3.1,
`xvfb-run`, `faketime` and `libfaketime`. The asset, metadata and paint
curve oracles read Blender's DNA with the official v5.3.1
`tools/modules/blendfile.py`. The loader looks under `~/blender-src` first,
then `~/blender` (the status workflow verifies and installs just that module).

Only the mask initialization oracle sets a child process's clock. Blender
seeds `mask_init` with integer `steady_clock` seconds, and exposes no seed
argument. The child checks that `time.monotonic()` equals the case seed
before calling the operator. Both disconnected grids, all mask elements
and both seeds are compared exactly for all three modes. `sculpt.optimize`
is checked via Blender's geometry-update notification and the single-use
tree invalidation in `rebuild_if_tagged`, with unchanged positions.

The brush oracle uses Blender
5.3.1 on a virtual display because `RegionView3D.update()` for the top-down
view crashes in background mode. It compares all three coordinates of every vertex, including
those outside the brush. The f32 comparisons allow `1e-6` absolute and relative
for interpolation, normalization and screen-to-object conversion; some
checks allow `2e-6` absolute for repeated conversions or integration. Mode and
diameter comparisons are exact. To time one dab including the normal update
and tree refit, run `blood bench pkg/sculpt/brush_bench.blood`.
