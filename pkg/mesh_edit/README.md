# mesh_edit

The operators that add and cut geometry in edit mode. Each reads the mesh of every object in edit mode into a BMesh, runs an operator of [pkg/bmesh](../bmesh/README.md), selects the result and writes the mesh back.

`tools/parity/parity --from pkg/mesh_edit` compares them with Blender: geometry, attributes and the selection left behind.

- **Any order.** Blender walks the border of a region in the order of a hash table of addresses. Where walls are built from it, the checks let elements come in another order.
- **No fixed answer.** With `use_dissolve_ortho_edges` and two neighbouring faces that both have orthogonal neighbours, the result itself depends on that order: for two faces of a cube, Blender gives three different meshes in 150 runs. The port, tried with every order of the border, gives all of them. The checks only use inputs where Blender repeats itself.
- **On an edge, or just beside it.** A vertex bevel with an odd number of segments asks whether points that lie on an edge are inside the face. The last bit decides: with the width type "Depth", Blender changes its answer when the width changes by 1e-8. The checks avoid that combination on uneven meshes.
- **Apart, in the order of addresses.** Several edge rings that do not touch, and all cuts of the "Float" solver, come in the order of a table of addresses. Their checks accept any order; the "Exact" solver has to match Blender's.
- **One bit of a normal.** `split_normals` stores each normal as an angle from the automatic one, in 32767 steps up to the mean angle of the edges. When the two are nearly the same, one bit in their dot product turns that angle by 0.00035, which is 7 steps. The check compares parts of the whole range, avoids such corners, and allows one step elsewhere.

## Without a 3D view

A document has no view, so `bisect` without a direction cuts level, where Blender takes what is up in the view. `knife_project` is not here: it cuts along the outlines of other objects as the view shows them, with the code of the knife tool.

## Not here

- `decimate` with a vertex group uses the first group, since a document does not say which is active.
- `symmetrize` does not merge vertices afterwards when auto merge is on.
- `bevel` leaves out "Harden Normals", and a custom profile is always the default one.
