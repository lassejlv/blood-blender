# blendfile

Reads and writes `.blend` files. Every block, struct and field of a file is reachable by name, with the names of the Blender 5.3.1 source, and nothing is lost on the way back. It knows nothing about the document in `pkg/core`.

```blood
let f = blendfile.load("scene.blend")?
let cube = f.id("OBCube")?.get()?                           // a data-block by its two letters and name
let x = f.float(cube, "loc[0]")?                            // a field
let n = f.look(cube, "data->verts_num")?                    // over pointers
for m in f.list(cube, "modifiers")? { f.text(m, "modifier.name")? }
f.set_float(cube, "loc[2]", 1.5)?
f.save("scene.blend", .Zstd)?
```

## Functions

| What | Functions | From Blender's |
|---|---|---|
| Read a file | `load`, `read`, `read_with`, `read_unpacked`, `read_header`, `read_dna` | `readfile.cc`, `blo_core_blend_header.cc`, `blo_core_bhead.cc`, `dna_genfile.cc`, `dna_utils.cc`, `versioning_dna.cc` |
| Unpack and pack | `compression_of`, `unpack`, `pack_zstd`, `pack_gzip` | `filereader_zstd.cc`, `filereader_gzip.cc`, `writefile.cc` |
| Write a file | `File.save`, `File.write`, `File.to_bytes` | `writefile.cc` |
| Find data-blocks | `File.all`, `File.first`, `File.id`, `File.id_name`, `File.at`, `File.nth` | |
| Read fields | `File.int`, `float`, `text`, `address`, `ints`, `floats`, `value`, `has`, `inside`, `look`; `Dna.slot` finds a field once for many reads | `dna_genfile.cc` |
| Follow pointers | `File.follow`, `follow_block`, `find_block`, `list`, `chain`, `next`, `string`, `raw_ints`, `raw_floats`, `bytes` | `readfile.cc` |
| Change fields | `File.set_int`, `set_float`, `set_floats`, `set_text`, `set_address`, `point`, `copy_field`, `set_bytes` | |
| Add and remove | `File.add`, `add_raw`, `add_id`, `remove`, `append`, `insert_after`, `unlink` | `listbase.cc` |
| Remap pointers | `File.renumber` gives every block an address of its own; `Dna.pointers`, `File.pointer_arrays` | `PointersInDNA` in `dna_genfile.cc`, `writefile.cc` |
| Convert old structs | `File.convert` gives every struct the layout of 5.3.1; `current_dna`, `current_dna_bytes` | `DNA_struct_get_compareflags`, `DNA_reconstruct_info_create`, `DNA_struct_reconstruct` in `dna_genfile.cc`, `read_struct` in `readfile.cc` |
| Upgrade old files | `File.upgrade` converts a file and then makes of it what 5.3.1 does when it opens it. False for a file older than `OLDEST`, which is only converted | `versioning_500.cc`, `versioning_501.cc`, `versioning_502.cc`, `versioning_503.cc`, the helpers of `versioning_common.cc`, `IMB_colormanagement_check_file_config` in `colormanagement.cc` |
| Compare files | `diff` pairs data-blocks by name, items of lists by theirs, and pointers by what they lead to. `RUNTIME` names the fields that Blender works out anew each time | |

Every way a file can be broken is a `BlendError`; `.text()` says it in a sentence.

`blood run blendfile.cli.main -- info FILE..` shows a file. `dump` reads every field, `check` compares the bytes after writing, `diff A B` says what differs between two files, `upgrade-diff A B` upgrades the first one before, and `pack`, `renumber` and `upgrade` write a new file.

## Proof

- `fixtures/everything.blend` is made by the real 5.3.1 (`tools/make_fixtures.py`). Its own Python writes down 7,378 values with their place in the file, and the tests compare them exactly, without a tolerance.
- All 2,155 `.blend` files of Blender's own tests were tried. 2,114 (2.55 to 5.4) read, with every field of every struct, and give the same bytes when written. The other 41 are 31 big endian files, which 5.3.1 does not read either, and 10 that are damaged on purpose.
- After `renumber` every address in a file is another. `tools/compare.py` lets the real Blender open both files and compares all its Python can see: 302,168 values of `everything.blend`, none differ. The same for 298 of 300 files picked at random from Blender's tests; one of the others is big endian, and one makes Blender itself crash under that script.
- `old_279_32.blend` and `old_279_64.blend` are made by Blender 2.79b, built for 32 and 64 bit (`tools/make_old.py`). After `convert` they hold the 205 values each that 5.3.1 sees when it opens them, in fields that no upgrade touches.
- `diff` after `convert` ran over 2,089 of Blender's test files and what 5.3.1 makes of them (open and save), without a failure or a trap. What differs is the work of the upgrades.
- `tools/make_versions.py` makes a file with one of about everything in an old Blender: every modifier, constraint, node, light, strip and texture. 5.3.1 then opens and saves it. `File.upgrade` gives the same as that, except for what is listed in the test `old files become what Blender makes of them`. Of 240,311 values that 5.3.1 shows when it opens `v500.blend` itself or the file upgraded here (`tools/compare.py`), 13 differ, none of them saved: marks for things in memory, and the bounds of a surface without points.
- The 710 files of 5.0 to 5.3 among Blender's tests were compared the same way with what 5.3.1 saves. 150 are equal in every field outside `RUNTIME`. In the others the sockets and panels below differ, or properties that Blender adds for the inputs of node groups, data-blocks without users that Blender drops, and values that it works out when it evaluates the scene.
- Damaged bytes and files that are cut off fail and never trap (`damaged bytes never trap`, run with 3,000 seeds). Upgrading a file with damaged values does not either (`damaged old files never trap`, 1,500 seeds).

One mesh of 2.25 million vertices and 3,000 objects, 222 MB, on a shared cloud machine with four cores. Blender's time includes building its scene, so this only says that reading is not the slow part:

| | blendfile | Blender 5.3.1 |
|---|---|---|
| open, not packed | 0.14 to 0.34 s | 0.34 to 0.45 s |
| open, zstd | 0.43 to 0.53 s | 0.56 to 0.74 s |
| save, zstd | 1.13 s on one thread, 80 MB | 0.88 to 1.12 s on all threads, 95 MB |

## Not here yet

- The upgrades of `versioning_405.cc` and older: files from before 5.0. After `convert` their layout is that of 5.3.1 and new fields are zero.
- Blender gives nodes the sockets of their type each time it opens a file, from the 580 node definitions in its code. That belongs to the port of the nodes: a node that got a new input since the file was saved does not have it after `upgrade`.
- Reading linked libraries. `LI` and `ID` blocks are there, the files behind them are not opened.
- The checks of meaning that Blender does while it links, such as a modifier block that is too short for its type.
- Big endian files are refused, as in 5.3.1.
