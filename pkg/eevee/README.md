# EEVEE

Blender 5.3.1's real-time renderer. Give it a `Scene` (objects, lamps, and shader graphs of `shade`
for materials and the world) and `viewport`'s meshes, and call `draw` until it returns true.

```blood
let r = eevee.Renderer.open()?
while !r.draw(scene, meshes, view, eevee.Settings { samples: 64 })? {}
let png = r.png()?
```

Provide `viewport.gpu.Driver` and `eevee.Files` at the root. Every call adds one sample. A change of
the view, a lamp, the world or a setting starts again by itself; pass `restart: true` when objects or
materials changed. Raise a mesh's `revision` when its shape changed. `r.missing` names the node types
that a material used and that are not ported.

## In a 3D view

```blood
// once for each view, on the GPU the view already has; close it before the view's renderer
let e = eevee.Renderer.on(view.gpu)?
// when the document changed
let shown = ui.view3d.scene(context)
let lit = eevee.document(context, shown)
// each time the view is drawn, until it returns true
let done = e.draw(lit, shown.meshes, v, eevee.Settings { samples: 16 }, changed)?
view.draw(shown, v, look, viewport.Frame { under: e.picture() }, over)?
```

`changed` is true the first time after the document changed. The overlays, picking and gizmos stay
`viewport`'s. `lit.problems` has a line for each material that could not be drawn, which is pink.
`pkg/eevee_check` does all this for the camera of a .blend file.

## How it works

A sample is drawn as EEVEE does it: materials go into a G-buffer with three bins for closures,
one pass lights that, and the film adds it through the pixel filter.

- `codegen.blood` turns a node tree into the body of `nodetree` in `shaders/surface.wgsl`. The values
  of sockets are in a buffer, so trees with the same nodes share a shader and a slider never compiles.
- On macOS the same body is written in Metal's language, into a file that `tools/metal` made from the
  WGSL. After a change to `shaders/*.wgsl` run
  `cargo run --locked --manifest-path pkg/eevee/tools/metal/Cargo.toml`. It checks the WGSL as well.
- A node function's name must not end in a digit, since the translation renames those.
- `shadows.blood` gives each lamp depth maps: one for a spot, five for a wide spot or an area, six for a
  point, and for the sun five around the camera. They are drawn with the first
  sample, and those with something see-through again with each. All have one size,
  the largest up to 4096 that fits into 512 MB, where Blender makes pages as fine as the picture needs.
- `images.blood` sends `Scene.images` to the GPU with their mipmaps; a node finds its image by name. UV maps and
  colour attributes are `viewport.Mesh.layers`. A material can read 7 images and 4 layers; `r.missing` names
  what was too much. `eevee.document` fills in neither yet: the document has no pixels until core keeps them.
- `data/agx.bin` is the table of Blender's AgX view, from `tools/agx.py`.
- `data/utility.bin` holds EEVEE's look-up tables, from `tools/luts.py`.

## Compared with Blender

```sh
~/blender/blender --background --gpu-backend vulkan --python pkg/eevee/tools/scene.py -- out/eevee
for n in sun point spot area disk world all; do out/eevee.main out/eevee/$n.json out/eevee/$n; done
python3 pkg/eevee/tools/compare.py out/eevee     # needs numpy and Pillow
```

The tests compare eight small pictures with `fixtures/`, made with `.. scene.py -- pkg/eevee/fixtures
fixtures`. They draw only with `VIEWPORT_GPU_TEST=1`.

Not here yet: shadow jitter, ray tracing, light probes, volumes, the blur of subsurface scattering, depth of
field, motion blur, passes, displacement, UDIM tiles, and Gabor and sky textures.
With `_shadows` after their name the scenes with lamps have shadows; there are `ortho_shadows` and
`street_shadows` and `veil_shadows` too. `images` and `sky` read images, `relief` has bump and normal
maps, `cells` Voronoi and vectors, and `paths` a world that differs by what looks at it. `scene.py` also makes `textures`, `maths` and `colors`: a ball for each choice of each node.
