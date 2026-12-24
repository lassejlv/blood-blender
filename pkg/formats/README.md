# formats

Reads and writes 3D files, to and from one neutral scene (`formats.Scene` in [scene.blood](scene.blood)). The scene follows Blender's own model: Z up, metres, objects with loc/rot/scale and a parent inverse, armatures with bones, one f-curve per component, the inputs of the Principled BSDF. It knows nothing about `pkg/core`.

Every reader has a pure half that takes bytes and a half that opens files:

```text
formats.obj.read(path, Import {}) -> Scene                needs Fs
formats.obj.save(scene, path, Export {})                  needs Fs, Tasks
formats.obj.parse(bytes, name, Import {}) -> Parsed       pure, then build(..) -> Scene
formats.obj.write(scene, Export {}, library) { bytes => .. }   streams, stops when the closure answers false
```

A file that makes no sense fails with `formats.Bad { format, at, why }`. What a reader skips or repairs is in `Scene.warnings`.

## Formats

| Format | Functions | From Blender |
|---|---|---|
| OBJ, MTL | `formats.obj`: `read`, `parse`, `build`, `parse_mtl`, `save`, `write`, `put_library` | `source/blender/io/wavefront_obj` |
| STL, binary and text | `formats.stl`: `read`, `parse`, `save`, `write`, `batch_path` | `source/blender/io/stl` |
| PLY, binary of both byte orders and text; Gaussian splats | `formats.ply`: `read`, `parse`, `save`, `write` | `source/blender/io/ply` |
| FBX 7+, binary and text | `formats.fbx`: `read`, `parse` | `source/blender/io/fbx/importer`, `extern/ufbx/ufbx.c` |

Not ported yet: glTF, FBX export, USD, SVG, BVH, Alembic.

## Shared parts

| File | What | From Blender |
|---|---|---|
| [mesh.blood](mesh.blood) | edges, face, vertex and corner normals, validation, smoothing groups | `blenkernel/intern/mesh_*.cc` |
| [triangulate.blood](triangulate.blood) | corner triangles, the exporters' triangulation | `polyfill_2d.cc`, `mesh_tessellate.cc`, `bmesh_polygon.cc` |
| [repair.blood](repair.blood) | faces that repeat a vertex | `importer_mesh_utils.cc` |
| [nurbs.blood](nurbs.blood) | knot vectors, and guessing their mode | `curve_nurbs.cc`, `obj_import_nurbs.cc` |
| [axis.blood](axis.blood) | axes, matrices, Euler angles, with Blender's rounding | `math_rotation_c.cc`, `math_matrix_c.cc` |
| [numbers.blood](numbers.blood) | numbers from and to text | `string_utils.cc`, fmt |
| [common.blood](common.blood) | names, paths, colour curves, files | `main_namemap.cc`, `path_util.cc`, `math_color.cc` |

## Tests

`testdata/FORMAT/make.py` runs inside Blender 5.3.1 and writes the fixtures: files Blender exported, and `testdata/dump.py` dumps of what Blender holds after an import. The tests compare text exports byte for byte and imports field by field (`check_tests.blood`), with the tolerance stated in each test. `blood test formats -k damaged --seeds 0:3000` fuzzes the readers.

`testdata/bench.py` and `bench.blood` time a grid of a million quads, 4 cores, release build:

| | Blender reads | formats reads | Blender writes | formats writes |
|---|---|---|---|---|
| OBJ, 149 MB | 970 ms | 580 ms | 570 ms | 600 ms |
| STL, 100 MB | 770 ms | 690 ms | 220 ms | 200 ms |
| PLY, 37 MB | 160 ms | 180 ms | 200 ms | 90 ms |
| FBX, 40 MB | 869 ms | 474 ms | 1374 ms | — |

## Where it differs from Blender

- OBJ: Blender writes the mapping of a material's first image node for all its maps. This keeps each map's own.
- OBJ: a face whose edges cross each other is cut along its own corners. Blender adds the crossing points and then drops them again.
- PLY: Blender writes loose edges without the vertex offset of their object, so in a file of several objects they join vertices of the first. Here they join their own.
- FBX: numeric object IDs only. Phong, Lambert and Blender's Phong mapping, not vendor shader graphs. External image alpha detection is PNG only. No subdivision modifiers, mixed non-bone intermediates, geometry helpers for instanced transforms or automatic pivot relocation. Animation layers become separate clips, not an NLA mix.
- Custom normals keep their full precision. Blender stores them in 16 bits, as angles against the faces around them, so they also turn when an exporter cuts the faces into triangles.
- Above a thousand faces Blender numbers new edges by a hash that depends on the number of processors. Here they always follow the corners.
