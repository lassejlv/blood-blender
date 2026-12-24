# Viewport

Draw a `Scene` of meshes and objects from `scene.blood`. Objects index the mesh
array; object IDs and mesh IDs are stable within a renderer. Increase a mesh's
`revision` when its shape, sharp edges, colour attributes or material indices
change, and its `flags_revision` when its selection or other marks change.
Provide one corner vertex and edge per loop, plus a final face offset equal to
the loop count. Optional arrays are either empty or cover their whole domain.

```blood
let r = viewport.Renderer.open()?
defer r.close()
let view = viewport.View.new(960.0, 720.0)
let _ = r.draw(scene, view, viewport.Look {})?
let bytes = r.png()?
```

Provide `viewport.gpu.Driver` at the root. For a window, call `ui.want_gpu()`
before opening the window and pass the pair from `Window.gpu_device()` to
`Renderer.open`. After each draw hand `r.texture()` to `Window.show_texture`
on that same device. Use the physical pixel size of the view. View coordinates
are bottom-left; `pixels()` and the PNG have a top-left origin.

Draw with `Frame { quality: .Moving }` when navigating. For progressive
antialiasing use `.Still { restart: true }` on a scene or settings change, then
`.Still { restart: false }` until `draw` returns true. Camera and mesh revision
changes restart automatically. `.Whole` runs all samples at once. In a camera
view set `picture: true` to omit the frame and mask. For matcaps use `set_matcap`
with linear RGBA in bottom-up order and an empty array for absent highlights.

`object_at` reads the visible surface ID, excluding overlay lines. Use `trim`
after unloading a scene to evict meshes absent from the latest draw. Release
the renderer once, with `close`, before closing its window.

The Linux driver uses wgpu-native 29 over Vulkan. Run the included GPU tests
with `VIEWPORT_GPU_TEST=1 BLOOD_CC=clang-19 blood test pkg/viewport` on a
machine with the driver installed. Pure tests do not require a display.
