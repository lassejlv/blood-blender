# geonodes_scene

Geometry nodes over instances, points and what else is in the scene. The evaluator and how to write a node are in `pkg/geonodes`.

| File | From |
|---|---|
| `nodes/instances.blood` | `node_geo_{geometry_to_instance,translate_instances,rotate_instances,scale_instances,set_instance_transform}.cc`, `node_geo_input_instance_*.cc` |
| `nodes/points.blood` | `node_geo_{points,instances_to_points,points_to_vertices,index_of_nearest}.cc` |
| `nodes/groups.blood` | `node_geo_split_to_instances.cc`; the groups come in the order of Blender's hash table |
| `bounds.blood` | `geometry_set.cc`, `node_geo_input_instance_bounds.cc` |

`python3 pkg/geonodes_scene/parity.py` writes `parity.json`, which compares them with the real Blender.
