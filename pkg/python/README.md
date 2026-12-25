# Python

Runs Python scripts on a document, with Blender's modules: `bpy`, `bmesh`, `mathutils`, `bl_math`, `idprop`, and `bpy_extras`. CPython is a library that is opened when the first script runs, so the program builds and starts without it.

```blood
let p = python.Python.new()
let out = p.run(mut session, python.Script { path, text, argv })?   // needs python.Host and std.sys
```

`out.printed` is what the script printed (with `capture`), `out.error` its traceback and `out.status` its exit status. All that a script changes is one undo step.

## Where Python comes from

`pkg/python/fetch.sh [FOLDER] [linux|macos]` makes a folder of about 140 MB: CPython 3.13 from python-build-standalone, NumPy, and the scripts that come with Blender 5.3.1. The program looks for it in this order: `BLOOD_BLENDER_PYTHON` alone if it is set, `python` beside the program, `../Resources/python` (a Mac app), and the person's data folder. When there is none, the error names the folders and this script. The Mac side is written from the source and has not run yet.

## How it works

| Part | What it does |
|---|---|
| `host/host.c` | opens libpython with the stable interface only, and runs Python on a stack of its own. C, because Blood cannot call CPython |
| `run.blood`, `wire.blood` | start a script, and answer its questions: `_blood.call("doc.get", ..)`. Values cross as tagged bytes |
| `answer.blood` | the questions: documents, objects, scenes, nodes, operators |
| `mathutils.blood`, `geometry.blood`, `trees.blood`, `mesh.blood` | the calculations |
| `bm.blood`, `bm_layers.blood`, `bm_ops.blood` | the meshes of `bmesh`, their attributes, and which function each operator of `bmesh.ops` calls |
| `lib/mathutils` | the classes and functions of `mathutils` |
| `lib/bmesh` | the classes and functions of `bmesh`; `_table.py`, made by `tools/bmesh_ops.py`, has the arguments and results of its operators |
| `lib/_bpy` | what Blender's own `bpy` builds on. In Blender that is a C module |

Blender's Python files run as they are: `bpy/__init__.py`, `_bpy_types.py`, `bpy_extras`, the panels in `bl_ui`, and the Cycles add-on with its settings.

**Types.** `lib/_bpy/rna.json.xz` says what each type of `bpy.types` is called, based on and has, and how it starts out. `tools/rna.py` makes it inside the real Blender. A property then goes to the property system of `pkg/core` by its path, so what the document has there needs no code here. `getter`, `setter` and `sources` in `lib/_bpy` are for what the document stores in another way, such as the vertices of a mesh, or not at all, such as `matrix_world`.

**Made inside Blender.** `tools` has the scripts that make the other tables too: `keymaps.json`, `sockets.json`, `options.json` (options of operators) and `startup.json.xz` (window, screens, workspaces, palette and line style of a new file). `units.py` and `macros.py` read Blender's source.

**Kept, not saved.** `pkg/core` has no place for texts, brushes, palettes, textures, masks, line styles, particle settings, screens and workspaces. `lib/_bpy/kept.py` holds them while the program runs, and a warning says so once.

**Drivers.** The update of the scene works out simple expressions itself. What needs Python it leaves in `Doc.asked`; `lib/_bpy/drivers.py` answers and updates again. The app does not answer yet, so there such a driver keeps its last value unless a script runs.

**What is missing.** `gpu`, `gpu_extras`, `blf`, `aud` and `freestyle`. Modifiers of F-curves cannot be reached. Keymaps and draw handlers are kept, but no window uses them yet. A property that the document does not have reads as Blender's default. What a script sets there is kept while the program runs, and a warning says once that it changes nothing. A function that is missing raises `NotImplementedError`, an operator that is missing the `AttributeError` that Blender raises for a name it does not know.

## Checks

`pkg/python_check` runs a file with every operator there is, and asks the questions in `pkg/python_check/checks` in Blender and here:

```sh
blood build python_check.main --opt 0 -o out/py && out/py SCRIPT.py [ARGUMENTS..]
tools/parity/parity --from pkg/python_check
```
