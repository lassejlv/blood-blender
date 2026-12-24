// SPDX-License-Identifier: GPL-3.0-or-later
//
// The GPU driver of `viewport`, in C because it talks to a system library: wgpu-native on Linux
// (vp_wgpu.c) and Metal on macOS (vp_metal.m). It holds no knowledge of meshes or views: it makes
// buffers, textures and pipelines, and records passes. Everything that decides what is drawn is Blood
// (gpu.blood and the files above it).
//
// Shaders read all geometry from storage buffers by vertex index ("vertex pulling"), so a pipeline
// has no vertex layout, and a binding number means the same in WGSL and in Metal: buffer N, texture N.
#pragma once
#include <stddef.h>
#include <stdint.h>

#define VP_SLOTS   16u // bindings a pipeline can have
#define VP_COLORS  4u  // colour targets of a pass

enum { VP_BUF_STORAGE = 1, VP_BUF_INDEX = 2, VP_BUF_UNIFORM = 4 };
enum { VP_TEX_TARGET = 1, VP_TEX_SAMPLED = 2, VP_TEX_COPY = 4 };
enum {
    VP_FMT_NONE = 0, VP_FMT_RGBA8 = 1, VP_FMT_RGBA16F = 2, VP_FMT_RG16F = 3, VP_FMT_R32U = 4,
    VP_FMT_DEPTH32F = 5, VP_FMT_R16F = 6, VP_FMT_RG8 = 7, VP_FMT_R8 = 8, VP_FMT_RGBA32F = 9,
};
enum {
    VP_BLEND_NONE = 0,
    VP_BLEND_ALPHA = 1,         // straight colour over a premultiplied target
    VP_BLEND_PREMUL = 2,        // premultiplied colour over
    VP_BLEND_ADD = 3,           // one, one
    VP_BLEND_OIT = 4,           // colour added, alpha times one minus source alpha
    VP_BLEND_MUL = 5,           // times the target
};
enum { VP_CMP_ALWAYS = 0, VP_CMP_LESS_EQUAL = 1, VP_CMP_LESS = 2, VP_CMP_EQUAL = 3, VP_CMP_GREATER = 4, VP_CMP_GREATER_EQUAL = 5 };
enum { VP_TOPO_TRIANGLES = 0, VP_TOPO_LINES = 1, VP_TOPO_POINTS = 2 };

// A context: its own device, or one lent by the window (then `device` and `queue` are its pointers).
// 0 when there is no GPU driver at all.
uint64_t vp_gpu_open(uint64_t device, uint64_t queue);
void     vp_gpu_close(uint64_t gpu);
// The adapter's name and kind as text; how many bytes were written.
uint64_t vp_gpu_describe(uint64_t gpu, uint8_t *out, size_t cap);
// The first error since the last call, as text; 0 bytes when there was none.
uint64_t vp_gpu_error(uint64_t gpu, uint8_t *out, size_t cap);

uint64_t vp_buffer_new(uint64_t gpu, uint64_t size, uint32_t usage);
uint32_t vp_buffer_write(uint64_t gpu, uint64_t buf, uint64_t offset, const uint8_t *bytes, size_t len);
uint64_t vp_buffer_size(uint64_t buf);
void     vp_buffer_free(uint64_t gpu, uint64_t buf);

uint64_t vp_texture_new(uint64_t gpu, uint32_t w, uint32_t h, uint32_t layers, uint32_t format, uint32_t usage);
uint32_t vp_texture_write(uint64_t gpu, uint64_t tex, uint32_t layer, const uint8_t *bytes, size_t len);
void     vp_texture_free(uint64_t gpu, uint64_t tex);
// The WGPUTexture or MTLTexture itself, for a window on the same device to show.
uint64_t vp_texture_native(uint64_t tex);

// Tables built into the program, by their place in vp_shaders.h: how many bytes, of which at most `cap`
// are copied to `out`.
uint64_t vp_data(uint32_t index, uint8_t *out, size_t cap);

// A shader file by its place in the table in vp_shaders.h.
uint64_t vp_shader_new(uint64_t gpu, uint32_t index);
void     vp_shader_free(uint64_t gpu, uint64_t shader);
// desc: topology, cull (0 none, 1 back, 2 front), depth format, depth write, depth compare,
// depth bias (i32), slope bias (f32 bits), bindings used (a bit each), colour count,
// then format and blend for each colour.
uint64_t vp_pipeline_new(uint64_t gpu, uint64_t shader, const uint8_t *vs, size_t vs_len, const uint8_t *fs, size_t fs_len, const uint32_t *desc, size_t desc_len);
void     vp_pipeline_free(uint64_t gpu, uint64_t pipeline);

uint32_t vp_frame_begin(uint64_t gpu);
// Sends the frame's work. The caller goes on at once; vp_gpu_wait waits for all of it.
uint32_t vp_frame_submit(uint64_t gpu);
void     vp_gpu_wait(uint64_t gpu);

// colors: up to VP_COLORS textures, 0 for none, each with 4 floats of `clear` when `load` has no bit
// for it. Bit 7 of `load` keeps the depth. `depth` may be 0.
uint32_t vp_pass_begin(uint64_t gpu, const uint64_t *colors, size_t color_count, uint64_t depth, const float *clear, size_t clear_len, uint32_t load);
void     vp_pass_end(uint64_t gpu);
void     vp_scissor(uint64_t gpu, uint32_t x, uint32_t y, uint32_t w, uint32_t h);
void     vp_set_pipeline(uint64_t gpu, uint64_t pipeline);
void     vp_set_buffer(uint64_t gpu, uint32_t slot, uint64_t buf);
void     vp_set_texture(uint64_t gpu, uint32_t slot, uint64_t tex);
void     vp_set_sampler(uint64_t gpu, uint32_t slot); // linear, clamped to the edge
void     vp_set_bytes(uint64_t gpu, uint32_t slot, const uint8_t *bytes, size_t len); // a uniform, copied
void     vp_draw(uint64_t gpu, uint32_t vertices, uint32_t instances, uint32_t first_vertex, uint32_t first_instance);
void     vp_draw_indexed(uint64_t gpu, uint64_t index_buf, uint32_t first, uint32_t count, uint32_t instances, uint32_t first_instance);
void     vp_copy_texture(uint64_t gpu, uint64_t from, uint64_t to);

// Waits for a part of a texture and writes it to `out` in rows without gaps; how many bytes, or 0.
uint64_t vp_texture_read(uint64_t gpu, uint64_t tex, uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint8_t *out, size_t cap);
