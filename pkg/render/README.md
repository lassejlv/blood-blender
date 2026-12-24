<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Rendering

`render.Library` implements `trace.Materials` with `shade` programs. Build a material with `Library.tree` for a `core.NodeTree`, or `Library.compile` for a `shade.Graph`. Add materials in shader-slot order, then assign `scene.shaders = library.shaders()`. `combined` returns scene-linear premultiplied RGBA in a `pixels.Buffer`. `display` and `png` produce straight display pixels, Standard or Raw, with exposure in stops.

`Image.png` decodes a texture with `pixels.png`. Add the image to `Library.images` under the name in the image node's `image` setting, before compiling. Flat image and equirectangular environment lookups use `pixels.interp`; byte sRGB textures are decoded after interpolation, as in Cycles. No UDIM, texture mipmaps, OSL, or nested image-driven coordinates. Subsurface is approximated as diffuse; ray portals and legacy OSL ramps are unsupported.

## Compare an actual Blender scene

```sh
blood build render.main -o /tmp/render
~/blender/blender -b --python-exit-code 3 -P pkg/render/tools/scene.py -- /tmp/still 640 48
/tmp/render /tmp/still /tmp/still/blood.png
```

The exporter creates `still.blend`, evaluates the geometry, writes the shader graphs, and renders `cycles.png` and `cycles.f32` in Blender 5.3.1. The Blood executable reads only the scene, graphs and textures, not Blender's result. It writes a PNG and a scene-linear `.f32` sidecar. The fixture is the same script at its default 48×30, 16 samples. `blood test pkg/render` compares all RGBA channels against the EXR values (RMS <2e-5, maximum <1e-3 for accumulated glossy paths). The exported folder is a trusted test input, not a `.blend` reader.
