# bmesh

Blender's BMesh: a mesh that knows its neighbours, for anything that changes topology. Build it from a `core.Mesh`, change it, write it back.

```blood
let bm = bmesh.from_mesh(mesh, bmesh.SELECT_VERTEX)
for e in bm.edges_with(bmesh.SELECT) { let _ = bm.edge_split(e, e.v1(bm), 0.5) }
bm.to_mesh(mut mesh)
```

| In Blender | Here |
|---|---|
| `l->next->v->co` | `l.next(bm).v(bm).co(bm)` |
| `e->l == NULL` | `e.l(bm).is_nil()` |
| `v->co[0] = x` | `bm.v[v.at()].co.x = x` |
| `BM_elem_flag_test(e, BM_ELEM_TAG)` | `e.has(bm, bmesh.TAG)`; `on`, `off`, `put` set it |
| `BMO_vert_flag_test(bm, v, F)` | `v.o_has(bm, F)`; `o_on`, `o_off`, `o_put` set it |
| `BM_ITER_MESH`, `BM_ITER_ELEM` | `bm.verts()`, `v.edges(bm)`, `f.loops(bm)`: copies, so the loop may change the mesh |
| `BMO_op_exec` around an operator | `bm.push()` before, `bm.pop(After { .. })` after |
| `BMO_error_raise` | `bm.raise(.Warn, "..")` |
| `BM_ELEM_CD_GET_VOID_P(l, offset)` | `bm.ldata.float2[i].data[l.at()]`, with `i` from `find_column` |

- **Order.** A new element takes the slot that was freed last, as in Blender's memory pools, and the cycles around vertices and edges are kept the same way. So the vertices, edges, faces and corners of the result come in Blender's order.
- **Edit mode** has no BMesh of its own: `core.Mesh` holds the selection as attributes, and an operator builds a BMesh for as long as it runs.
- **Operators** of `bmesh/operators/` are in `operators/`, as methods that return what they made: `bm.extrude_face_region(geom, how)`. Modifiers call them too. The edit mode operators in `pkg/mesh_edit` add the selection around them.
- **`plan_bevel`** is the newer bevel of the node Mesh Bevel. It reads the BMesh and answers what to add and take away, so the node can carry attributes itself.
- **Left out:** multires displacement, shape keys and custom normals in edit mode. Walkers and paths that only read a mesh are in `pkg/mesh_select`.

`fixtures/edits.py` makes random edits with Blender's own `bmesh` module, and the test repeats them. `SEEDS=12` makes more of them.
