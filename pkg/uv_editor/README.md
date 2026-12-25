<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# uv_editor

The UV editor in the window. `app/uv.blood` gives it an area of the screen.

- `editor.blood` keeps what it shows: the UVs from the document, and what the mouse is doing.
- `draw.blood` draws that into a picture (`raster.blood`), which the window shows as an image. A mesh has more edges than a canvas of `ui` takes.
- `input.blood` turns the mouse and keys into operators of `uv_edit` and `image_editor`.
- `view.blood` has the header, the keys and the menus.

A move, rotation or scale changes the document while the mouse moves, as a step that the next one replaces. At the end one step is left.

Not here yet: an image behind the UVs, circle select, proportional editing, snapping of a move, the tools in a toolbar, and more than one UV editor in a workspace.
