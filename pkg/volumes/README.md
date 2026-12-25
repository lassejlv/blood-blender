<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# volumes

Volumes and grids in geometry nodes, ported from Blender 5.3.1. The sparse grids themselves are in `pkg/vdb`, and how grids go through the evaluator is in `pkg/geonodes/grids.blood`.

| File | From |
|---|---|
| `nodes/mesh.blood` | `mesh_to_volume.cc`, `node_geo_mesh_to_{sdf_grid,density_grid,volume}.cc` |
| `nodes/named.blood` | `node_geo_{store_named_grid,get_named_grid,get_grid_names,field_to_grid,input_voxel_index,grid_info,set_grid_transform,set_grid_background}.cc` |

`python3 pkg/volumes/parity.py` writes `parity.json`. A grid is compared by its active voxels and tiles in the order of the tree, their values, all values in the box around them, its background, class, transform and number of leaves.
