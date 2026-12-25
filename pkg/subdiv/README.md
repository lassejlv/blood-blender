# subdiv

Subdivision surfaces from Blender 5.3.1 on flat arrays: what the Subdivision Surface modifier computes, with the parts of OpenSubdiv 3.7.0 behind it. A leaf package: it knows nothing about scenes, objects or files, and depends only on Blood's standard library and `math`. The one exception is `parity.blood`, which answers the checks of `parity.json` and needs `tools/parity`.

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
| `MeshTopology.attribute` | any attribute on points, edges, faces or corners | `subdiv_mesh.cc`, `attribute_math.cc`, `BKE_attribute_math.hh` |
| `MeshTopology.vertex_groups` | vertex group weights | `subdiv_mesh.cc`, `deform.cc` |
| `MeshTopology.corner_normals` | custom normals | `subdiv_mesh.cc` |
| `MeshTopology.normals` | face and vertex normals of the result | `mesh_normals.cc` |
| `Subdiv.grids`, `displaced_grids`, `Grids.stitch`, `update_normals` | one square of points per corner (CCG), which sculpting works on | `subdiv_ccg.cc` |
| `GridSeams.neighbors`, `Grids.set_masks`, `MeshTopology.grid_verts` | points next to a grid point, sculpt masks, the mesh vertex at a grid point | `subdiv_ccg.cc`, `subdiv_ccg_mask.cc` |
| `MeshTopology.displace` | multires displacement on the subdivided mesh | `subdiv_displacement_multires.cc`, `subdiv_mesh.cc` |
| `Subdiv.reshape`, `reshape_grids`, `displacement_to` | displacement from new positions, keeping the details of finer levels | `multires_reshape.cc`, `multires_reshape_util.cc`, `multires_reshape_smooth.cc`, `multires_reshape_vertcos.cc`, `multires_reshape_ccg.cc` |
| `Subdiv.first_level`, `subdivide`, `Displacement.lower` | add a level (smooth, simple, linear) or drop some | `multires_reshape_subdivide.cc`, `multires.cc` |
| `Subdiv.apply_base` | "Apply Base" | `multires_reshape_apply_base.cc` |
| `Level`, `refine`, `select_features` | topology of one level and the step to the next | `vtr/level.cpp`, `quadRefinement.cpp`, `fvarLevel.cpp`, `fvarRefinement.cpp`, `far/topologyRefiner.cpp` |
| `Refiner.limit_patches`, `GregoryRows.build` | B-spline and Gregory patches | `far/patchTableFactory.cpp`, `patchBuilder.cpp`, `catmarkPatchBuilder.cpp` |

A *ptex face* is a coarse quad, or one corner of any other coarse face. Places on it are `u` and `v` from 0 to 1.

Functions that end in `_par` (`positions_par`, `uvs_par`, `attribute_par`, `corner_normals_par`, `normals_par`, `displace_par`, `displaced_grids_par`, `displacement_to_par`, `Subdiv.set_positions_par`, `Grids.update_normals_par`) use many threads and give the same bits; `threads_tests.blood` holds them to that.

## How fast it is

Milliseconds after the vertices moved, release build, 1 and 4 threads of a 4-core AMD EPYC, one run. Blender's time is the modifier's alone. It numbers the new mesh again every time, which this keeps, and neither side counts normals.

| Mesh | Faces out | Blender, 1 / 4 | This, 1 / 4 |
|---|--:|--:|--:|
| monkey, level 5, a UV map | 503,808 | 319 / 98 | 21 / 9 |
| torus, level 2 | 1,048,576 | 241 / 109 | 29 / 10 |
| icosphere, level 2 | 245,760 | 244 / 189 | 96 / 39 |
| torus, level 2, 43 attributes, 3 groups | 262,144 | 489 / 174 | 165 / 80 |
| torus, multires level 4 | 1,048,576 | 438 / 167 | 147 / 80 |

The work kept between moves (`Subdiv.new` and `MeshTopology.new`) takes 18 to 78 ms on these on one thread, and 758 ms on the icosphere. `make.py bench` and `SUBDIV_BENCH` repeat this.

## How close it is

`fixtures/make.py` runs in Blender and writes what went in and what came out. The tests compare every number: topology exactly, positions within 2e-6 of the size of the mesh, UVs within 4e-6. The largest differences seen are 5.4e-7 and 2.4e-6, over 49 cases kept here and 616 made on demand:

```sh
~/blender/blender --background --python pkg/subdiv/fixtures/make.py -- pkg/subdiv/fixtures/cases small
~/blender/blender --background --python pkg/subdiv/fixtures/make.py -- /tmp/sweep sweep
SUBDIV_CASES=/tmp/sweep blood test pkg/subdiv --release --show-output
```

Attributes and normals have a test of their own, on the same cases:

| Values | Allowed difference | Largest seen |
|---|---|---|
| integer, boolean and byte colour attributes, vertex group members | none | 0 |
| float attributes, quaternions | 1e-6, 3e-6 | within that |
| vertex group weights | 3e-7 | 0 |
| face normals | 1e-6 | 6.0e-8 |
| vertex normals, before they are made unit length | 1e-6 | 8.0e-7 |
| custom normals | 5e-4 | 3.8e-4 |

Vertex normals are compared before the last step because faces that nearly cancel out leave a sum so short that rounding alone turns it. Normals are computed from Blender's own positions, so that only that step is compared.

`corner_normals` returns the interpolated normals. Blender then stores them (`mesh_normals_corner_custom_set`): it marks edges sharp where neighbours differ, gives corners within 0.81 degrees of each other their mean, and keeps two 16-bit angles. That moves a normal by up to 0.0122 and is not part of this package, so the test does the averaging and drops small angles before it compares, taking from Blender's result which corners share a normal.

Multires has a set of its own: 5 cases kept here and 81 made on demand, 1,292,569 vectors, none outside the tolerance. Blender has to go through sculpt mode for these, which needs a window:

```sh
xvfb-run -a ~/blender/blender -t 1 --factory-startup --gpu-backend opengl --python pkg/subdiv/fixtures/make.py -- pkg/subdiv/fixtures/multires multires
xvfb-run -a ~/blender/blender -t 1 --factory-startup --gpu-backend opengl --python pkg/subdiv/fixtures/make.py -- /tmp/multires multires_sweep
SUBDIV_MULTIRES=/tmp/multires blood test pkg/subdiv -k multires --release --show-output
```

Displacement is stored along axes taken from the derivatives of the surface. Where those almost vanish or almost line up, the last digit of the input decides the result, in Blender as here. So a vector may differ by 1e-5 of the size of the mesh, plus 8 times as far as our own result moves when its input moves by 5e-7. All but 18,580 vectors (1.4%) are within the plain 1e-5; the most any needs is 6.3 times. The 8 is the worst case of rounding in the 20 control points a point blends, against a typical one: √(3 · 20) = 7.7. Six was tried first, and one vector missed it. Where the axes lie exactly in a plane Blender stores no displacement, and so does this.

Functions Blender cannot be asked about from outside (`grids` without displacement, `neighbors`, `stitch_faces`, `set_masks`) are held against the subdivided mesh instead.

`parity.json` declares the features this package answers for: the Subdivision Surface and Multires modifiers, the geometry nodes Subdivision Surface and Subdivide Mesh, and the operators Multires Subdivide, Reshape, Apply Base and Delete Higher Levels.

```sh
tools/parity/parity --from pkg/subdiv
~/blender/blender --background --python pkg/subdiv/fixtures/make.py -- pkg/subdiv/parity parity   # its input meshes
```

One case there is allowed 4e-5 instead of 1e-5: vertex 8 of `mixed.json`, a corner between two creases. Blender's own answer for it moves by 2.2e-5 when the input moves by 5e-7. "Custom Normals" of the Subdivision Surface modifier is not among the cases, because storing them is not ported.

The cases cover levels 1 to 5, quality 1 to 6, both boundary modes, all six UV modes, creases, Simple, the surface without limit, loose geometry and non-manifold input.

## Not ported yet

- Original coordinates (orco)
- Storing custom normals as Blender does, with the sharp edges that come with it: `geom.normals_corner_custom_set` does that, and nothing joins the two yet
- Multires: "Unsubdivide" and "Rebuild Lower Levels" (`multires_unsubdivide.cc`), sculpt masks carried to finer levels, moving only the coarse vertices (`subdiv_deform.cc`), reading old files (`multires_versioning.cc`)
- Compute shaders for the GPU
- Threads in `Subdiv.new`, `MeshTopology.new`, `vertex_groups`, and in `reshape` and `subdivide` below the top level

Left out on purpose, because Blender never reaches it: Loop and bilinear schemes, triangle patches, B-spline end caps, single-crease patches, holes, varying data.
