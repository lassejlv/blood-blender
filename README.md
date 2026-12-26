# Blood Blender

A port of [Blender](https://www.blender.org) 5.3.1 to [Blood](https://github.com/anomalyco/blood), for Linux and macOS, with an MCP server that lets an agent do everything a person can do in the window.

![The window: four subdivided cubes in the 3D view, and the modifiers that make them in the panel at the right](.github/pictures/modifiers.png)

One cube with a Subdivision Surface and an Array modifier.

## Status

A feature counts as done when its result matches the real Blender 5.3.1 on the same input.

<!-- status: written by tools/parity/parity readme -->
**2,721 of 4,156 features done (65.5%)**, counted on 26 December 2026.

| Area | Done | Of | Share |
|---|--:|--:|--:|
| Armature | 106 | 106 | 100.0% |
| UV | 53 | 53 | 100.0% |
| Geometry | 21 | 21 | 100.0% |
| Constraint | 46 | 47 | 97.9% |
| Compositor nodes | 83 | 86 | 96.5% |
| Curve | 103 | 107 | 96.3% |
| Mesh | 155 | 162 | 95.7% |
| Function nodes | 51 | 54 | 94.4% |
| Modifiers | 46 | 49 | 93.9% |
| Paint and sculpt | 169 | 181 | 93.4% |
| Physics | 105 | 114 | 92.1% |
| Animation | 211 | 230 | 91.7% |
| Node editor | 91 | 103 | 88.3% |
| Sequencer | 131 | 149 | 87.9% |
| Transform | 27 | 31 | 87.1% |
| Shared nodes | 13 | 15 | 86.7% |
| Geometry nodes | 230 | 279 | 82.4% |
| Object | 217 | 270 | 80.4% |
| 3D view | 55 | 71 | 77.5% |
| Image editor | 35 | 49 | 71.4% |
| Shader nodes | 69 | 101 | 68.3% |
| Grease pencil | 116 | 185 | 62.7% |
| Interface | 196 | 357 | 54.9% |
| Render settings | 222 | 470 | 47.2% |
| Formats | 38 | 86 | 44.2% |
| Render | 57 | 140 | 40.7% |
| Tracking and masks | 34 | 124 | 27.4% |
| Editors | 7 | 46 | 15.2% |
| Tools | 17 | 131 | 13.0% |
| Files and assets | 17 | 138 | 12.3% |

<details>
<summary>3 areas with nothing done yet</summary>

| Area | Done | Of | Share |
|---|--:|--:|--:|
| Add-ons | 0 | 99 | 0.0% |
| Python | 0 | 57 | 0.0% |
| Texture nodes | 0 | 45 | 0.0% |

</details>
<!-- /status -->

What you can do today:

- **In the window:** look around, select, move, rotate, scale and add objects, and edit meshes. Sculpt with 16 brushes. Build materials, compositor effects and geometry nodes in the node editors, and see the resulting numbers in the Spreadsheet. Play animations and simulations, render with F12, write texts, and undo. Open, save, import and export files from the File menu, and find any operator with F3.
- **From the command line, or with an agent over MCP:** everything above and more, over 2,200 operators, modifiers and nodes in all. That includes:
  - UV unwrapping, painting on meshes and images, curves, 3D text, hair, and editing Grease Pencil drawings
  - armatures, constraints, drivers and shape keys
  - cloth, soft bodies, rigid bodies, particles and smoke
  - cutting video and mixing its sound
  - looking at the scene, from the camera or any side
- **Rendering:** with a port of Cycles that runs on the processor, or with a port of EEVEE that runs on Vulkan or Metal. Pictures go through the compositor, and animations become image files or movies.
- **Files:** .blend files of Blender 5.0 and later, both ways; what this program has no place for stays in the file. glTF, FBX, OBJ, STL and PLY, both ways.

What is missing:

- **In the window:** the image and UV editors, the graph editor, the video sequencer, the file browser and the Python console. An area set to one of them says that it is not available yet. Painting, drawing with Grease Pencil and combing hair work through operators, not with the mouse. The 3D view shows solid, wireframe and X-ray, not materials and lights.
- **Everywhere:** running Python scripts and add-ons from the program (`bpy`, `bmesh` and `mathutils` work so far as a package of their own, `pkg/python`), motion tracking, liquids, volume grids in geometry nodes, rendering Cycles on the graphics card, the denoiser, Alembic and USD, and linking from other .blend files. No operator adds a Grease Pencil object yet; those in a .blend can be edited and rendered. EEVEE draws single pictures; Cycles draws its animations.

## Pictures

| ![Two boxes, one of them with the coloured rings for rotating it](.github/pictures/rotate.png) | ![The same window with macOS window buttons](.github/pictures/mac.png) |
|---|---|
| Turning an object with the rotate gizmo, on Linux. | The same app on macOS. |

![Two pictures of a marble ball, a golden ring and a striped ball on a chequered floor, which look the same](.github/pictures/cycles-and-blood.jpg)

One scene in Blender's Cycles on the left, and in our path tracer on the right.

![A small round planet with pines, flowers and moss all over it](.github/pictures/planet.jpg)

A planet made with geometry nodes: 678,783 points, as many as in Blender, and rendered here. [The commands that make it](pkg/geonodes_scene/examples/planet.jsonl) run with `out/blood-blender script`.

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
| `app/` | the program: command line, MCP server and the window |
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
