# grease_pencil_fx

The modifiers of Grease Pencil objects. Each one changes the strokes that a layer shows at the current frame; the drawings in the document stay as they are.

`Influence` in `influence.blood` holds the filters that most of them share: layer, layer group, material, pass, vertex group and custom curve.

`tools/parity/parity --from pkg/grease_pencil_fx` compares them with Blender. `oracle.py` is Blender's side, `checks.blood` this one.

## Where it differs from Blender

- Line Art and Shrinkwrap are missing.
- After a Time Offset modifier, a second one still counts from the frames in the document, not from those the first one made. Build and Noise do so as well.
- Length leaves strokes of one point alone. Blender moves them towards whatever point comes next in memory.
- Texture Mapping does the same with fills of one point, which Blender maps with the next stroke's point.
- Build, one stroke after the other, counts strokes that a filter leaves out once. Blender counts some twice, and crashed in the case tried here.

Copied as they are in Blender 5.3.1:

- Array with an object offset and a constant offset takes a fourth number from the relative offset.
- Texture Mapping with a material filter gives the first strokes' fill matrices to the strokes that pass the filter.
- Envelope opens closed strokes when it adds segments.
