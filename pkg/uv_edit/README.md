# uv_edit

Selecting and editing UVs in the document: the operators of Blender's UV editor. The maths of unwrapping and packing is in [uv](../uv), which knows nothing about documents.

| File | What it is | Blender source |
|---|---|---|
| `sheet.blood` | `Sheet`: the mesh of an object in edit mode with its active UV map, read and written back | `uvedit_ops.cc`, `bmesh_query_uv.cc` |
| `flags.blood` | the selection of the UV editor while it goes along with that of the 3D view | `bmesh_uvselect.cc` |
| `select.blood`, `marks.blood` | what is selected, and selecting a corner, edge or face with what sticks to it | `uvedit_select.cc` |
| `near.blood`, `groups.blood`, `loops.blood` | the nearest corner, edge or face; islands; loops and rings | `uvedit_select.cc`, `UvVertMap` in `editmesh_utils.cc` |
| `select_ops.blood`, `pick.blood`, `gestures.blood`, `similar.blood` | the operators that select | `uvedit_select.cc` |
| `space.blood` | `Space`: what an image or UV editor shows, its 2D cursor and its view | `SpaceImage` in `DNA_space_types.h` |

`core.Mesh.uv_select_valid` says whether the selection of the UV editor still goes with that of the mesh. Every operator that changes the selection or the geometry in another way turns it off, and the UV editor then starts from what the mesh has selected.

## Against Blender

`tools/parity/parity --from pkg/uv_edit`. The cases in `fixtures/` are random selections that Blender itself made fit the modes, in and out of sync, with all three sticky modes; `fixtures/make.py` makes them. What is selected, hidden, active and in the history has to be the same, bit for bit.

Places in pixels need a view, and Blender has none without a window, so `oracle.py` puts one in its memory. Circle Select only runs inside a gesture: it is invoked with a mouse event that `oracle.py` puts there too, and then runs as it does under the mouse.
