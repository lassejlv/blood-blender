# The compositor

Runs the compositor effects of a scene: node groups that work on the rendered image, one after the other, as in Blender 5.3 (`Scene.compositor_effects`). It runs on the processor. The pixel operations are in `pkg/pixels/comp`; this package has the nodes, their sockets and settings, and the evaluator.

```blood
let state = compositor.State { moment, width, height, passes }
let out = compositor.run(c.types, c.doc, c.graph, state)   // needs std.tasks.Tasks
```

`passes` are the rendered passes by scene, view layer, view and Blender's name. `out.image` is the new Render Result, `out.viewer` what the Viewer node shows, and `out.warnings` what the nodes had to say.

| File | Ports |
|---|---|
| `scene.blood` | `scene_compositor_effects_operation.cc`: the list of effects, and where the result goes |
| `tree.blood` | `scheduler.cc`, `node_tree_evaluator.cc`: which nodes run, in which order, groups, switches, muted nodes |
| `exec.blood` | `node_operation.cc`, `COM_context.hh`: what a node is given |
| `value.blood` | `COM_result.hh`: values and images, and the types of sockets |
| `refresh.blood` | sockets that follow from the document: groups, passes, views |
| `nodes/` | the nodes, `node_composite_*.cc` |

## Add a node

Declare the struct with `core.IsNode` and `core.NodeKind`, as everywhere. What it does is a function beside it, because neither a trait nor a stored function can need `Tasks`:

```blood
fn CompositorNodeFlip.run(_p: CompositorNodeFlip, mut e: Exec) needs { std.tasks.Tasks } fails { core.NodeError } {
    let (x, y) = (e.flag("Flip X"), e.flag("Flip Y"))
    let image = e.image("Image")
    let out = pixels.comp.flip(image, x, y)
    e.put("Image", out)
}
```

Then name it in `nodes/run.blood`, in both lists. Value nodes, which other trees have too, need nothing here: `core.NodeKind.compute` runs for every pixel.

## Checks

`tools/parity/parity --from pkg/compositor` compares every node with Blender. The pictures come from a File Output node, so they keep the size and place each output has. The tolerance is 0 unless the check says otherwise. `pkg/compositor_check` is the port's side.
