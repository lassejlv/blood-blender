# mesh_select

Choosing parts of a mesh in edit mode. Each operator reads the mesh of every object in edit mode into a BMesh ([pkg/bmesh](../bmesh/README.md)), changes the flags and writes back only the selection, so an undo step holds no geometry. Two do more: a shortest path can tag edges (seam, sharp, crease, bevel, Freestyle) instead of selecting them, and Curve Edge Loops moves vertices.

- `walk.blood`: Blender's walkers over a BMesh: edge loops, rings, boundaries, face loops, linked parts, islands. Other packages may use them.
- `path.blood`: the shortest path between two elements, and every shortest path at once. `match.blood`: parts of a mesh that are connected alike. Both work on any BMesh.
- `edit.blood`: `each_selection` runs a function on every mesh in edit mode; `save_selection` writes one back.
- Picks without a mouse take `object_index` (the active object is 0) and the number of the element, as Blender's redo does.

`tools/parity/parity --from pkg/mesh_select` compares with Blender: what is selected and hidden, the selection history, the active face and the select mode. `fixtures/make.py` writes the cases, which are random but the same on every run.

**One difference:** when `mesh.select_linked` gets no `delimit`, Blender uses the last one it was given in this session. Here it is always Blender's first answer: seams for faces, nothing for vertices and edges.

**Where Blender reads unset memory:** Select Similar Regions numbers vertices as it spreads, and leaves the number unset for some on faces with five or more sides. The port reproduces what Blender's memory pool has there; see `Walk.add`.
