# Parity

How much of Blender 5.3.1 the port covers, counted feature by feature against the real Blender.

```sh
tools/parity/parity                                  # the score
tools/parity/parity readme                           # the score, written into the top README.md
tools/parity/parity --json                           # the same as JSON; also in out/parity/score.json
tools/parity/parity part 0 4                         # the first of four shares of the count, for several machines
tools/parity/parity sum out/parity/part-*.json       # adds the shares up: score, README.md and out/parity/summary.md
tools/parity/parity next --unit mesh-build           # what is not done, most needed first
tools/parity/parity next --area modifiers --headless --size S
tools/parity/parity show modifier.SUBSURF            # properties, ranges, modes, source files
tools/parity/parity list                             # make the list again (needs Blender's source)
```

The score needs Blender at `~/blender/blender` (or `$BLENDER`) as soon as one check exists. Answers of Blender are kept in `out/parity/blender` and used again until a case, an input file or a driver changes.

GitHub counts every six hours in four shares (`.github/workflows/status.yml`). Programs are divided by how long they took the time before. One that crashes gets a new start for the cases after it. One that needs more than 15 minutes is stopped, and the cases it did not get to fail. The summary of the run has the time of every program, those with trouble, and with `--before score.json` the features that were done in the count before and no longer are.

## What counts

A feature is done when all of this holds. There is no partial credit and no way to declare it.

1. A check names it, and **every** case of every check that names it agrees with Blender within the check's tolerance.
2. In Blender the feature changed its input in at least one case.
3. The check would notice a result that is wrong by a hundredth of its own size.
4. Together the cases go through every **mode** of the feature: each value of its enum properties and menu inputs, and each kind of tree a node has code of its own for.

Anything else is reported by name: `failing`, `no effect`, `blind`, `thin` (modes missing), `no port`, `no check`.

## Declaring checks

Put a `parity.json` in your own package. Nothing shared has to be edited.

```json
{
  "port": {"entry": "deform.parity.main"},
  "checks": [
    {
      "name": "cast",
      "driver": "modifier",
      "feature": "modifier.CAST",
      "tolerance": {"abs": 1e-6, "rel": 1e-6},
      "sweep": ["cast_type"],
      "case": {"props": {"factor": 0.5}},
      "cases": [{"mesh": "fixture:suzanne"}, {"mesh": "./star.json", "props": {"factor": 1.5}}]
    }
  ]
}
```

- `case` is what all cases share. Each entry of `cases` is laid over it (`props` and `inputs` are merged). `cases` can also name a file with one JSON object per line.
- `sweep` turns each case into one for every value of the named modes. `parity show KEY` lists the modes.
- `fixture:NAME` is a file in `fixtures/`, `./NAME` one in your package. Both sides read the same file.
- `tolerance` has to be stated: a number passes when `|a - b| <= abs + rel * max(|a|, |b|)`. `any_order` lets vertices, edges, faces and curves come in another order. For images, `outliers` is the part of the pixels that may be further off, and `rms` a limit for all of them together.
- `--from DIR` runs the checks of one folder. With `--blender-as-port` a second Blender answers for the port, which tests a check before the port exists. Adding `--wrong` spoils those answers, and then nothing may pass.

### Drivers

| Driver | A case has | Blender's answer |
|---|---|---|
| `modifier` | `mesh`, `props`, `objects`, `groups` (vertex group: weights), `frame` | `mesh`, `curves`, `points`: what the evaluated object holds |
| `operator` | `mesh`, `curve` or `objects` with `active` and `selected`; `mode`, `select` (`verts`, `edges`, `faces`), `props`, `editor`, `read` (`mesh`, `objects`), `read_select` | `mesh`; `matrix NAME` for each object |
| `constraint` | `matrix`, `objects`, `props`, `frames` | `matrix`, one for each frame |
| `fcurve` | `keys`, `extrapolation`, `props`, `at` | `values` |
| `curve` | `curve`: `splines`, `props` | `curves`, `mesh` |
| `node` | `tree`, `props`, `inputs`, `outputs`; a list of values for an input is one sample each | one result for each output, by its identifier; geometry as `NAME mesh`, `NAME curves` |
| `texture` | `props`, `at` | `values`: r, g, b, intensity |
| `import` | `file`, `props` | `mesh NAME` and `matrix NAME` |
| `export` | `mesh`, `props`, `extension`, `binary`, `skip_lines` | `file`, as text or bytes |
| `live` | `before`, `tool`, `axis`, `events`: what a person does with the mouse and the keyboard; see the top of [live.py](oracle/live.py). `app/live.blood` does the same in our window | the scene afterwards: `names`, `flags`, `matrices`, `cursor`, `mesh NAME`; `view` and `brush` where they matter |
| `./oracle.py:name` | what you like | what your function returns |

In `objects`, `{"target": {"mesh": .., "curve": .., "matrix": [16 numbers, row by row], "props": {}}}` makes another object, and `"@target"` in `props` points at it. An operator of an add-on that ships switched off also needs `"addon": "rigify"`. `attributes` limits which attributes are compared. An input of a geometry node can be another node: `{"node": "GeometryNodeMeshToSDFGrid", "inputs": {"Mesh": "fixture:suzanne"}, "props": {}, "output": "SDF Grid"}`. That is how grids, lists and fields get in. A grid comes back as `NAME grid out`, with the box of its active voxels and its transform. A list comes back as `NAME length` and its first eight items (`"items"` for more), text up to 64 letters (`"letters"`), instances as `NAME instances` with one result for each thing they repeat, and grease pencil as `NAME layer ..`. Matrices are row by row everywhere.

Not covered by these drivers, and in need of one of your own: nodes without an output (viewers, render outputs), bundles, closures, simulation zones, and outputs that are objects, materials or images.

Your own driver is a Python function `name(case, writer)` that returns `{"NAME": item}`; `oracle/items.py` makes the items.

### The port's side

A Blood program that gets `CASES.jsonl OUT` as its last two arguments and writes `OUT/results.jsonl`. The program sees the questions and never Blender's answers.

Add `Dep { name: "parity" }` and **declare `entry: "deform.parity.main"`** (using your port's actual entry) in your [package.blood](../parity_example/package.blood) as well as in `parity.json`. Without a manifest entry, Blood 0.0.22 can report `[solve] unsupported generics` when the package becomes a dependency of `wired`, even when the build command names the entry explicitly.

`parity.port.serve_fn` does the reading and writing with a [named callback](../parity_example/main.blood). The [two-feature example](examples/example.blood) uses the closure form `parity.port.serve` instead.

A line is `{"id": .., "out": {"NAME": item}}` or `{"id": .., "error": ".."}`. An item has a `kind`:

| Kind | Arrays |
|---|---|
| `mesh` | `positions`, `edges`, `face_offsets`, `corner_verts`, `corner_edges`, and `attributes`: `{"NAME": {"domain", "size", "data"}}` |
| `curves` | `positions`, `offsets`, and `attributes` |
| `points` | `positions` and `attributes` |
| `transforms` | `matrices`, 16 numbers each, row by row |
| `values` | `values`, with `size` numbers to a value |
| `image` | `pixels` from the bottom row up, with `width`, `height`, `channels` |
| `text` | `text`, a list of lines |

An array is a JSON list, or `{"file": "x.f32", "type": "f32"}` for raw little-endian numbers beside the results (`f32`, `f64`, `i32`, `u8`).

## The list

`list/data/features.jsonl` has one feature on each line: `key`, `area`, `props` with types, defaults and ranges, `inputs` and `outputs`, `modes`, `source`, `lines`, `size`, `depends`, `headless` and, when that is false, what it `needs`. `list/extract.py` and `list/contexts.py` run inside Blender and report what is there, `list/rules.py` decides what counts, `list/source.py` reads the source, and `list/build.py` puts it together.

- **Left out**: `excluded.jsonl`, each with the rule that left it out. The rules look at what Blender or its source says about an entry, never at a list of names.
- **`source` and `lines`** come from a call graph over the whole source. A function that several features reach is split between them, so the lines of all features add up to the code they use together. It is built from names, not by a compiler: good for planning, not exact.
- **`depends`** names other features, and `src:` modules that this feature shares with others. Modules that a third of all features need are left out here and marked in `modules.jsonl`.
- **`context`** is a mode and an editor in which Blender lets the operator run. **`prepare`** marks one that an ordinary scene does not allow.
- **`units.jsonl`** is the order of work: units that do not overlap, with what each builds on.

The scripts that run inside Blender are Python, because that is what Blender runs. The list builder is Python too, since it shares its data with them. The scorer and all comparisons are Blood.
