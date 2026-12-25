<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# node_editor

Node trees in the window: materials, worlds and lights, Geometry Nodes modifiers and tools, and compositor trees. Ported from `source/blender/editors/space_node` and `scripts/startup/bl_operators/node.py` of Blender 5.3.1.

| File | What |
|---|---|
| `table_nodes.blood`, `table_menus.blood`, `nodes/shader.blood` | written by `tools/nodes.py` inside Blender: every node type with its sockets, limits, sizes and panels, the Add menus, and the shader nodes as types of the registry |
| `kinds.blood` | reads those tables: `kind("ShaderNodeTexNoise")` |
| `space.blood` | what an editor shows, which tree that is, and `settle`, which gives nodes the sockets their settings call for |
| `layout.blood`, `pick.blood` | where everything is, as Blender lays it out, and what is under a point |
| `select`, `edit`, `links`, `add`, `trees`, `view` | the operators |
| `editor`, `controls`, `draw`, `popups`, `input`, `header` | the editor in the window |

Things to know:

- **An operator** starts with `begin(mut c)?`, which gives the tree of the current editor with every socket in place, changes `e.tree`, and ends with `finish(mut c, move e)`. A material without nodes gets them then.
- **No editor open?** Operators work on the active object's material all the same; `node.editor_set` chooses another tree.
- **Nodes go by name, sockets by identifier.** `add_copies` and `remove_nodes` keep links, frames and zone pairs right.
- **Sizes** are those of Blender at a scale of 1, so that selecting, cutting and framing give the same result. The room for a node's settings is what Blender's own drawing left for them.
- `node.set_value`, `node.editor_set` and the end points of `node.link` are not in Blender. They stand for buttons and drags, so that an agent can do all that the window can.
