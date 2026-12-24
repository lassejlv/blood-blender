# Unfinished: does not compile

`cdl`, `primary`, `tone`, `fixed` and `lut1d` are written from OpenColorIO 2.5.0 but have never been compiled or tested. They need what is missing:

- `enum Op`: Matrix, Gamma, Log, Range, Cdl, Primary, Tone, Surround, Lut1d, Lut3d, Aces.
- `enum Step`: the same, ready to run (`MatrixStep`, ...), and `eval_rgb(steps, mut rgb: Vec<f32>)`, OCIO's EvalTransform with alpha 1.

Next, in order: `lut3d` (tetrahedral with fused multiply-add as in Lut3DOpCPU_AVX2.cpp, trilinear without, inverse by range tree baked to 48^3), table files, `transform` and `config` on top of `yaml`, builtins, op builder, optimizer, processor, `aces_link`, Blender's display layer.

Facts from reading the source:

- Blender uses OPTIMIZATION_DEFAULT: fast log/exp/pow, inverse tables replaced by forward ones, matrices, exponents, ranges and 1D tables combined, 3D tables not.
- PQ, HLG, Apple Log builtins are 65536-entry half-float tables, Canon Log 4096 entries over 0..1 (OCIO_LUT_SUPPORT is 1).
- Allocation variables are f32 before they become a matrix.
- Alpha goes through exponents too and changes a little.
- A single pixel (applyRGBA) uses table code without fused multiply-add; rows use it.
- Blender adds `blender:pq_rec2020_display_203nits` and the HLG one at load (libocio_config.cc, initialize_hdr_color_spaces) and uses them for image files, not video.
- Display code: libocio_display_processor.cc. White balance: white_point.cc and blenlib math_color.cc. Bytes and dither: imbuf/intern/conversion.cc (not read yet).
- `powf` in fast.blood rounds the f64 power; `pixels/aces` has a port of glibc's powf.
