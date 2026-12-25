# EEVEE

Blender 5.3.1's real-time renderer. Give it a `Scene` (meshes as `viewport` has them, lamps, and
shader graphs of `shade` for materials and the world) and call `draw` until it returns true.

```blood
let r = eevee.Renderer.open(device)?
while !r.draw(scene, view, eevee.Settings { samples: 64 })? {}
let png = r.png()?
```

Provide `viewport.gpu.Driver` and `eevee.Files` at the root. Every call adds one sample. A change of
the view, a lamp, the world or a setting starts again by itself; pass `restart: true` when objects or
materials changed. Raise a mesh's `revision` when its shape changed. `r.missing` names the node types
that a material used and that are not ported.

## How it works

A sample is drawn as EEVEE does it: materials go into a G-buffer with three bins for closures,
one pass lights that, and the film adds it through the pixel filter.

- `codegen.blood` turns a node tree into the body of `nodetree` in `shaders/surface.wgsl`. The values
  of sockets are in a buffer, so trees with the same nodes share a shader and a slider never compiles.
- On macOS the same body is written in Metal's language, into a file that `tools/metal` made from the
  WGSL. After a change to `shaders/*.wgsl` run
  `cargo run --locked --manifest-path pkg/eevee/tools/metal/Cargo.toml`. It checks the WGSL as well.
- A node function's name must not end in a digit, since the translation renames those.
- `data/utility.bin` holds EEVEE's look-up tables, from `tools/luts.py`.

## Compared with Blender

```sh
~/blender/blender --background --gpu-backend vulkan --python pkg/eevee/tools/scene.py -- out/eevee
for n in sun point spot area disk world all; do out/eevee.main out/eevee/$n.json out/eevee/$n; done
python3 pkg/eevee/tools/compare.py out/eevee     # needs numpy and Pillow
```

The tests compare two small pictures with `fixtures/`, made with `.. scene.py -- pkg/eevee/fixtures
fixtures`. They draw only with `VIEWPORT_GPU_TEST=1`.

Not here yet: shadows, ray tracing, light probes, volumes, the blur of subsurface scattering, depth of
field, motion blur, passes, AgX, bump and displacement, and most nodes that are not shaders.
