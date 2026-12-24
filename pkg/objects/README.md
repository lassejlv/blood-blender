# Objects

Blender's operators for objects, collections, scenes and markers, on the document of `pkg/core`: `object.*`, `collection.*`, `scene.*` and `marker.*`. `pkg/wired` registers them.

| File | What |
|---|---|
| `select.blood`, `select_more.blood` | selecting and hiding |
| `add.blood`, `add_kinds.blood`, `edit.blood` | adding, deleting, duplicating, joining, shading |
| `visual.blood` | applying what is seen, image empties, instances as real objects |
| `modes.blood` | object, edit, pose, sculpt and paint modes |
| `apply.blood` | applying and clearing transforms, moving origins |
| `relations.blood` | parents, collections, single users, material slots |
| `links.blood` | linking data and scenes, tracks, parent inverses, adding what is there |
| `tools.blood` | the operators Blender writes in Python: align, randomize, deltas, join UVs, instance faces |
| `curve.blood` | joining curves |
| `collections.blood` | collections, their instances and hiding them |
| `scenes.blood` | scenes, view layers, light groups, AOVs and render views |
| `convert.blood` | meshes, curves, metaballs and point clouds into one another |
| `geometry.blood` | what is seen as new objects, lattice cages |
| `auto_smooth.blood` | the "Smooth by Angle" modifier and its node group |
| `clipboard.blood` | copying and pasting transforms |
| `markers.blood` | timeline markers |

## Checks

`parity/checks.py` writes `parity.json` and `parity/scenes/`. A case is a scene, an operator and its properties. `parity/oracle.py` runs it in the real Blender, `parity/main.blood` here, and both write down everything that is there afterwards: all properties in `parity/fields.json`, world matrices, selection, visibility, collections, view layers, markers, users, meshes and splines.

```sh
python3 pkg/objects/parity/checks.py       # after changing a case
tools/parity/parity --from pkg/objects
```

A new operator needs one line in `checks.py`, and a line in `registry()` of `parity/main.blood`.

Left out of the comparison: node trees inside materials and lights, and texture space.

Not in a check, because the two differ on purpose or for now:

- `object.visual_geometry_to_objects` refuses objects whose modifiers make instances, and texts.
- `object.make_local`: no operator here links data from another file, so there is nothing to make local. `ALL` deselects, as in Blender.
- `object.shade_auto_smooth` adds Blender's modifier and node group, but some of its nodes are not ported, so the shading stays as it was.
- `object.paste_transform` pastes onto the object. Onto keys it refuses, as Blender does without auto-keying, and it cannot mirror over a bone.
- The clipboard: Blender has none without a window, so `oracle.py` puts a stand-in under Blender's own script.
- `object.track_set` adds the same constraints, but nothing evaluates constraints yet, so the objects do not turn.
- `object.speaker_add`: Blender also makes an animation track with a sound strip, and there is no animation data here yet.
- The points of a lattice in edit mode: Blender shows numbers from anywhere.
- The users of a collection after `object.make_links_data` or `object.duplicates_make_real` takes it from an instancer: Blender forgets to count one user less. Such a case names it in `miscounted`, and its count is left out.
- `object.parent_no_inverse_set` with a loop among the selected objects: Blender sets the others and reports an error, here nothing changes.

Copied although it looks like a mistake in Blender: `object.transforms_to_deltas` with reset leaves the rotation order on XYZ.
