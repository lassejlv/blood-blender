# pixels.imbuf: where this stopped, and what the next session needs

Done: `pixels.interp` (interp.blood, tests, bench) and its harness. Nothing of scaling, rotation, transform, filters, rectop, conversion or stereo is written in Blood yet. Every source file was read; the notes below come from that reading unless they say "checked".

## Harness for the rest (checked: every file below compiles, nothing links yet)

Same flags as build.sh, with these includes under source/blender: blenlib makesdna makesrna blenkernel imbuf imbuf/intern imbuf/opencolorio blenloader gpu imbuf/movie, and intern/guardedalloc intern/atomic intern/clog extern/fmtlib/include.
Files: blenlib/intern/{math_interp,math_color,math_vector_inline}.cc, imbuf/intern/{scaling,rotate,filter,transform,rectop,conversion,imageprocess,stereoimbuf,allocimbuf}.cc.

Undefined after that, to compile from blenlib/guardedalloc or to stub:
- MEM_* allocation, implicit_sharing::detail::info_for_mem_free_impl, _BLI_assert_unreachable_print
- BLI_rcti_do_minmax_v, BLI_rcti_init, BLI_rcti_init_minmax, BLI_rcti_isect, math::invert<float, 3>, operator* for float3x3, mul_v3_m3v3
- threading::detail::parallel_for_impl (a small thread pool here gives timings with threads)
- ColormanageProcessor, IMB_colormanagement_*, colormanage_imbuf_set_default_spaces, colorspace::{luma_coefficients, scene_linear_is_rec709, scene_linear_to_rec709}
- GPU_*, IMB_*_gpu_*, IMB_partial_update_*, IMB_metadata_copy: empty

## Plan for the Blood side

- Box scaling runs down each column in C++. The running `sample` is the same for every column, so work out per output row which source rows it adds and with what factor, then do rows in parallel with the same float operations. The same plan serves x.
- Rotation: loop over output rows. 90: out(row r, col c) = src(x = w-1-r, y = c). 270: src(x = r, y = h-1-c).
- `rectblend` writes the image and the mask, and `par_for_chunks_mut` has one writable slice: blend in one pass that reads the old mask, then update the mask in a second.
- Blood cannot pass one image as both destination and original: make the original an Option, None for the destination itself.

## Behaviour that looks wrong and has to be kept

- IMB_transform, wrap mode: `wrap_uv` returns whole numbers, and RGBA bilinear samples with Extend; only 1 to 3 channel float images use Repeat.
- IMB_mask_clear on bytes writes at `4 * w * y + x`, not `4 * (w * y + x)`.
- Blend modes from overlay on (byte and float), except where src2 alpha is 0, never write dst alpha: the caller's old value stays.
- Box scaling up from a 2 pixel wide source starts its reader at pixel 0, not 2.
- IMB_stereo3d_ImBuf and its reader: interlaced byte images swap left and right on reading, float images do not. Column and checkerboard interlace write nothing for 2 channels.
- IMB_byte_from_float dithers with x = position inside a thread's range and y = 0, so Blender's own result can change with the threads. Proposed: x = pixel index, which is what one range for the whole image gives.
- linearrgb_to_srgb uses `_mm_rsqrt_ps`, whose bits differ between CPU makers: this one needs a tolerance. srgb_to_linearrgb (fastpow24) has no such step.
- filter.cc in 5.3.1 has no CPU mipmaps; only util_gpu.cc mentions them.
- Float flips assume 4 channels.
