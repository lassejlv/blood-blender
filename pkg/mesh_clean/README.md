# mesh_clean

Tidying a mesh in edit mode. The unit `mesh-clean` of the port.

- `marks.blood`: seams, sharp edges, Freestyle marks, flat and smooth faces. They write one attribute, so an undo step holds no geometry.
- `delete.blood`: Delete and Delete Loose.
- `dissolve.blood`: `dissolve_verts`, `dissolve_edges` and `dissolve_faces` work on any BMesh ([pkg/bmesh](../bmesh/README.md)). Dissolve and Delete Edge Loop use them.
- `limited.blood`: Limited Dissolve, whose `dissolve_limit` ports what Blender's Decimate modifier uses as well, and Degenerate Dissolve.
- `merge.blood`: `collapse`, `find_doubles` and `weld_averaged`, and the operators Merge, Merge by Distance and Collapse.
- `connect.blood`: `connect_verts`, `connect_pair` (over many faces), `connect_concave` and `connect_nonplanar`.
- `shape.blood`: Smooth Vertices, Make Planar Faces, and turning UVs, colors and quads.
- `edges.blood`: `rotate_edges` and `split_edges`.

`tools/parity/parity --from pkg/mesh_clean` compares with Blender: the mesh, its marks and other attributes, what is selected and hidden, the selection history and the active face. The checks run in the scenes of [mesh_select](../mesh_select/README.md). `python3 fixtures/make.py` writes the cases, which are random but the same on every run.

**Not here yet:** Smooth Vertices does not look at mirror symmetry or at a mirror modifier with clipping. Custom normals: Blender keeps them when it deletes or dissolves, and this port does not look at them.
