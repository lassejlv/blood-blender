# geom

Blender 5.3.1's general geometry library, in Blood: search trees, distances and intersections, and what the mesh tools share. It takes and returns flat arrays and knows nothing about documents. License: GPL-3.0-or-later; `kd/kdtree_new.blood` is BSD-2-Clause, `hull/convexhull_3d.blood` is zlib.

Functions keep Blender's names without `BLI_`, all under `geom.`. Mesh arrays are the ones of `core.Mesh`: `[math.Vec3]` positions, `[u32]` offsets and corners, `[[u32; 2]]` edges, `[[u32; 3]]` corner triangles.

## What is here

| Part | Public names | Blender file |
|---|---|---|
| kd-tree, `kd/kdtree.blood` | `KdTree`: `kdtree_new`, `kdtree_from_points`, `insert`, `balance`, `find_nearest`, `find_nearest_cb`, `find_nearest_n` (`_into`, `_with_len_squared_cb`), `range_search` (`_into`, `_cb`, `_with_len_squared_cb`), `calc_duplicates_fast`, `calc_duplicates_cb`; `kd1`, `kd2`, `kd3` | `blenlib/BLI_kdtree.hh` |
| kd-tree of geometry nodes, `kd/kdtree_new.blood` | `KdTreeNew`: `kdtree_new_build` (`_indices`, `_2d`), `find_nearest`, `find_nearest_filtered`, `find_nearest_n`, `foreach_in_radius`, `find_in_radius`, `count_in_radius`, `calc_duplicates` (`_ordered`), `tree_indices` | `blenlib/BLI_kdtree_new.hh`, `intern/kdtree.cc` |
| Bounding volume tree, `bvh/` | `BvhTree`: `bvhtree_new`, `insert`, `balance`, `update_node`, `update_tree`, `find_nearest` (`_box`, `_first`, `_optimal_order`, `_projected`, `_projected_box`), `ray_cast` (`_box`, `_all`), `range_query`, `overlap`, `overlap_twice`, `overlap_self`, `overlap_limited`, `intersect_plane`, `get_bounding_box`; `bvhtree_bb_raycast` | `blenlib/intern/BLI_kdopbvh.cc` |
| Trees of meshes, `bvh/mesh.blood` | `bvhtree_from_corner_tris`, `bvhtree_from_some_corner_tris`, `bvhtree_from_edges`, `bvhtree_from_verts`, `nearest_on_corner_tris`, `corner_tris_in_range`, `ray_cast_corner_tris`, `ray_cast_verts`, `ray_cast_edges`, `nearest_on_edges`, `bvhtree_overlap_corner_tris`, `overlap_self_corner_tris` | `blenkernel/intern/bvhutils.cc`, `python/mathutils/mathutils_bvhtree.cc` |
| Intersection, distance, areas, weights, planes, projection, `prim/` | 209 functions with Blender's names, from `isect_ray_tri_watertight_v3` and `closest_on_tri_to_point_v3` to `interp_weights_poly_v3`, `area_poly_v3`, `normal_poly_v3`, `axis_dominant_v3_to_m3`, `perspective_m4` and `lasso_is_point_inside`: `blood map --sig pkg/geom/prim` lists them | `blenlib/intern/math_geom.cc`, `math_geom_inline.cc`, `BLI_math_geom.hh`, `lasso_2d.cc` |
| Triangulation, `tri/` | `polyfill_calc`, `polyfill_beautify`, `corner_tris_calc` (`_with_normals`, `_par`), `vert_tris_from_corner_tris`, `corner_tri_get_real_edges`; `heap_*`, `heapsimple_*` | `polyfill_2d.cc`, `polyfill_2d_beautify.cc`, `mesh_tessellate.cc`, `BLI_heap.cc`, `BLI_heap_simple.cc` |
| Triangulating meshes, `tri/` | `mesh_triangulate`, `triangulate_corner_tris`, `mesh_calc_edges`; `bm_mesh_triangulate`, `bm_beautify_fill`, `bm_triangle_fill`: they return where each face, corner and edge comes from, so attributes can follow | `geometry/intern/mesh_triangulate.cc`, `mesh_calc_edges.cc`, `bmesh_triangulate.cc`, `bmesh_beautify.cc`, `bmo_triangulate.cc` |
| Filling outlines, `tri/scanfill.blood` | `scanfill_begin`, `scanfill_vert_add`, `scanfill_edge_add`, `scanfill_calc` (`_ex`, `_self_isect`), `tessellate_polygon` | `blenlib/intern/scanfill.cc`, `scanfill_utils.cc`, `displist.cc` |
| Normals and topology, `normals/` | `normals_calc_faces`, `normals_calc_verts`, `normals_calc_corners`, `normals_corner_custom_set`, `edges_sharp_from_angle_set`, `build_vert_to_face_map` and the other maps | `mesh_normals.cc`, `mesh_mapping.cc`, `offset_indices.cc` |
| Welding, `merge/` | `merge_targets_by_distance`, `merge_targets_connected`, `mesh_merge_verts`, `point_merge_by_distance`, `merge_points`; `MergeMap` with `mix_f32`, `mix_vec2`, `mix_vec3`, `mix_vec4`, `mix_i32`, `mix_bool` | `geometry/intern/mesh_merge_verts.cc`, `point_merge.cc` |
| Tangents and corner normals, `normals/` | `calc_uv_tangent_tris_quads`, `calc_uv_tangents`, `calc_orco_tangents`; `mesh_corner_normals`, which gives what `mesh.corner_normals` holds, and `normals_calc_corners_par` | `mikktspace.cc`, `mesh_tangent.cc`, `mesh_normals.cc` |
| Noise, `noise/`, all under `geom.noise` | hashes, `perlin_*`, `voronoi_*`, `fractal_voronoi_*`, `gabor_*`, each with a dimension at the end and many with an `_array` form; the older `generic_noise`, `turbulence`, `mg_*`, `voronoi`, `cell` | `blenlib/intern/noise.cc`, `noise_c.cc` |
| Solvers, `solve/` | `linear_solver_*`, `SparseMatrix`, `SparseLu`, `SparseCholesky`, `eigen_solve_selfadjoint_m3`, `svd_m3`, `invert_m4_m4`, `tridiagonal_solve`, `newton3d_solve`, `filter_kernel_value` | `intern/eigen`, `blenlib/intern/math_solvers.cc`, `math_filter.cc` |
| Smoothing, `smooth/` | `mesh_smooth`, `corrective_smooth` (`_deltas`, `_verts`), `laplacian_smooth`; `bm_smooth_vert`, `bm_smooth_laplacian`, `bm_mesh_calc_volume` | `MOD_smooth.cc`, `MOD_correctivesmooth.cc`, `MOD_laplaciansmooth.cc`, `bmo_utils.cc`, `bmo_smooth_laplacian.cc` |
| Convex hull in 3D, `hull/convexhull_3d.blood` (zlib licence) | `convex_hull_3d`, `convex_hull_mesh`, `convex_hull_triangles` | `extern/bullet2/.../btConvexHullComputer.cpp`, `node_geo_convex_hull.cc`, `bmo_hull.cc` |
| Box packing, `hull/boxpack_2d.blood` | `box_pack_2d`, `box_pack_2d_fixedarea` | `blenlib/intern/boxpack_2d.cc` |
| 2D hull, random numbers and small tools, `hull/` | `convexhull_2d`, `convexhull_aabb_fit_points_2d`, `RandomNumberGenerator`, `rng_*`, `halton_*`, `hammersley_1d`, `Quadric`, `covariance_*`, `jitter_init`, `voxel_sample_trilinear`, `DisjointSet` | `convexhull_2d.cc`, `rand.cc`, `quadric.cc`, `math_statistics.cc`, `jitter_2d.cc`, `voxel.cc` |

## Same as Blender

The order of results is Blender's as well as their values. Where the port differs on purpose, the function says so. Functions built on sine, cosine and the like can differ in the last digits, because Blood's are not glibc's; their tests state the tolerance. Fixtures are in `tests/data`, and the first lines of each name its source:

- the real 5.3.1 binary, by a script in `tests/gen/*.py` (`blender --background --python FILE`), or
- a C++ program on the unmodified 5.3.1 source with the release build's flags, `tests/gen/*.cc` (`build_oracle.sh`), for what Python cannot reach.

## Speed

A million elements, one thread, AMD EPYC, milliseconds: `blood bench -k kdtree`, `blood bench -k bench_bvh`, and `tests/gen/bench_*.cc` for Blender. Blood's numbers are medians, Blender's the best of seven. The last two rows time Blender through Python, which adds a little.

| | Blender | Blood |
|---|---|---|
| kd-tree: build / 100k nearest / 100k 8 nearest | 248 / 2374 / 3615 | 227 / 2095 / 4495 |
| kd-tree: merge by distance | 2185 | 1838 |
| new kd-tree: build / 100k nearest / 100k 8 nearest | 86 / 267 / 812 | 61 / 131 / 263 |
| new kd-tree: merge by distance | 467 | 324 |
| BVH: build / refit | 748 / 99 | 444 / 89 |
| BVH: 100k rays / 100k nearest on surface | 2345 / 1617 | 1636 / 1312 |
| BVH: overlap with itself | 1168 | 1276 |
| 3D hull: points in a cube / on a ball | 744 / 2501 | 526 / 1454 |
| 1,000 boxes packed | 191 | 106 |
| Triangulate node, Beauty, a million quads | 802 | 277 |
| Beautify fill, 100k triangles | 263 | 82 |

## Not here yet

- Being ported: tangents, smoothing, Laplacian deform and heat weights.
- `use_dissolve` of `bm_triangle_fill`: it joins faces with BMesh's general tools.
- Shrinking a 3D hull, which only the rigid bodies use.
- The Convex Hull operator's sorting of its input into interior, unused and holes: it reads the state of a BMesh. `convex_hull_triangles` is where it starts.
- Threads in tree builds; Blender uses them above 1,024 (BVH) and 10,000 (kd-tree) elements. The results do not depend on it.
- The 18-DOP: nothing in Blender uses it, and its split axes come from another node's memory.
- `bke::bvh::Tree`, which wraps Embree.
- Exact arithmetic, constrained Delaunay and booleans are in `pkg/exact`.
