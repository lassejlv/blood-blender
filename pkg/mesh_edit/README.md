# mesh_edit

The operators that add and cut geometry in edit mode. Each reads the mesh of every object in edit mode into a BMesh, runs an operator of [pkg/bmesh](../bmesh/README.md), selects the result and writes the mesh back.

`tools/parity/parity --from pkg/mesh_edit` compares them with Blender: geometry, attributes and the selection left behind.

- **Any order.** Blender walks the border of a region in the order of a hash table of addresses. Where walls are built from it, the checks let elements come in another order.
- **No fixed answer.** With `use_dissolve_ortho_edges` and two neighbouring faces that both have orthogonal neighbours, the result itself depends on that order: for two faces of a cube, Blender gives three different meshes in 150 runs. The port, tried with every order of the border, gives all of them. The checks only use inputs where Blender repeats itself.
- **On an edge, or just beside it.** A vertex bevel with an odd number of segments asks whether points that lie on an edge are inside the face. The last bit decides: with the width type "Depth", Blender changes its answer when the width changes by 1e-8. The checks avoid that combination on uneven meshes.
