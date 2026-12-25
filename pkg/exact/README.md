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
| `exact.solid.boolean`: any number of operands, transforms, materials, attributes, self intersection, hole tolerant | `mesh_intersect.cc`, `mesh_boolean.cc` (blenlib and geometry) | done |
| `exact.polyfill` | `blenlib/intern/polyfill_2d.cc` | done |
| the "Float" solver | `bmesh/tools/bmesh_intersect.cc` | done, as `BMesh.intersect` in `pkg/bmesh` |
| `exact.manifold`: the Manifold solver | Manifold 3.5.2, `mesh_boolean_manifold.cc` | done |
| `exact.boolean`: the solver that `Options.solver` names, Exact or Manifold | `mesh_boolean.cc` (geometry) | done |

`exact.cdt.delaunay` runs on `Doubles` or on `Fractions`, which are exact. The booleans take a list of `exact.Operand` and `exact.Options` and give an `exact.Output`. `exact.boolean` reads `Options.solver`; with `.Float` it fails with `.Unknown`, because that solver works on a `BMesh`. `exact.solid.boolean` is always the Exact solver.

Blender tells the processor to take 32-bit numbers below about 1.2e-38 for zero. Where meshes cut themselves, that decides which corners count as straight, so `exact.manifold.flush` and `times` do it by hand in the triangle filler and in the conversion for Manifold. `fixtures/manifold_tiny.bin` holds 32 cases that come out differently without it.

Not ported: attributes of type FLOAT4X4 and STRING, and computed normals for operands without `custom_normal` when others have free (Float3) ones; those get zeros.

Blender 5.3.1 gives points of the second and later operands the attributes of the point with the same number in the first operand. We do the same, so that results are equal; `Options.blender_points: false` gives every point its own. That setting and `Output.intersecting_edges` have not been compared with Blender.

## How it is checked

Expected values come from Blender, never from a person. `fixtures/` holds small files and the scripts that made them.

| What | Reference | Result |
|---|---|---|
| predicates | Blender's `math_boolean.cc`, linked by `predicates.cc` | 2,000,000 cases, no wrong sign. In 324 Blender's quick path is misled by underflow near 5e-324 and ours is not |
| Delaunay on doubles | `mathutils.geometry.delaunay_2d_cdt` | 40,000 cases, identical: positions as f32, edges, faces, their order and the links |
| Delaunay on fractions | the same triangles as on doubles where nothing rounds; otherwise checked for overlaps, gaps and the Delaunay condition | 1,500 random cases |
| exact booleans | the Boolean modifier, `make_fixtures.py` | 8,100 cases, identical to the last bit: positions, edges, faces, corners, their order and all attributes. Quaternions may differ by 1e-5. 2 to 4 operands, all three operations, both material modes, open and self-crossing meshes |
| exact booleans, dense | `dense.py` with 8 threads | 12 cases up to 262,144 faces. 8 identical; in the other 4 the order of the points differs, and in those it also differs between two runs of Blender |
| exact booleans, bad input | none: must not crash, indices must hold | 20,000 random meshes with NaN, infinity, huge and tiny numbers, doubled faces and repeated corners |

The large runs are made with the scripts and named in `EXACT_PREDICATES`, `EXACT_DELAUNAY`, `EXACT_CASES` and `EXACT_DENSE` (`EXACT_FUZZ` sets the rounds); the committed files are the same thing in small.

Release builds, one thread, against Blender on the same machine:

| Input | Blood | Blender |
|---|---|---|
| 100,000 points | 177 ms | 893 ms |
| 4,000 points, 300 long edges that cross | 16 ms | 81 ms |
| 3 x 3 determinant, 40-bit numbers | 145 ns | 1,704 ns with GMP rationals |

Booleans of two dense meshes, release build, 4 cores, best of 3, against the modifier's own time:

| Input faces | Blood | Blender |
|---|---|---|
| tori, 65,536 | 79 ms | 800 ms |
| tori, 262,144 | 335 ms | 2,928 ms |
| spheres, 262,144 | 342 ms | 3,105 ms |
| blocks with sides in one plane, 196,608 | 3,638 ms | 9,768 ms |

Blender's Delaunay times go through Python and so include building Python lists.

## Orders

Where Blender's result depends on the order a hash map or an unstable sort leaves things in, `exact.order` gives the same order. Meshes with 1000 faces or more get their edges in an order that in Blender depends on the number of threads; here it is the order of a machine with 8 or more. With "hole tolerant" Blender writes some triangles in the order its threads finish; ours are in the order of `blender --threads 1`.
