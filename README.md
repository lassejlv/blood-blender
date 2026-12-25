# Blood Blender

A port of [Blender](https://www.blender.org) 5.3.1 to [Blood](https://github.com/anomalyco/blood), for Linux and macOS, with an MCP server that lets an agent do everything a person can do in the window.

![The window: four subdivided cubes in the 3D view, and the modifiers that make them in the panel at the right](.github/pictures/modifiers.png)

One cube with a Subdivision Surface and an Array modifier.

## Status

A feature counts as done when its result matches the real Blender 5.3.1 on the same input.

<!-- status: written by tools/parity/parity readme -->
**1,663 of 4,156 features done (40.0%)**, counted on 24 December 2026.

| Area | Done | Of | Share |
|---|--:|--:|--:|
| Geometry | 21 | 21 | 100.0% |
| Function nodes | 53 | 54 | 98.1% |
| Transform | 30 | 31 | 96.8% |
| Armature | 101 | 106 | 95.3% |
| Physics | 107 | 114 | 93.9% |
| Modifiers | 45 | 49 | 91.8% |
| Animation | 210 | 230 | 91.3% |
| Shared nodes | 13 | 15 | 86.7% |
| Mesh | 132 | 162 | 81.5% |
| Constraint | 37 | 47 | 78.7% |
| Object | 206 | 270 | 76.3% |
| 3D view | 52 | 71 | 73.2% |
| Curve | 76 | 107 | 71.0% |
| Shader nodes | 66 | 101 | 65.3% |
| Geometry nodes | 173 | 279 | 62.0% |
| Paint and sculpt | 99 | 181 | 54.7% |
| UV | 13 | 53 | 24.5% |
| Interface | 84 | 357 | 23.5% |
| Render settings | 109 | 470 | 23.2% |
| Render | 27 | 140 | 19.3% |
| Files and assets | 6 | 138 | 4.3% |
| Editors | 2 | 46 | 4.3% |
| Formats | 1 | 86 | 1.2% |

<details>
<summary>10 areas with nothing done yet</summary>

| Area | Done | Of | Share |
|---|--:|--:|--:|
| Grease pencil | 0 | 185 | 0.0% |
| Sequencer | 0 | 149 | 0.0% |
| Tools | 0 | 131 | 0.0% |
| Tracking and masks | 0 | 124 | 0.0% |
| Node editor | 0 | 103 | 0.0% |
| Add-ons | 0 | 99 | 0.0% |
| Compositor nodes | 0 | 86 | 0.0% |
| Python | 0 | 57 | 0.0% |
| Image editor | 0 | 49 | 0.0% |
| Texture nodes | 0 | 45 | 0.0% |

</details>
<!-- /status -->

What you can do today:

- **In the window:** turn, move and zoom the view, select objects, move, rotate and scale them, add meshes, search all operators with F3, undo, scrub the timeline, and split, resize and switch the editors.
- **From the command line, or with an agent over MCP:** all operators there are so far. They add and edit meshes, select, move and rotate, stack modifiers, and render with a port of Cycles that runs on the processor. An agent can also look at the scene, from the camera or any side.
- **Files:** open and save .blend files of Blender 5.0 and later, not from the window yet. What this program has no place for stays in the file.

What is missing: sculpting, painting, UV editing, the node editors, playing an animation, simulations, compositing, video editing and Python scripts. For some of these the calculations are ported and wait for their operators.

## Pictures

| ![Two boxes, one of them with the coloured rings for rotating it](.github/pictures/rotate.png) | ![The same window with macOS window buttons](.github/pictures/mac.png) |
|---|---|
| Turning an object with the rotate gizmo, on Linux. | The same app on macOS. |

![Two pictures of a marble ball, a golden ring and a striped ball on a chequered floor, which look the same](.github/pictures/cycles-and-blood.jpg)

One scene in Blender's Cycles on the left, and in our path tracer on the right.

![The word Blood inside a knot of red ribbons](.github/pictures/curves.jpg)

Curves and text turned into meshes by our code. Blender rendered the picture.

## Try it

```sh
out/blood-blender run mesh.primitive_cube_add '{"size": 3, "location": [3, 0, 0]}'
out/blood-blender find smooth
claude mcp add blood-blender -- $PWD/out/blood-blender mcp      # let an agent work in it
```

[CONTRIBUTING.md](CONTRIBUTING.md) shows how to add an operator, a modifier, a node or a kind of data-block.

## Layout

| Folder | What it is |
|---|---|
| `app/` | the program: command line, MCP server, later the window |
| `pkg/core/` | the document: data-blocks, scenes, objects, meshes, undo, dependency graph |
| `pkg/ops/` | the operator registry and the operators |
| `pkg/mcp/` | the MCP server |
| `pkg/python/` | Python scripts, with `bpy` and the modules beside it |
| `pkg/<name>/` | one algorithm library each, with no knowledge of the document |
| `tools/<name>/` | tools for building and measuring the port |

A folder in `pkg/` or `tools/` with a `package.blood` joins the workspace by itself. Nothing else has to be edited.

## Build

Blood 0.0.22 and `lld` are needed.

```sh
tools/wire/wire                  # after cloning and after pulling: lists all operators
blood check                      # every package
blood check && blood test && blood lint && blood build app.main -o out/blood-blender
```

`package.lock` is shared. After adding a dependency, or on a conflict in that file, run `blood pkg lock`.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). This is a port of Blender, which is copyright the Blender Authors.
