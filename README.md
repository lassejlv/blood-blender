# Blood Blender

A port of [Blender](https://www.blender.org) 5.3.1 to [Blood](https://github.com/anomalyco/blood), for Linux and macOS, with an MCP server that lets an agent do everything a person can do in the window.

![The window: four subdivided cubes in the 3D view, and the modifiers that make them in the panel at the right](.github/pictures/modifiers.png)

One cube with a Subdivision Surface and an Array modifier.

## Status

A feature counts as done when its result matches the real Blender 5.3.1 on the same input.

<!-- status: written by tools/parity/parity readme -->
**2,093 of 4,156 features done (50.4%)**, counted on 25 December 2026.

| Area | Done | Of | Share |
|---|--:|--:|--:|
| Armature | 106 | 106 | 100.0% |
| Geometry | 21 | 21 | 100.0% |
| Function nodes | 53 | 54 | 98.1% |
| Constraint | 46 | 47 | 97.9% |
| Transform | 30 | 31 | 96.8% |
| Compositor nodes | 82 | 86 | 95.3% |
| Mesh | 153 | 162 | 94.4% |
| Modifiers | 46 | 49 | 93.9% |
| Physics | 107 | 114 | 93.9% |
| Animation | 211 | 230 | 91.7% |
| Shared nodes | 13 | 15 | 86.7% |
| Geometry nodes | 228 | 279 | 81.7% |
| Object | 213 | 270 | 78.9% |
| Node editor | 76 | 103 | 73.8% |
| 3D view | 52 | 71 | 73.2% |
| Curve | 76 | 107 | 71.0% |
| Shader nodes | 70 | 101 | 69.3% |
| Paint and sculpt | 99 | 181 | 54.7% |
| Formats | 38 | 86 | 44.2% |
| Render settings | 191 | 470 | 40.6% |
| Render | 53 | 140 | 37.9% |
| Interface | 108 | 357 | 30.3% |
| UV | 13 | 53 | 24.5% |
| Files and assets | 6 | 138 | 4.3% |
| Editors | 2 | 46 | 4.3% |

<details>
<summary>8 areas with nothing done yet</summary>

| Area | Done | Of | Share |
|---|--:|--:|--:|
| Grease pencil | 0 | 185 | 0.0% |
| Sequencer | 0 | 149 | 0.0% |
| Tools | 0 | 131 | 0.0% |
| Tracking and masks | 0 | 124 | 0.0% |
| Add-ons | 0 | 99 | 0.0% |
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
