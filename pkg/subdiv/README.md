# subdiv

Subdivision surfaces from Blender 5.3.1 on flat arrays: what the Subdivision Surface modifier computes, with the parts of OpenSubdiv 3.7.0 behind it. A leaf package: it knows nothing about scenes, objects or files, and depends only on Blood's standard library and `math`.

## Use

```blood
let s = subdiv.Subdiv.new(mesh, uvs, subdiv.Settings {})?     // all work that depends on the topology
let t = subdiv.MeshTopology.new(mesh, 2)                      // numbering of the result, level 2
s.set_positions(positions)
let points = t.positions(mesh, s, positions)                  // again after every change of positions
s.set_uvs(0, uvs[0])
let map = t.uvs(mesh, s, 0)
```

`mesh` is a `subdiv.Surface`: borrowed arrays, laid out as Blender lays them out. Indices are `u32`, edges `[u32; 2]`. A mesh without faces has no `Subdiv`; `MeshTopology.loose_positions` places its edges.

| Function | What it does | Blender or OpenSubdiv source |
|---|---|---|
| `Subdiv.new` | refines the topology, builds interpolation weights and limit patches | `subdiv.cc`, `subdiv_converter_mesh.cc`, `topology_refiner_factory.cc`, `evaluator_impl.cc` |
| `Subdiv.set_positions`, `set_uvs` | carry new coarse values through all levels | `subdiv_eval.cc`, `far/primvarRefiner.h` |
| `Subdiv.point`, `frame`, `uv` | one place of the surface, its derivatives, a UV map | `subdiv_eval.cc`, `far/patchBasis.cpp` |
| `eval_rect` | a rectangle of a regular grid at once | new |
| `MeshTopology.new` | vertices, edges and corners in Blender's order | `subdiv_foreach.cc` |
| `MeshTopology.positions`, `uvs`, `loose_positions` | values of the subdivided mesh | `subdiv_mesh.cc` |
| `Level`, `refine`, `select_features` | topology of one level and the step to the next | `vtr/level.cpp`, `quadRefinement.cpp`, `fvarLevel.cpp`, `fvarRefinement.cpp`, `far/topologyRefiner.cpp` |
| `Refiner.limit_patches`, `GregoryRows.build` | B-spline and Gregory patches | `far/patchTableFactory.cpp`, `patchBuilder.cpp`, `catmarkPatchBuilder.cpp` |

A *ptex face* is a coarse quad, or one corner of any other coarse face. Places on it are `u` and `v` from 0 to 1.

## How close it is

`fixtures/make.py` runs in Blender and writes what went in and what came out. The tests compare every number: topology exactly, positions within 2e-6 of the size of the mesh, UVs within 4e-6. The largest differences seen are 5.4e-7 and 2.4e-6, over 46 cases kept here and 616 made on demand:

```sh
~/blender/blender --background --python pkg/subdiv/fixtures/make.py -- pkg/subdiv/fixtures/cases small
~/blender/blender --background --python pkg/subdiv/fixtures/make.py -- /tmp/sweep sweep
SUBDIV_CASES=/tmp/sweep blood test pkg/subdiv --release --show-output
```

The cases cover levels 1 to 5, quality 1 to 6, both boundary modes, all six UV modes, creases, Simple, the surface without limit, loose geometry and non-manifold input.

## Not ported yet

- Attributes other than UVs, vertex groups, custom normals, original coordinates (orco)
- Grids (CCG) and multires displacement
- Threads, and compute shaders for the GPU

Left out on purpose, because Blender never reaches it: Loop and bilinear schemes, triangle patches, B-spline end caps, single-crease patches, holes, varying data.
