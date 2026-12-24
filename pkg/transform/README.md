# Transform

The registry exposes Blender's `transform.*` operators. Values are final redo values: distances in scene units, angles in radians, and scale as three factors. For example, an explicit X rotation about the origin uses `{"value":0.4,"constraint_axis":[true,false,false],"center_override":[0,0,0]}`. As in Blender's 3D editor, an unconstrained rotate uses the negative orientation axis. A move or resize with final values does not mask them a second time.

`transform.evaluate` takes world-space elements and produces changes from the original coordinates. `transform.execute` is the document adapter. Object transforms account for parents and locks. Edit meshes use `.select_vert` and `.hide_vert`; curves use control-point and handle selection. `transform.scene.instances` enumerates instances without duplicating data. `transform.scene.set_bone` provides a posed frame for bone parenting.

Until core has armature and sequencer stores, `transform.set_bones`/`bones` and `transform.set_strips`/`strips` use typed records in the active object's and scene's custom properties. The bone records are edit endpoints and display widths, not a rig evaluator. The strip records model timing, channels and selections, not media or effects.

## Window integration

1. Supply cached region matrices with `transform.set_projection`. `transform.scene.set_view` alone is enough for a view orientation. `transform.scene.basis` reads the selected builtin or custom orientation.
2. Start `transform.from_gizmo` or `transform.Drag.begin` with the initial mouse and pivot in region pixels (Y up), the world units per pixel at that depth, and the local axes. Keep the unmodified elements for the entire drag.
3. Feed `.motion`, `.lock(axis, plane)` and `.key`. Repeated locks cycle between starting axes, local axes and free movement. `precise` slows new motion, `step` sets increment snapping. Use `transform.snap` on candidate geometry and `transform.snap_source` to set `target` and `source`. Numeric input takes priority. Preview `.value()` with `evaluate`; it never touches the document.
4. Escape discards the drag. Enter freezes it. For a move, rotate or scale gizmo, pass the resulting `.gizmo_call()` to `ops.Session.run` once for one undo step.

## Reference checks

Run `tools/parity/parity --from pkg/transform` from the repository root. The case data and oracles are local to this package. Regenerate the small input fixtures with `~/blender/blender -b --factory-startup -P pkg/transform/oracle.py`.

- Direct operator checks use real Blender in background mode. The `bend` operator has no `exec`; the reference runs Blender's same `TFM_BEND` mode through `transform.transform`, with the headless mouse at the lower-left corner. `Bend.direction` is the initial cursor-to-mouse span; `radius` multiplies its length.
- The factory view and cached inverse projection are separate inputs. Re-inverting a projection in Python changes ray directions. The `snap` check compares geometric targets using Blender mesh queries and `mathutils`, followed by actual translation with that snap element enabled. It does not simulate mouse picking in a live editor.
- `RANDOM` uses a monotonic-second seed that Blender does not expose as an operator argument. `oracle.py` records that seed and the resulting Blender positions together, checking that the second did not change. Only this falloff replays a recorded answer. Blood receives the seed, never the recorded positions.
- Checks specify absolute and relative tolerances for f32 matrix products, normalized vectors and angle conversions. Integer topology is compared exactly. The interactive state has separate Blood tests; the window-only gizmo invocation has no background oracle.
