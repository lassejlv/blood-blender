<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# geonodes

The evaluator of geometry nodes, ported from Blender 5.3.1. A `NODES` modifier runs a node tree on whatever an object holds.

## Writing a node

A node is one struct for its settings and one function. `~/blender/blender -b --factory-startup -P tools/scaffold/scaffold.py -- node GeometryNodeSetPosition` prints the struct, its enums and its sockets as Blender has them. Then run `tools/wire/wire`, which registers it.

**Values in, values out** (Math, Combine Matrix, String Length): implement `core.NodeKind`. `compute` works on whole columns and never sees geometry. It does not matter whether the inputs are single values, fields or lists: the evaluator sorts that out.

```blood
impl core.NodeKind for FunctionNodeInvertRotation {
    fn sockets(_p: Self) -> core.Sockets { .. }
    fn compute(_p: Self, mut c: core.Columns) fails { core.NodeError } {
        c.map1("Rotation", "Rotation") { q: math.Quat => q.conjugate() }?
    }
}
```

**Everything else**: implement `geonodes.GeoNode`. `nodes/set_position.blood` is the example to copy.

```blood
fn run(p: Self, mut e: Exec) fails { core.NodeError } {
    let g = e.geometry("Geometry")?          // takes the input
    let offset = e.field("Offset")?          // a field, also when it is one value
    let h = e.hold(move g)                   // lends the geometry to fields
    let at = e.on(h, Part.of(.Mesh), .Point) // where to evaluate: a domain of a component
    let got = e.evaluate(at, [offset])?      // one column for each field
    let g = e.release(h)
    e.set_geometry("Geometry", move g)
}
```

| Need | Use |
|---|---|
| one value of an input | `e.value<f32>("Scale")?`, `e.text("Name")?`, `e.menu("Mode")?` |
| values from another geometry (Sample Index) | `e.keep_values(column)` or `e.keep_geometry(g)` in `run`, `e.kept_values(e.arg_value("Table")?)` in `field` |
| the same answer for a value, a field or a list | `e.for_each_value(settings, args, type)?`, answered by `GeoNode.field` |
| several links in one socket | `e.inputs("Geometry")?`, newest link first, as Blender orders them |
| geometry inside instances too | `let o = e.open(move g)`, `for h in o.sets { .. }`, `let g = e.close(move o)` |
| write fields into attributes | `e.store(h, part, domain, selection, names, fields)?` |
| read or write attributes directly | `lookup`, `write_attribute`, `remove_attribute`, `adapt` in `attributes.blood` |
| an output that is an attribute | `let name = e.new_attribute()`, store it, `e.set_field("Out", e.attribute_field(name, type))` |
| an output that only geometry can answer (Edge Angle, Island Index) | `e.field_here(settings, args, type)` in `run`, and `GeoNode.field`, which reads `e.context()` |
| skip work nobody uses | `e.wants("Rotation")` |
| a volume grid | `e.grid("Grid")?`, `e.set_grid("Grid", g)`; `e.fields_to_grids(mask, transform, fields, inputs)?` evaluates fields on voxels, and `GeoNode.field` finds them with `e.voxels_here()` |
| only read some inputs | `lazy: true` in `@geonodes.IsGeoNode(..)`: then `e.input` runs what it needs |
| tell the user something | `e.warn(.Info, "..")`; a failure shows as an error and gives default outputs |

A node that shader trees have as well goes in `pkg/value_nodes`, on the formulas of `pkg/shade`. Its check then sweeps `tree`, and the port's side runs it without a geometry tree.

Sockets that a user adds to a node are a `Vec<SocketItem>` in its settings; `item.socket("Item_")` makes the socket.

Two things that surprise:

- Blood lets no function pointer into the evaluator's state, so a field names its node type and settings, and nothing else. Equal fields are one entry and are computed once.
- `e.held(h)` lends a view. Copy what you need out of it before you call anything on `mut e`.

## How it is checked

`parity.json` compares nodes with the real Blender, and `python3 pkg/geonodes/parity.py` writes it; the port's side is `pkg/geonodes_check`, which knows every registered node. A package with nodes of its own writes a `parity.json` with `"port": {"entry": "geonodes_check.main"}` and needs no program. The driver `node` checks one node. `oracle.py:tree` beside it checks a whole tree, zones and groups included:

```json
{"driver": "./../geonodes_check/oracle.py:tree", "feature": "node.GeometryNodeGroup"}
```

`oracle.py:modifier` puts the tree on an object as its Geometry Nodes modifier.

`oracle.py:node` is the driver `node` with every kind of geometry as input: `{"curves": [..], "offsets": [..]}`, points, Grease Pencil layers, instances and joins of them. It describes them at its top.

To see values on edges, curves, instances or layers, read them with Sample Index in a tree. Blender looks for the nearest element with Embree, so Sample Nearest is only comparable where one element is clearly the nearest.

The driver `node` reads back only the letters from space to `~`. Compare other text by its hash, in a tree that ends in Hash Value.

## Not here yet

Of the 132 features of the unit `geometry-core` these six do not count:

| Node | Why |
|---|---|
| Frame, Comment | They do nothing, so a check of them has no effect. The nodes are there. |
| Integer Vector | Nothing in a geometry tree takes its output. |
| Viewer | It has no output; what it shows only reaches the editors. Not written. |
| Group in shader and texture trees | They run in `pkg/shade` and in the old textures, not here. |

Math, Vector Math, Mix, Map Range, Clamp, Combine XYZ and Separate XYZ are in `pkg/value_nodes`, over the formulas of `pkg/shade`; `core.Columns.tree` says where geometry nodes and materials differ. The checks for them are here.

Transform Geometry leaves Grease Pencils where they are, because `core.GreasePencilLayer` has no transform. Where many elements are equally near, Sample Nearest can take another one than Embree does.

## What is here

| File | From |
|---|---|
| `tree.blood` | `geometry_nodes_lazy_function.cc`, `node_tree_zones.cc` |
| `exec.blood`, `node.blood`, `value.blood` | `NOD_geometry_exec.hh`, `BKE_node_socket_value.hh` |
| `fields.blood` | `FN_field.hh`, `field_evaluation.cc`, `geometry_fields.cc` |
| `attributes.blood`, `domains.blood`, `mix.blood` | `*_attributes.cc`, `BKE_attribute_math.hh` |
| `convert.blood` | `type_conversions.cc` |
| `format.blood`, `letters.blood` | `node_fn_format_string.cc`, `path_templates.cc`, fmt 12.1, `string_utf8.cc` |
| `nodes/rotation.blood`, `matrix.blood`, `numbers.blood`, `text.blood` | `nodes/function/nodes/*.cc` |
| `zones.blood`, `nodes/zones.blood` | `geometry_nodes_{repeat,foreach_geometry_element,closure}_zone.cc`, `extract_elements.cc`, `node_geo_simulation.cc` |
| `nodes/lists.blood`, `nodes/bundles.blood` | `node_geo_*list*.cc`, `node_geo_*bundle*.cc`, `node_geo_closure.cc`, `geometry_nodes_bundle.cc` |
| `grids.blood` | `volume_grid.cc`, `volume_grid_fields.cc`, `volume_grid_multi_function_eval.cc` |
| `join.blood` | `join_geometries.cc` |
| `elements.blood` | `mesh_copy_selection.cc`, `separate_geometry.cc`, `reorder.cc` |
| `normals.blood`, `curve_data.blood` | `mesh_normals.cc`, `geometry_component_curves.cc` |
| `nodes/duplicate.blood`, `nodes/transfer.blood` | `node_geo_duplicate_elements.cc`, `node_geo_transfer_attributes.cc` |
| `modifier.blood` | `MOD_nodes.cc` |

## Simulations and bakes

The modifier keeps the state of each simulation zone for every frame in its cache in the graph, in the format of a bake (`bake.blood`). A change starts nothing anew by itself: the simulation goes on from the state it had, and begins again at its first frame, as in Blender. Volumes and Grease Pencils are not in that format yet, so a simulation and a bake lose them.

`Exec.bake_id` numbers Bake nodes and zones by their name and the names of the group nodes around them. Blender takes random numbers instead that stay when a node is renamed; here a renamed node loses its bake.
