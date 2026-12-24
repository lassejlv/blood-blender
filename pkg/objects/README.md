# Objects

Blender's operators for objects, collections, scenes and markers, on the document of `pkg/core`: `object.*`, `collection.*`, `scene.*` and `marker.*`. `pkg/wired` registers them.

| File | What |
|---|---|
| `select.blood`, `select_more.blood` | selecting and hiding |
| `add.blood`, `edit.blood` | adding, deleting, duplicating, joining, shading |
| `apply.blood` | applying and clearing transforms, moving origins |
| `relations.blood` | parents, collections, single users, material slots |
| `curve.blood` | joining curves |
| `collections.blood` | collections, their instances and hiding them |
| `scenes.blood` | scenes, view layers, light groups, AOVs and render views |
| `markers.blood` | timeline markers |

## Checks

`parity/checks.py` writes `parity.json` and `parity/scenes/`. A case is a scene, an operator and its properties. `parity/oracle.py` runs it in the real Blender, `parity/main.blood` here, and both write down everything that is there afterwards: all properties in `parity/fields.json`, world matrices, selection, visibility, collections, view layers, markers, users, meshes and splines.

```sh
python3 pkg/objects/parity/checks.py       # after changing a case
tools/parity/parity --from pkg/objects
```

A new operator needs one line in `checks.py`, and a line in `registry()` of `parity/main.blood`.

Left out of the comparison: node trees inside materials and lights, and texture space.
