# exact

Geometry that rounding cannot mislead: side tests, constrained Delaunay triangulation and mesh booleans. Ported from Blender 5.3.1.

Coordinates go in and come out as the flat arrays of `exact.Mesh`; nothing here knows about the document.

## What there is

| Function | From Blender | State |
|---|---|---|
| `exact.orient2d`, `orient3d`, `incircle`, `insphere`, and `approx_*` | `blenlib/intern/math_boolean.cc` | done |
| `exact.big.Pool`: whole numbers of any size, `gcd`, rounding a fraction to a double | `BLI_math_mpq.hh` (GMP) | done |
| `exact.cdt.delaunay`: all 8 output types, links back to the input | `blenlib/intern/delaunay_2d.cc` | done |
| `exact.Mesh.calc_edges` | `blenkernel/intern/mesh_calc_edges.cc` | done |
| exact mesh intersection and booleans | `mesh_intersect.cc`, `mesh_boolean.cc` | in progress |
| the fast solver | `bmesh/tools/bmesh_intersect.cc` | in progress |
| the Manifold solver | Manifold 3.5.2, `mesh_boolean_manifold.cc` | in progress |

`exact.cdt.delaunay` runs on `Doubles` or on `Fractions`, which are exact. `exact.Operand`, `Options` and `Output` are what the booleans will take and give.

## How it is checked

Expected values come from Blender, never from a person. `fixtures/` holds small files and the scripts that made them.

| What | Reference | Result |
|---|---|---|
| predicates | Blender's `math_boolean.cc`, linked by `predicates.cc` | 2,000,000 cases, no wrong sign. In 324 Blender's quick path is misled by underflow near 5e-324 and ours is not |
| Delaunay on doubles | `mathutils.geometry.delaunay_2d_cdt` | 40,000 cases, identical: positions as f32, edges, faces, their order and the links |
| Delaunay on fractions | the same triangles as on doubles where nothing rounds; otherwise checked for overlaps, gaps and the Delaunay condition | 1,500 random cases |

The large runs are made with the scripts and named in `EXACT_PREDICATES` and `EXACT_DELAUNAY`; the committed files are the same thing in small.

Release builds, one thread, against Blender on the same machine:

| Input | Blood | Blender |
|---|---|---|
| 100,000 points | 177 ms | 893 ms |
| 4,000 points, 300 long edges that cross | 16 ms | 81 ms |
| 3 x 3 determinant, 40-bit numbers | 145 ns | 1,704 ns with GMP rationals |

Blender's Delaunay times go through Python and so include building Python lists.

## Orders

Where Blender's result depends on the order a hash map or an unstable sort leaves things in, `exact.order` gives the same order. Meshes with 1000 faces or more get their edges in an order that in Blender depends on the number of threads; here it is the order of a machine with 8 or more.
