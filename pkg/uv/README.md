# uv

UV mapping from Blender 5.3.1 on flat arrays: unwrapping, packing, projections and the edits around them. A leaf package: it knows nothing about scenes, objects or files, and depends only on Blood's standard library and `math`.

| Folder | What it is | Blender source |
|---|---|---|
| `mesh.blood` | `uv.Mesh`, the mesh every function reads | `makesdna/DNA_mesh_types.h` |
| `base/` | vector helpers, heap, random numbers, polygon filling, the sparse solver, test fixtures | `blenlib/intern/math_*.cc`, `BLI_heap.cc`, `polyfill_2d*.cc`; the solver replaces `intern/eigen` |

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
