# uv

UV mapping from Blender 5.3.1 on flat arrays: unwrapping, packing, projections and the edits around them. A leaf package: it knows nothing about scenes, objects or files, and depends only on Blood's standard library and `math`.

| Folder | What it is | Blender source |
|---|---|---|
| `mesh.blood` | `uv.Mesh`, the mesh every function reads | `makesdna/DNA_mesh_types.h` |
| `unwrap.blood` | what the unwrap, live unwrap, minimise stretch and average island scale operators do to a mesh, before packing | `editors/uvedit/uvedit_unwrap_ops.cc` |
| `param/` | charts from faces and seams, hole filling, LSCM, ABF++, minimise stretch, original bounds, average scale, the bridge to SLIM | `geometry/intern/uv_parametrizer.cc` |
| `edit/` | UV element maps, vertex and edge stitching | `editors/mesh/editmesh_utils.cc`, `editors/uvedit/uvedit_smart_stitch.cc` |
| `project/` | cube, sphere, cylinder, view and camera projection, reset, aspect, clip and scale to bounds, follow active quads, smart project, lightmap pack | `uvedit_unwrap_ops.cc`, `blenkernel/intern/uvproject.cc`, `uvcalc_follow_active.py`, `uvcalc_lightmap.py` |
| `pack/` | packing islands, convex hull and best box, box packing, islands of a UV map | `geometry/intern/uv_pack.cc`, `blenlib/intern/convexhull_2d.cc`, `boxpack_2d.cc`, `editors/uvedit/uvedit_islands.cc` |
| `slim/` | the types of the minimum stretch solver; the solver itself is on its way | `intern/slim` |
| `base/` | vector helpers, heap, random numbers, polygon filling, the sparse solver, test fixtures | `blenlib/intern/math_*.cc`, `BLI_heap.cc`, `polyfill_2d*.cc`; the solver replaces `intern/eigen` |

## Functions

| Function | What it does | Blender |
|---|---|---|
| `uv.unwrap` | unwraps the islands between seams: angle based or conformal, with pins, hole filling, image aspect, original bounds | `uvedit_unwrap` |
| `uv.unwrap_and_pack` | the same, and then packs the islands: the whole operator | `uv.unwrap` |
| `uv.pack.pack_mesh` | packs the islands of a map, with every option of the operator | `uv.pack_islands` |
| `uv.pack.pack_islands`, `uv.pack.Job` | packs shapes, or several meshes into one square | `pack_islands`, `uvedit_pack_islands_multi` |
| `uv.islands.find` | groups faces sharing matching UV edges | `bm_mesh_calc_uv_islands` |
| `uv.stitch.stitch`, `.stitch_selected_islands` | joins vertices or edges, optionally moving entire islands; also used before Original Bounds | `uv.stitch`, `uv_stitch_selected_islands_for_original_bounds` |
| `uv.LiveUnwrap.begin`, `.solve`, `.cancel` | an unwrap that follows dragged pins | `ED_uvedit_live_unwrap_*` |
| `uv.minimize_stretch` | small random moves towards less stretch | `uv.minimize_stretch` |
| `uv.average_islands_scale` | the same UV area for the same area in space; can even out U and V, and shear | `uv.average_islands_scale` |
| `uv.project.cube`, `.sphere`, `.cylinder` | projections, with every direction, align, pole and seam option | `uv.cube_project`, `uv.sphere_project`, `uv.cylinder_project` |
| `uv.project.from_view`, `.from_view_ortho`, `.from_camera` | the UVs as a view or a camera sees the mesh | `uv.project_from_view`, `BKE_uvproject_*` |
| `uv.project.reset` | every face over the whole square | `uv.reset` |
| `uv.project.correct_aspect`, `.correct_aspect_per_face`, `.clip_to_bounds`, `.scale_to_bounds` | the last step of the projection operators | `uv_map_clip_correct` |
| `uv.project.follow_active_quads` | unrolls quads from one that is placed | `uv.follow_active_quads` |
| `uv.project.smart` | unwraps without seams, by a few directions | `uv.smart_project` |
| `uv.project.lightmap_pack` | a place of its own for every face | `uv.lightmap_pack` |
| `uv.charts` | the charts of a mesh, for the steps in `uv.param` one at a time | `construct_param_handle` |

```blood
let marks = uv.Marks { seams: move seams }
let uvs: Vec<math.Vec2> = Vec.filled(mesh.corner_verts.len(), math.Vec2.ZERO)
let count = uv.unwrap(mesh, mut uvs, marks, uv.UnwrapOptions { method: .AngleBased, fill_holes: true })
```

## Against Blender 5.3.1

Nine meshes: cubes, sphere, tube, torus, hills, hills with holes, Suzanne, a star.

- Unwraps equal Blender's to 2e-6 of the size of an island, after taking out the move that packing adds. Pinned islands, original bounds and live unwrap are not packed, and equal it directly to 2e-6.
- Average island scale is equal to the bit. Minimise stretch is equal to the bit on most meshes, and to 1e-4 after eight rounds on the rest.
- Suzanne, angle based, with her eye holes filled, is the exception. The ABF++ steps jump about there before they settle, so the last bits of the matrix decide the result. Blender itself gives stretches from 7.2 to 8.4 for that mesh when it is scaled by less than a millionth. The port lands on one of those results.
- Cube, sphere, cylinder, view and camera projections and reset equal Blender's to 1e-6. Follow active quads does so to 1e-6 of the size of the map.
- Smart project equals Blender's to 1e-6 on six meshes with five sets of options. The packed unwrap does so too, apart from islands of the same size, which can trade places: their sizes differ in the last bit, and that decides which is packed first.
- Lightmap pack puts every face where Blender does, to 1e-6. A hexagon that fits its box equally well in three ways can come out turned.
- Stitch matches the corners within 1e-6 and the resulting seams exactly across 56 cases in vertex and edge mode, including partial selections, distance limits, midpoint snaps and different static islands.

Time on one machine with four cores, for a sheet of 90,000 vertices. Ours is `blood bench -k 90k`, the median. Blender's is `tests/oracle/time.py`, the best of three; its operators also read and write the edit mesh, and unwrap packs its one island, which takes about 0.08 s.

| | Blood | Blender |
|---|---|---|
| unwrap, conformal | 0.89 s | 5.97 s |
| unwrap, angle based | 1.96 s | 13.79 s |
| minimise stretch, 1 round | 0.33 s | 0.48 s |

## Not ported yet

- The minimum stretch solver.
- Packing is compared with Blender only through unwrap and smart project so far. Tests of its other options (concave shapes, merging, pins, tiles) are on their way.
- Unwrapping on the shape after a Subdivision Surface modifier: it needs the subdivided mesh.
- UV editor interaction, including stitch preview drawing and modal selection history. The caller supplies the current selection and can stitch a copy to preview it.

## Conventions

- `uv.Mesh` borrows Blender's arrays. A UV map is a `Vec<math.Vec2>` with one entry for each corner. Pins are one `bool` a corner, seams one `bool` an edge, selections one `bool` a face or a corner.
- f32 where Blender uses `float`, f64 where it uses `double`, and the same order of operations, so results can be compared corner by corner.
- Same input, same output, with any number of threads.
- Options are structs with Blender's names and defaults.
- Never name a local or a parameter `uv`: it hides the package. `uvs`, `p` and `co` are fine.

## Tests

The expected numbers come from the real Blender. `tests/oracle/NAME.py` runs in Blender 5.3.1 and writes `tests/data/NAME.fix`; the tests read those files with `uv.fixture`. To make them again:

```sh
~/blender/blender --background --factory-startup --python pkg/uv/tests/oracle/NAME.py
blood test pkg/uv
```
