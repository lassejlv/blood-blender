# mesh_clean

Tidying a mesh in edit mode. The unit `mesh-clean` of the port.

- `marks.blood`: seams, sharp edges, Freestyle marks, flat and smooth faces. They write one attribute, so an undo step holds no geometry.
- `delete.blood`: Delete and Delete Loose.
- `dissolve.blood`: `dissolve_verts`, `dissolve_edges` and `dissolve_faces` work on any BMesh ([pkg/bmesh](../bmesh/README.md)). Dissolve and Delete Edge Loop use them.

`tools/parity/parity --from pkg/mesh_clean` compares with Blender: the mesh, its marks and other attributes, what is selected and hidden, the selection history and the active face. The checks run in the scenes of [mesh_select](../mesh_select/README.md). `python3 fixtures/make.py` writes the cases, which are random but the same on every run.

**Not here yet:** custom normals. Blender keeps them when it deletes or dissolves, and this port does not look at them.
