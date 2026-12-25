<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# vdb

Sparse grids: the parts of OpenVDB 13.0.0 that Blender 5.3.1 uses. A leaf package that knows nothing of documents.

| File | What | From |
|---|---|---|
| `topo.blood` | which blocks there are and which voxels are active | `tree/{RootNode,InternalNode,LeafNode}.h` |
| `tree.blood` | the values: read, write, tiles | `tree/Tree.h` |
| `topology.blood` | union, intersection and difference of active voxels, changing the background | the same |
| `prune.blood` | tiles in the place of blocks that say nothing, signs from the surface outwards | `tools/{Prune,SignedFloodFill}.h` |
| `transform.blood` | from voxels to space and back | `math/{Maps,Transform}.h` |
| `grid.blood` | a tree with its type, transform and name | `Grid.h` |
| `mesh.blood`, `closest.blood` | a mesh as distances or as fog | `tools/{MeshToVolume,LevelSetUtil}.h`, `math/Proximity.cc` |

## How a tree is kept

The tree has OpenVDB's usual shape: leaves of 8 voxels a side, lower nodes of 16 leaves, upper nodes of 32 lower nodes, and a sorted root. Nodes are numbers into flat arrays. A `Topo` holds the shape and the bits of what is active, a `Tree<T>` adds the values, so what does not look at values is compiled once and not for each type.

```blood
let t: vdb.Tree<f32> = vdb.Tree.new(0.0)
t.set(vdb.ijk(3, -1, 200), 1.5)
let near = vdb.Cursor {}
let x = t.near(mut near, vdb.ijk(3, -1, 201))
for v in t.topo.active() { t.put(v.spot, t.at(v.spot) * 2.0) }
```

A `Spot` says where a value is kept: a voxel, a tile of one of the levels, or the background. It stays good until blocks are made or removed. `topo.leaves()`, `tiles(on)` and `active()` go in the order OpenVDB has, which is also the order in a file.
