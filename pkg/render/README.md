<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Rendering

## Orrery: an operator-only scene

`material.new` and `world.new` make standalone data-blocks with the standard Principled or Background shader graphs. Give `source` to duplicate a named data-block with a separate tree. `material.copy` snapshots the active material and its graph in the session; `material.paste` replaces the target slot's material contents, keeping its identity. `cycles.use_shading_nodes` supplies an emission graph for an active light without one. Material slot operations use the active object, with assign, select and deselect in Edit Mode.

From a fresh startup scene, run `out/blood-blender script pkg/render/examples/orrery.jsonl`. The same lines are operator calls for MCP. The last one writes `orrery.png` in the current directory at 1280×800 and 96 samples. For a draft, set `render.resolution_percentage` to 25 and `samples` to 4. For the reference, run `blender -b --python-exit-code 1 -P pkg/render/tools/orrery.py -- orrery-cycles.png`. The Blender script reads the same commands, not the Blood render.

`data.new_shader` creates a reusable `NodeTree`. Give each node a name and a Blender `type`, optional `inputs` and `outputs` keyed by socket identifier, and `settings` for properties like `distribution`. Each link is `[source, output, destination, input]`. `data.new` or `data.set` binds the result with `"node_tree":"NodeTree/Name"` on a material, world or light. For a new mesh use `object.material_slot_add`, then set `material_slots[0].link` to `OBJECT` and `material_slots[0].material` to `Material/Name`. The authoring operator checks node and socket identifiers before inserting the tree. Shading options and external image names are resolved at render time.

## Baking

With a visible mesh active, run `{"op":"object.bake","args":{"type":"EMIT","width":512,"height":512,"samples":4,"filepath":"emission.png"}}`. A camera is not required. `uv_layer` chooses a corner UV map; by default the active one is used. `render.bake` in editor state holds the PNG independently of Render Result. `render.bake(mut context, request, images)` returns the float RGBA buffer including values outside the PNG range. Use one sample for POSITION: Blender accumulates that pass rather than averaging it.

The live `setting.cycles.bake_type` sweep compares all twelve types at one and four samples against the float target of Blender's `object.bake`. The test uses an unwrapped plane under a parented cube and its instance. Use `view_from: "ACTIVE_CAMERA"` to derive the viewing direction from the scene camera. The `use_pass_` switches control color, direct and indirect contributions, diffuse, glossy, transmission and emission. Normal maps support object and tangent space with independent signed axes per channel.

`use_selected_to_active` copies what the other selected objects show onto the active one. The rays start `cage_extrusion` off its surface, or at the object in `cage_object`, and go as far as `max_ray_distance`. `margin_type` paints around the islands with the face across the seam (`ADJACENT_FACES`) or by spreading what is there (`EXTEND`); tangent normals and UVs always spread, as in Blender. `target: "VERTEX_COLORS"` writes the active color attribute of the mesh, on points or corners. Tangent normals use MikkTSpace. Not done: multires baking and painting into an image data-block that is already there. Two habits of Blender 5.3.1 are not copied: a UV bake is black there unless a material reads the map, and `save_mode: "EXTERNAL"` is accepted but ignored in both.

## Compositing

When the scene has compositor effects and `render.use_compositing` is on, `render.render` runs them on the finished passes, and Render Result is what they make of it (`compose.blood`, over `pkg/compositor`). The passes are those of the request and those the view layer has switched on, such as `use_pass_z`. Files the effects read are read before the render starts, and those of File Output nodes are written with it. `Job.publish` does the same for a render in the window.

## Window and MCP

For the four-channel `Vector` pass, request `use_pass_vector` with motion blur off. Previous and next frame displacements use pixel units and divide by the number of surface samples, not the full sample count. This path supports perspective and orthographic cameras.

To link lights or shadows, make the emitter active, select the receiving or blocking geometry and run `object.light_linking_receivers_link` or `object.light_linking_blockers_link` with `link_state` set to `INCLUDE` or `EXCLUDE`. The corresponding `_select` operators select the linked members. Unlink with `object.light_linking_unlink_from_collection` using `collection` and `on`. Linking collections stay outside the scene hierarchy. As in Cycles, each distinct combination of emitters takes one of 64 light or shadow sets.

For simplification culling, enable `use_simplify` and `use_camera_cull` or `use_distance_cull` on the request and opt each object in via `objects`. Camera margins are fractions of the frame; distance margins are in scene units. If both are active, both must reject the object. `use_pixel_jitter` replaces the per-sample reconstruction filter with a Halton offset per render batch.

Shader AOV outputs write the named active view-layer pass. Color passes have four channels including coverage; Value passes have one. The render request also accepts additional `aov_colors` and `aov_values` lists. Read them by name via `Job.read_pass` or the published result's `passes`, like named light groups.

Normal Map, Tangent and Vector Displacement use the UV map's MikkTSpace basis from `geom`. Color attributes decode byte RGB before interpolation and preserve linear alpha. Output selection prefers a Cycles target to an all-renderers fallback, then the active output. For external IES Texture nodes list the `filepath` values in the render or bake operator's `profiles` array. Internal nodes accept IES text as their `profile` setting.

`use_solid` and `use_sky` control the mesh and world contributions independently. For volumes use `volume_bounces`, `volume_biased`, `volume_step_rate` and `volume_max_steps`. The `world` object accepts `volume_sampling` and `volume_step_size`. The `materials` map accepts `volume_sampling`, `volume_step_rate`, `emission_sampling` and `use_bump_map_correction` by material data name. The five `use_pass_volume_` switches are `direct`, `indirect`, `scatter`, `transmit` and `majorant`. Scatter and transmit expose the RGBE-filtered path guiding buffers, not the raw accumulated radiance.

`render.render` can render a region: set `use_border` and normalized `border_min_x`, `border_max_x`, `border_min_y`, `border_max_y` measured from the lower left. Outside the region the full image and its passes are zero. `use_crop_to_border` instead returns only the rectangle. These are request options, independent of window viewport borders. `use_sample_subset` restricts the full sequence to `sample_offset` and `sample_subset_length`; `use_animated_seed` mixes the frame and subframe into `seed`.

Call `render.register(mut registry)` once before constructing `ops.Session`. With an active camera, `session.run(ops.Call { id: "render.render" })` renders the active view layer at its document resolution. Use `run_with_files` for `images` (paths matching the Image Texture nodes) or `write_still: true` plus `filepath`. `render.result(context)` borrows a `core.Value` with `width`, `height`, `samples`, `mime_type` and base64 `data`. `render.result_png(context)` returns the PNG bytes. Render Result is editor state, not a change to the document or undo stack.

For interactive rendering use `render.Job.start(mut context, request, move images)` under `std.tasks.PoolTasks`, then `job.step(1)` between events. `job.progress()` reports samples, total, fraction and state. `job.preview()` gives bottom-up RGBA8, `job.image()` gives scene-linear RGBA, and `job.cancel()` stops further sampling. `job.publish(mut context)` replaces the last Render Result only on success. The synchronous operator uses Blood's deterministic scheduler because the registry accepts only service-free functions.

`prepare` updates the dependency graph and snapshots evaluated meshes, point clouds, hair curves, material slots, parenting, camera, lights and world. A geometry set can contribute meshes, points and strands together. Use `use_strand` to hide hair, `curve_shape` to choose `RIBBONS`, `THICK` or `THICK_LINEAR`, and `curve_subdivisions` for the ribbon tessellation level. Legacy curves still need mesh conversion. Collection instances are not yet expanded. Cycles options absent from the document are operator properties. Default: 16 samples, blue noise, Standard display. The working limit is 16 megapixels. `tools/document.py` builds the Blender reference for the operator test.

With `use_motion_blur`, `render.render` and `Job.start` sample the dependency graph on a private copy of the document over `motion_blur_shutter` frames, positioned at `START`, `CENTER` or `END` by `motion_blur_position`. `render.shutter_curve_preset` records a scene's exposure profile with undo. `frame_map_old` and `frame_map_new` retime the animation. Set object options by name, e.g. `"objects":{"Camera":{"motion_steps":2},"Cube":{"use_deform_motion":false}}`. Mesh deformation needs stable topology. The public `prepare` helper still takes a single snapshot.

`render.render` accepts Cycles bounce limits, `blur_glossy`, sample clamps, `pixel_filter_type`, `filter_width`, `film_exposure`, glass transparency and fast GI. `film_exposure` scales the linear film; `exposure` is a display adjustment in stops. Glass transparency also needs `render.film_transparent` on the scene. Use `world` for `sampling_method` (`NONE`, `AUTOMATIC`, or `MANUAL`), `sample_map_resolution`, `use_shadows` and `max_bounces`. The default is a manual 512-wide map. Set `lights` by light data name, e.g. `{"Point":{"max_bounces":0,"use_multiple_importance_sampling":false},"Area":{"is_portal":true}}`. These options apply to one render, not the document.

Request `use_pass_cryptomatte_object`, `use_pass_cryptomatte_material` or `use_pass_cryptomatte_asset` in `passes`. `pass_cryptomatte_depth` defaults to 6. Each numbered RGBA plane (`CryptoObject00`, `CryptoObject01`, …) holds two ID/coverage pairs. `render.result` publishes their manifests in `metadata`. `Job.read_pass` accepts the numbered names or the switch for all planes together. Light groups on the active layer automatically produce `Combined_<name>` RGB planes. `tools/lightgroups.py` regenerates both reference planes; the live matte checks compare the four bytes of each ID separately so that small float bit patterns cannot disappear inside a color tolerance.

`Render.passes` takes view-layer property names such as `use_pass_normal` and `use_pass_z`. `Job.read_pass` returns the matching bottom-up float buffer. Published `render.result.passes` uses Blender's pass names, with `channels` and base64 little-endian f32 `data` per entry. Layer sample counts can override the scene limit, be bounded by it, or be ignored. `render.swap_dimensions` swaps X and Y. The generated registry picks up both operators through `tools/wire/wire`.

## Materials

`render.Library` implements `trace.Materials` with `shade` programs. Build a material with `Library.tree` for a `core.NodeTree`, or `Library.compile` for a `shade.Graph`. Add materials in shader-slot order, then assign `scene.shaders = library.shaders()`. `combined` returns scene-linear premultiplied RGBA in a `pixels.Buffer`. `display` and `png` produce straight display pixels, Standard or Raw, with exposure in stops.

`Image.png` decodes a PNG texture. Add the image to `Library.images` under the name in the image node's `image` setting before compiling. Flat, blended box, sphere and tube image projections and equirectangular and mirror-ball environments use `pixels.interp`. The live checks exercise all 72 projection, interpolation and extension combinations on a tilted surface and a world. Byte sRGB textures are decoded after interpolation, as in Cycles. Ray Portal BSDF can continue a path from another position and direction and reports portal depth to Light Path. No UDIM, texture mipmaps, OSL, or nested image-driven coordinates..

Ambient Occlusion, Bevel and Raycast run against the render BVH. AO supports both outputs, inside rays and object-local queries. Bevel samples the current object's triangles with the Cycles cubic radius distribution and combines their normals. Raycast shares one hit across its five built-in outputs, with optional object-local traversal. Dynamic sampled-attribute sockets and probe-to-probe inputs are not supported. `tools/shaders.py` tests the nodes on a cube with a smaller occluder. These nodes need a render context and are not available in standalone `shade` programs.

## Compare an actual Blender scene

```sh
blood build render.main -o /tmp/render
~/blender/blender -b --python-exit-code 3 -P pkg/render/tools/scene.py -- /tmp/still 640 48
/tmp/render /tmp/still /tmp/still/blood.png
```

The exporter creates `still.blend`, evaluates the geometry, writes the shader graphs, and renders `cycles.png` and `cycles.f32` in Blender 5.3.1. The Blood executable reads only the scene, graphs and textures, not Blender's result. It writes a PNG and a scene-linear `.f32` sidecar. The fixture is the same script at its default 48×30, 16 samples. `blood test pkg/render` compares all RGBA channels against the EXR values (RMS <2e-5, maximum <1e-3 for accumulated glossy paths). The exported folder is a trusted test input, not a `.blend` reader.

`tools/parity/parity --from pkg/render` checks the document and shader paths. Run `blender -b -P pkg/render/tools/shaders.py` to regenerate the shader **inputs** under `inputs/`. The oracle rebuilds each graph in Blender, checks that its serialized inputs still agree, and compares the render against the unmodified scene for effect. Linear passes allow 1e-4 absolute plus 2e-5 relative error per channel and 2e-5 RMS; byte output allows one code value. `tools/refraction.py` captures the first samples on shared diagonals and a glass exit touching the floor, where tiny coordinate differences can change which triangle is hit.
