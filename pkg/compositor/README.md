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
fn CompositorNodeFlip.run(_p: CompositorNodeFlip, mut e: Exec) needs { std.tasks.Tasks } {
    let (x, y) = (e.flag("Flip X"), e.flag("Flip Y"))
    let image = e.image("Image")
    let out = pixels.comp.flip(image, x, y)
    e.put("Image", out)
}
```

Then name it in `nodes/run.blood`, in both lists. Value nodes, which other trees have too, need nothing here: `core.NodeKind.compute` runs for every pixel.

## Checks

`tools/parity/parity --from pkg/compositor` compares every node with Blender. The pictures come from a File Output node, so they keep the size and place each output has. The tolerance is 0 unless the check says otherwise. `pkg/compositor_check` is the port's side.

Two checks need a word:

- **Keying Screen.** Blender cuts the samples of a marker's pattern to bytes. Where one falls on a whole number, the last bit of a rounding decides which byte it is, so at some places Blender's own answer jumps: by 4.5e-4 at the markers of the first six cases on the frames of `pkg/tracking/shots`, when they move by 1e-7 of the picture. The cases on those frames, and on the same frames as a movie, therefore use markers where Blender moves by less than 1.7e-6. They were picked from 12 random sets by Blender alone.
- **Movies of 10 bits.** Blender's libswscale rounds on its way from whole numbers to floats, by up to 27/65535 on the film here. sRGB is at most 2.27 times as steep as that in light, which makes 0.00094, so the tolerance is 0.001.
