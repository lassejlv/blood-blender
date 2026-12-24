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

## Handles and annotations

`Gizmo { pivot, translate: XYZ, rotate: XYZ, scale: XYZ }.handles(view.matrices())`
projects the tools for the given pivot and orientation. Draw `handles.ink` as the
last argument to `draw`; `handles.hit(pointer)` returns a tool and constraint
mask from that same geometry. Set masked axes to zero to hide or lock them.

Set `look.overlay.labels` to `Labels { names: true, verts: true }` (or `edges`,
`faces`, `only_selected`). The small built-in ASCII font draws up to 1024
on-screen labels; unsupported glyphs show `?`. The separate `labels` function
returns the original UTF-8 strings and projected anchors for the interface.

The Linux driver uses wgpu-native 29 over Vulkan. Run the included GPU tests
with `VIEWPORT_GPU_TEST=1 BLOOD_CC=clang-19 blood test pkg/viewport` on a
machine with the driver installed. Pure tests do not require a display.

On macOS `Renderer.open()` uses the system default Metal device, just like
the UI. The window can present `r.texture()` without lending a command queue;
the renderer waits for the texture's last writer before handing it over.
After editing WGSL, run `cargo run --locked --manifest-path pkg/viewport/tools/metal/Cargo.toml`
to refresh the checked-in MSL. This is a build-time Naga adapter, not a runtime
dependency: it preserves explicit binding indices and emits the ordered table
of storage-buffer sizes used by Metal's bounds checks.

## Picking

`Picker.new(scene, view, .Edge).pick(.Click(point))` returns zero or one
`Hit { object, index }` in bottom-left device pixels. Other domains are
`.Object`, `.Vertex`, `.Face`; area gestures are `.Box(a,b)`, `.Circle(at,r)`
and `.Lasso(path)`. Reuse the picker for a stroke until geometry, selection or
the view changes. It projects geometry once, then rasterizes IDs and depth on
the CPU only inside the queried rectangle. For individual solid object clicks
on large scenes prefer `Renderer.object_at`.

`PickOptions { through: true }` tests edit elements without occlusion. Object
circle and lasso use origins and box selects all touched objects by default;
`object_geometry: true` uses actual geometry instead. The 96 comparisons in
`select_fixture_tests.blood` use exact IDs from Blender's live OpenGL window.
