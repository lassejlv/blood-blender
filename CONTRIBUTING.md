# Contributing

Everything the program can do goes through three lists: data-blocks, operators, and the modifiers and nodes. The window, the command line and agents all read them, so what you add here appears in all of them, with undo, properties by path and descriptions already working.

The code below is copied from the repository, and a test fails when it no longer matches.

## Before you push

```sh
tools/wire/wire        # after cloning, after pulling, and after adding an operator, modifier or node
blood check && blood test && blood lint && blood build app.main -o out/blood-blender
```

`tools/wire/wire` writes `pkg/wired`, the list of every operator, modifier and node from any package. Git ignores it, so adding something touches only your own package. Without it Blood says that `wired` is not a workspace member.

- `blood test pkg/ops` runs one package. Use the path: a bare name also matches the names of tests.
- New files start with `// SPDX-License-Identifier: GPL-3.0-or-later`, and ported ones name the Blender source they come from.
- Compare with the real Blender. Put a script in your package's `fixtures/` that writes what Blender 5.3.1 gives, commit both the script and its output, and say in the test how close the numbers are. Never type an expected value by hand when Blender can give it.
- `tools/scaffold/scaffold.py` prints the declaration of any operator, modifier, node or type, with Blender's names, defaults, limits and descriptions:

  ```sh
  ~/blender/blender -b --factory-startup -P tools/scaffold/scaffold.py -- operator mesh.primitive_cube_add
  ```

## Add an operator

A struct holds the properties. Its doc comment is the description, and `@core.Rna(..)` sets labels, limits and units.

```blood
// pkg/modifiers/stack.blood
/// Move modifier up in the stack
@derive(core.Rna, std.Default, ops.Op)
@ops.Op(id: "object.modifier_move_up", name: "Move Up Modifier")
pub struct ModifierMoveUp {
    /// Name of the modifier to edit
    @core.Rna(hidden: true)
    modifier: str = "",
}
impl ops.Operator for ModifierMoveUp {
    fn op_poll(c: ops.Context) -> Option<str> { stack_poll(c) }
    fn op_exec(mut c: ops.Context, p: Self) -> ops.Status fails { ops.Error } {
        let i = active_modifier(c, p.modifier)?
        if i == 0 { return .Cancelled }
        let ob = c.doc.active()
        if stack_move(mut c, ob, i, i - 1) { .Finished } else { .Cancelled }
    }
}
```

Then run `tools/wire/wire`. Outside `pkg/ops`, write `ops.Operator`, `ops.Context` and so on.

- `op_poll` says why the operator cannot run now, in words that tell what to do. `op_exec` changes the document.
- To change nothing, answer `.Cancelled`. To give up, `fail .Failed("why, and what to do")`. Either way everything already done is taken back.
- Read with `c.doc.main.objects.at(p)`, and change with `edit(p)`, which gives a slice of one. `edit_part(p, .Positions)` saves only that part for undo, which matters for large meshes.
- World matrices and meshes with modifiers applied are in `c.graph`. Call `c.update()` first, and again after changing something they depend on.
- `c.info` and `c.warn` tell whoever ran it something. `ops.call(mut c, Other { .. })` runs another operator as part of this one.
- Operators do not touch the disk. Name the files to read in `op_reads`, take them with `c.file(path)`, and hand back new ones with `c.write_file`.
- `@core.Rna(flatten: true)` puts the properties of another struct among the operator's own. Every operator that adds an object does this with `ops.Placement`.

## Add a modifier

The struct holds the settings. `modify` changes the mesh, or fails before changing anything; the message is then shown on the object. One that makes or reads more than a mesh has `modify_geometry` instead.

```blood
// pkg/modifiers/stack_session_tests.blood
/// Move the vertices up
@derive(core.Rna, std.Default, core.IsModifier)
@core.IsModifier(id: "TEST_LIFT", name: "Lift")
struct TestLift { height: f32 = 1.0 }

impl core.ModifierKind for TestLift {
    fn modify(p: Self, _c: core.ModifierContext, mut m: core.Mesh) fails { core.ModifierError } {
        if p.height < 0.0 { fail core.ModifierError { why: "the height is below 0" } }
        for v in mut m.positions { v.z += p.height }
    }
}
```

Run `tools/wire/wire`. After that, `object.modifier_add` takes its id, and the dependency graph runs it when its object, its settings or anything they point at changes.

## Add a node

```blood
// pkg/core/nodes_tests.blood
/// Adds two numbers, or multiplies them
@derive(core.Rna, std.Default, core.IsNode)
@core.IsNode(id: "TestMath", name: "Math")
struct TestMath { multiply: bool = false }

impl NodeKind for TestMath {
    fn sockets(p: Self) -> Sockets {
        Sockets { inputs: [socket("A", .Value, .Single(1.0)), socket("B", .Value, .Single(if p.multiply { 2.0 } else { 1.0 }))], outputs: [socket("Value", .Value, .None)] }
    }
    fn compute(p: Self, mut c: Columns) fails { NodeError } {
        if p.multiply { c.map2("A", "B", "Value") { a: f32, b: f32 => a * b }? } else { c.map2("A", "B", "Value") { a: f32, b: f32 => a + b }? }
    }
}
```

Run `tools/wire/wire` here too. `sockets` may depend on the settings. `compute` works on many elements at once, and is for nodes whose outputs are values that follow from their inputs; a node that needs geometry implements `geonodes.GeoNode` instead.

## Add a kind of data-block

Declare the struct in `pkg/core/types/`. Pointers to other data-blocks are `Ptr`; they are found, cleared and remapped without more code.

```blood
// pkg/core/types/world.blood
/// World data-block describing the environment and ambient lighting of a scene
@derive(core.Rna, std.Default)
pub struct World {
    /// Color of the background
    @core.Rna(min: "0.0", soft_max: "1.0", unit: "color")
    color: math.Vec3 = math.Vec3 { x: 0.05, y: 0.05, z: 0.05 },
    /// Lightgroup that the world belongs to
    lightgroup: str = "",
    /// The shader nodes
    node_tree: Ptr = Ptr.NONE,
}

impl Block for World {
    fn block_kind() -> Kind { .World }
}
```

Add the kind to `core.Kind`, and a store for it to `core.Main`:

```blood
// pkg/core/main.blood
    worlds: Store<World> = Store {},
```

Undo, unique names, users, `data.new`, `data.set` and `read` work from there. When it holds a list of pointers that must not have gaps, implement `block_unlinked` as `Collection` does. When it holds large arrays that change on their own, implement `block_save` and `block_swap` as `Mesh` does.

## Try it

```sh
out/blood-blender run mesh.primitive_cube_add '{"size": 3}'
out/blood-blender describe object.modifier_add
claude mcp add blood-blender -- $PWD/out/blood-blender mcp
```

When an answer of the MCP server changes on purpose, record the session of `app/fixtures/session.py` again.
