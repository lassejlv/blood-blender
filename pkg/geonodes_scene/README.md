# geonodes_scene

Geometry nodes over instances, points and what else is in the scene. The evaluator and how to write a node are in `pkg/geonodes`.

| File | From |
|---|---|
| `nodes/instances.blood` | `node_geo_{geometry_to_instance,translate_instances,rotate_instances,scale_instances,set_instance_transform}.cc`, `node_geo_input_instance_*.cc` |
| `nodes/points.blood` | `node_geo_{points,instances_to_points,points_to_vertices,index_of_nearest,merge_points,set_points_type}.cc` |
| `nodes/groups.blood` | `node_geo_split_to_instances.cc`; the groups come in the order of Blender's hash table |
| `nodes/pencil.blood` | `node_geo_*grease_pencil*.cc`, `node_geo_merge_layers.cc`, `merge_layers.cc` |
| `nodes/files.blood` | `node_geo_import_{text,csv,ply,stl,obj,spz}.cc`, `csv_reader.cc`, `csv_parse.cc`; the other readers are in `pkg/formats` |
| `nodes/realize.blood` | `realize_instances.cc`; the joining itself is `geonodes.join_geometries` |
| `nodes/images.blood` | `node_geo_image_{info,texture}.cc`, `image.cc`, `image_gen.cc`, `readimage.cc`; the files are read by `pkg/pixels` and `image` |
| `nodes/sound.blood` | `node_geo_sample_sound_frequencies.cc`, `bSoundFrequencySampler` of `sound.cc`; reads WAV files only |
| `xpbd/*.blood` | `node_geo_xpbd_solver.cc` in `solver.blood`, with `geometry/xpbd`: the constraints in `constraints.blood`, collisions and friction in `contacts.blood` |
| `spz.blood` | `io/spz/intern/*.cc` |
| `nodes/bones.blood` | `node_geo_bone_info.cc` |
| `nodes/scene.blood`, `nodes/camera.blood`, `names.blood` | `node_geo_{object_info,collection_info,collection_children,self_object,input_*,camera_info}.cc`, `camera.cc`, `BLI_strcasecmp_natural` |
| `nodes/tools.blood` | `node_geo_tool_{3d_cursor,active_element,selection,set_selection}.cc`, `node_geo_{mouse_position,viewport_transform}.cc`, `mesh_select_*_flush` |
| `nodes/gizmos.blood` | `node_geo_gizmo_{dial,linear,transform}.cc`, evaluation only: nothing draws or drags them yet |
| `operators/points.blood` | `editors/pointcloud/intern/*.cc`, `object_pointcloud_add_exec` |
| `operators/modifier.blood` | `geometry_node_tree_copy_assign` and `geometry_nodes_input_attribute_toggle` of `object_modifier.cc`, `MoveModifierToNodes` of `geometry_nodes.py` |
| `operators/bake.blood` | `object_bake_simulation.cc`, `bake_geometry_nodes_modifier_pack.cc` |
| `operators/tree.blood` | not in Blender: `data.new_geometry_nodes` makes a whole tree in one call, as scripts do through `bpy.data`. `examples/planet.jsonl` uses it |
| `bounds.blood` | `geometry_set.cc`, `node_geo_input_instance_bounds.cc` |

`python3 pkg/geonodes_scene/parity.py` writes `parity.json`, which compares them with the real Blender. A case can have a "scene" with objects, collections and render settings; `pkg/geonodes_check/oracle.py` describes it at its top. Render settings stay from one case to the next, so a case that needs some says all of them.

Evaluation never opens a file. `load_files` reads what the import nodes of a document name into `core.Doc.files`, and has to run before the evaluation. It does not see a path that a tree works out. A face of an OBJ file that repeats a vertex is cut into the same faces as in Blender, but they can start at another corner.

Realize Instances leaves the strokes of Grease Pencils where they are, because layers in `pkg/core` have no transform. Volumes and gizmos are not there to be realized.

## XPBD Solver

A world is a bundle. The geometries in it are moved, and bundles with a type such as `Blender.Constraint.PinPosition` say how. Their numbers for each point are attributes of the geometry, named `sim:prop:PATH:NAME`. With an odd number of substeps and edge constraints, Blender throws away the places of every second substep; the port does the same. Everything runs on one thread.

## Bakes

The files of a bake are in `core.Doc.files`: under their folder when they are on disk, and under a name like `packed:12.1` when they are packed. Undo does not touch them, so a deleted packed bake keeps its files there and undo brings it back. A document that is saved as a .blend loses packed bakes, because node modifiers are not stored in one yet. `load_files` reads bakes on disk.

`files/bake` is a bake that Blender wrote and the port reads. After a change of the format, write it anew, and let Blender read one of the port too. What reads and writes them is in `pkg/geonodes/bake_format.blood`.
