# mesh_clean

Tidying a mesh in edit mode. The unit `mesh-clean` of the port.

- `marks.blood`: seams, sharp edges, Freestyle marks, flat and smooth faces. They write one attribute, so an undo step holds no geometry.
- `delete.blood`: Delete and Delete Loose.
- `dissolve.blood`: `dissolve_verts`, `dissolve_edges` and `dissolve_faces` work on any BMesh ([pkg/bmesh](../bmesh/README.md)). Dissolve and Delete Edge Loop use them.
- `limited.blood`: Limited Dissolve, whose `dissolve_limit` ports what Blender's Decimate modifier uses as well, and Degenerate Dissolve.
- `merge.blood`: `collapse`, `find_doubles` and `weld_averaged`, and the operators Merge, Merge by Distance and Collapse.
- `connect.blood`: `connect_verts`, `connect_pair` (over many faces), `connect_concave`, `connect_nonplanar` and `connect_path`, which follows the order of selection.
- `sort.blood`: Sort Mesh Elements, and `reorder` for any mesh.
- `keys.blood`: Blend from Shape and Propagate to Shapes, on the shape keys of `deform.shapes`.
- `spatial.blood`: Reorder Mesh Spatially, `reorder_spatially`.
- `weld.blood`: Weld Edges into Faces, `weld_edges`.
- `shape.blood`: Smooth Vertices, Laplacian Smooth, Make Planar Faces, and turning UVs, colors and quads.
- `edges.blood`: `rotate_edges` and `split_edges`.
- `loops.blood`: tools on rows of edges and on faces: `flatten`, `circularize`, Relax, Space Evenly and `fit_to_strokes`. `rows_of` finds the rows, which end where more than two edges meet.
- `normals.blood`: Recalculate and Flip Normals (`recalc_normals`), and the operators on custom normals: merge, average, smooth, point to a target, take them from faces, and copy, paste, add, multiply and reset. `Fans` finds the corners that share a normal and turns a stored custom normal into a direction and back; use it as `fans_of(mut bm)`, `get`, `put`, and make a new one after edges, faces or smoothness change.
- `attributes.blood`: attributes, UV maps and color attributes (add, remove, convert, duplicate, render), Set Attribute, and the sculpt, skin and custom normal layers. Blender remembers the active attribute by its place in the list, so taking one away can make another one active; `keep_place` does the same.

`tools/parity/parity --from pkg/mesh_clean` compares with Blender: the mesh, its marks and other attributes, what is selected and hidden, the selection history and the active face. The checks run in the scenes of [mesh_select](../mesh_select/README.md). `python3 fixtures/make.py` writes the cases, which are random but the same on every run.

Attributes are compared exactly, except for conversions that go through angles (`layer_turn`, 5e-7): there the last bit depends on the C library, and `atan2f` of glibc 2.39 is off by one in 16 of 100 values. Two things on normals that Blender 5.3.1 does wrong are the same here: custom normals given as vectors are lost when an operator on normals meets them, and Recalculate Normals to the inside mixes up the custom normals of the corners of a face that already looked inward. In edit mode, clearing the sculpt mask or the face sets makes Blender 5.3.1 leave garbage in the attributes stored after them, so those cases have none.

Deleting, dissolving, merging, connecting and splitting edges keep custom normals (`keep_normals` before, `restore_normals` after). The checks of the dissolve operators allow them to be one step off, 1 in 32767: Blender makes a mixed normal 1 long each time, `Columns.interp` of `pkg/bmesh` does not. Splitting edges at vertices opens only the selected vertices here. Blender 5.3.1 also opens others next to them once the mesh has custom normals, because it finds marks from its normals code on them; no case has that.

The tools in `loops.blood` are compared to 1e-6. When To Circle meets a straight row after others, Blender cancels and leaves the earlier rows moved; here nothing changes.

Connect Path is compared to 1e-6 and Laplacian Smooth to 1e-5, since its system of equations is solved in another order.

Reorder Mesh Spatially also moves the points of shape keys with their vertices, where Blender 5.3.1 leaves them in place.

**Not here yet:** Fit to Annotation moves rows onto the line between their ends, as Blender does without a stroke: the document has no annotations. The attribute operators only take meshes, not curves, point clouds or Grease Pencil. A new UV map becomes the rendered one when there was none, where Blender leaves that open. Smooth Vertices does not look at mirror symmetry or at a mirror modifier with clipping.
