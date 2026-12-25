<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# geonodes_mesh

Geometry nodes over meshes, ported from Blender 5.3.1 for the evaluator in [geonodes](../geonodes/README.md).

`python3 pkg/geonodes_mesh/parity.py` writes `parity.json`, and `tools/parity/parity --from pkg/geonodes_mesh` compares every node with the real Blender. `cases.py` holds the short ways to write test trees: `result` compares the geometry a node makes, with outputs that are attributes stored on it, and `table` reads a field on every element of a domain.

| File | Nodes |
|---|---|
| `plain_primitives.blood`, `round_primitives.blood` | Cube, Grid, Mesh Line, Mesh Circle, Ico Sphere, Cone, Cylinder, UV Sphere |
| `topology.blood` | Corners of Edge, Face and Vertex, Edges of Vertex and Corner, Face and Vertex of Corner, Offset Corner in Face |
| `measures.blood` | Edge Angle, Edge, Face and Vertex Neighbors, Edge Vertices, Face Area, Is Face Planar, Mesh Island, Is Edge and Face Smooth, Material Index |
| `groups.blood` | Face Group Boundaries, Edges to Face Groups, Shortest Edge Paths, Edge Paths to Selection, Cluster by Connected and by Distance |
| `edits.blood` | Flip Faces, Triangulate, Split Edges, Merge by Distance, Subdivide Mesh, Subdivision Surface |
| `extrude.blood` | Extrude Mesh |
| `bevel.blood` | Mesh Bevel, with `BMesh.plan_bevel` in [bmesh](../bmesh/README.md) |
| `boolean.blood` | Mesh Boolean, with the solvers Exact, Float and Manifold |
| `sample.blood`, `weigh.blood` | Proximity, Raycast, Sample Nearest Surface, Sample UV Surface |
| `scatter.blood` | Distribute Points on Faces, Instance on Points |
| `scale.blood` | Scale Elements, Set Mesh Normal |
| `unwrap.blood` | UV Unwrap, Pack UV Islands, UV Tangent |
| `dual.blood` | Dual Mesh |
| `shapes.blood` | Bounding Box, Convex Hull, Mesh to Points, Edge Paths to Curves |
| `face_sets.blood` | Face Set, Set Face Set |
| `shading.blood` | Material, Set Material, Set Material Index, Replace Material, Material Selection, Set Shade Smooth |

Blender's order of new edges in a mesh of 1,000 faces or more depends on how many threads the machine has, so the checks of a cube stay below that.
