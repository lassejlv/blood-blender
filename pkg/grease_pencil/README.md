<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# grease_pencil

Drawings in space, ported from Blender 5.3.1. The data is `core.GreasePencilData`: layers in groups, each with frames that show drawings, and a drawing is `core.Curves`.

| File | What |
|---|---|
| `layers.blood` | which layers, frames and onion skins are shown, and where a layer lies |
| `strokes.blood` | a drawing made ready to be painted: evaluated curves, thickness, colours, corners, fills |
| `paint.blood`, `dots.blood` | the painter: Blender's stroke shaders without a GPU, with masks and blend modes |
| `inked.blood` | the painter's shapes as numbers for the GPU, and bare lines for picking |
| `lamps.blood` | the lights of the scene on strokes |
| `scene.blood` | the objects of a scene from the farthest to the nearest, and smooth edges |
| `camera.blood` | what the camera sees |
| `tree.blood`, `merge.blood` | adding, moving, removing and merging layers, groups and frames |
| `selection.blood` | which drawings, strokes and points can be edited, and which are selected |
| `regroup.blood` | taking strokes apart and putting them together: cut, split, copy, remove, reverse |
| `shape.blood` | smoothing, simplifying, merging by distance and extruding strokes |
| `clipboard.blood` | copied strokes |
| `edit/` | the operators |
| `draw/` | drawing: from pixels into space, Blender's brushes, a stroke while it is drawn, `grease_pencil.brush_stroke` |

## How strokes look

`drawn_objects(doc, graph, eye, purpose)` gathers what is shown, and `paint_over(objects, eye, depth, picture, samples, filter)` paints it over a picture. `pkg/render` does this at the end of a render, so `render.render` has the strokes in it.

In the 3D view the GPU fills the shapes: `inked(objects, eye)` gives the same quads, triangles and dots to `pkg/viewport`. Edges are smooth there without SMAA. Holdout materials show nothing in the view.

What hides a stroke: whether its curve has `hide_stroke`, and a fill needs a `fill_id` other than 0. Blender 5.3 does not look at the "Stroke" and "Fill" switches of the material any more.

One thing is not as in Blender: with Cycles, Blender hides strokes behind other objects only when the Z pass of the view layer is on. Here they are always hidden.

Not there yet: textures on strokes and fills, gradients of more than one colour, random dots, motion blur, and shader effects. The settings for them are kept in the document and in files.

## Operators

They work on the active object at the current frame, or on all selected frames when the scene edits several at once, and say what to do when they cannot. In segment mode they select single points for now: finding where strokes cross on the screen is not ported yet. Two things that look wrong are Blender's own: merging puts groups below the layers beside them and leaves a drawing that stands alone where its own layer had it, and "Duplicate Layer to New Object" turns the layers that were there white when only the copied one has a tint.

## Drawing

`begin_drawing` starts a stroke, `Pen.move_to` takes each event of the pointer, `Pen.stroke` is the stroke to show until then, and `Pen.finish` puts it into the drawing. `grease_pencil.brush_stroke` does the same with a recorded stroke; without a `view` it draws on what the camera of the scene sees. `draw_settings` and `set_draw_settings` hold the brush and the drawing plane in use, `draw_brushes()` lists the brushes Blender comes with.

`begin_erasing` and `begin_tinting` start the eraser and the tint brush in the same way; both change the drawing with every event. `Eraser.finish` tidies up after the soft eraser. The same operator runs them: the type of the brush says which. Nothing is erased or tinted at the first point of a stroke, as in Blender. Both look for strokes where they are without modifiers.

`begin_shape` starts a line, polyline, arc, curve, box or circle, and `Shape.event` takes what the pointer and the keys do, as the shape tools of Blender do; the operators `grease_pencil.primitive_*` take the control points instead. `grease_pencil.fill` and `fill_strokes` fill what is around some places, by triangles between the strokes. `grease_pencil.erase_box` and `erase_lasso` cut out a region.

Filling by pixels is not ported: Blender draws the strokes on the GPU for it.

Not ported: drawing onto surfaces and strokes, weights for new strokes, joining new strokes with others, and brushes that trim, outline or convert their stroke. The times of a stroke are not compared, because Blender takes them from the clock.

## Sculpting, colours and weights

`begin_touching` starts a stroke of one of the 18 brushes that change strokes which are there, and `Touch.pointer` takes each event of the pointer. The type of the brush says what it does and which mode it belongs to:

- **Sculpt Mode:** Smooth, Thickness, Strength, Randomize, Grab, Pull, Twist, Pinch and Clone, along any of the drawing planes. `AutoMask` keeps them to the active layer or material, or to the strokes under the pointer.
- **Vertex Paint:** Paint, Blur, Average, Smear and Replace, on strokes, fills or both.
- **Weight Paint:** Weight, Weight Blur, Weight Average and Weight Smear, in the active vertex group. They make one when there is none.

`touch_brushes()` lists the brushes Blender comes with, `touch_settings` and `set_touch_settings` hold the one in use in each mode, and `smoothing` is the brush for as long as Shift is held. The operators `grease_pencil.sculpt_paint`, `vertex_brush_stroke` and `weight_brush_stroke` run a recorded stroke, each place of which is one dab. `pkg/sculpt` spaces the dabs in a window.

Not there yet: weights that add up to one when an armature deforms the drawing, and less effect on frames further away when several are edited at once. All of them look for strokes where they are without modifiers.

Weight Smear takes the weight of one of the nearest points. When several points are in the same place on the picture, Blender's choice depends on rounding, so its cases have none.

## Checks

What needs a window in Blender runs in one on a virtual screen: `window.py` starts a Blender for each case, which takes some seconds. Parity keeps the answers. A busy machine can make a Blender miss an event of the mouse, so a brush counts only once two Blenders give the same answer.

Brushes with random settings are compared too: `luck.c` takes the place of the system's random numbers in Blender, and the port starts from the same number.

`parity.json` runs each operator here and in Blender (`oracle.py`, `checks.blood`) and compares layers, groups, masks, frames, every attribute of the strokes, materials and the selection.

`fixtures/look.py` draws two sheets and has Blender render them. The tests paint the same files and compare: the root of the mean square is below 0.03 and fewer than 0.2% of the pixels are off by more than a quarter. All of that is at edges, which Blender smooths with SMAA before it averages its eight samples.

```sh
blood build grease_pencil.picture.main -o out/picture
out/picture FILE.blend OUT.png 960 720 12     # frame 12 as the camera sees it
```
