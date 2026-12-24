# comp-math: where to go on

No unfinished Blood code. This folder holds two scratch scripts and what was read for the nodes that are not started. Delete it when the area is done.

- `radial_tiling_from_cpp.py` turned Blender's `radial_tiling_shared.hh` into the body of `comp/radial_tiling.blood`.
- `probe_nodes.py` prints sockets, defaults and options of every node on the list, run with the real Blender.

## Read in the source, not written and not tested

- Integer Math, Boolean Math and Bit Math: all functions are in `functions/intern/multi_function_common.cc`. Signed overflow has to wrap.
- Random Value: Float and Vector hash `(seed, id)`, but Boolean and Int hash `(id, seed)`. Int swaps min and max when reversed. The hashes are in `blenlib/intern/noise.cc`.
- Hash Value: `hash(hash_float(value), seed)`; for an Int `hash(hash(value), seed)`.
- Compare: `node_fn_compare.cc`. Direction uses `angle_v3v3`, which normalizes by multiplying (`MfVec.normalized_c`).
- Switch, Index Switch, Menu Switch: inputs are converted to the node's type and never realized; the chosen one passes with its own domain. An image as the condition counts as the default, false or 0. An index out of range gives a single zero.
- Implicit Conversion: converts, then realizes, as `prepare` does.
- Texture nodes: an unlinked Vector is the Uniform image coordinates of the compositing domain, a Float2: `((offset + texel + 0.5) - display / 2) / max(display) * 2`.

## Mechanism that waits for its first user

`mf_run(.., bits: true)` keeps an i32's bits in the f32. Kernels read Int inputs with `mf_int` and write Int outputs with `mf_bits`. No test covers the bits mode or an Int output yet.
