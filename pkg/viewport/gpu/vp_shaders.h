// SPDX-License-Identifier: GPL-3.0-or-later
//
// The shader files and tables, built into the program. gpu.blood's SHADER_* and DATA_* constants are
// the places here. Every WGSL file has common.wgsl in front of it; the Metal ones are made from the
// same WGSL.
#pragma once
#include <stddef.h>

static const char vp_mesh[] = {
#embed "../shaders/mesh.wgsl"
, 0 };
static const char vp_common[] = {
#embed "../shaders/common.wgsl"
, 0 };
static const char vp_workbench[] = {
#embed "../shaders/workbench.wgsl"
, 0 };
static const char vp_overlay[] = {
#embed "../shaders/overlay.wgsl"
, 0 };
static const char vp_post[] = {
#embed "../shaders/post.wgsl"
, 0 };
static const char vp_smaa[] = {
#embed "../shaders/smaa.wgsl"
, 0 };
static const char vp_ink[] = {
#embed "../shaders/ink.wgsl"
, 0 };
static const char *const vp_shader_files[] = { vp_mesh, vp_workbench, vp_overlay, vp_post, vp_smaa, vp_ink };
#define VP_SHADER_COUNT (sizeof(vp_shader_files) / sizeof(vp_shader_files[0]))

// The first two channels of Blender's 64x64 blue noise, times 256 (eevee_lut.cc).
static const unsigned char vp_blue_noise[] = {
#embed "../data/blue_noise.bin"
};
// SMAA's look-up tables (smaa_textures.cc): 160x560 of two channels, 64x16 of one.
static const unsigned char vp_smaa_area[] = {
#embed "../data/smaa_area.bin"
};
static const unsigned char vp_smaa_search[] = {
#embed "../data/smaa_search.bin"
};
static const struct { const unsigned char *bytes; size_t len; } vp_data_files[] = {
    { vp_blue_noise, sizeof(vp_blue_noise) }, { vp_smaa_area, sizeof(vp_smaa_area) }, { vp_smaa_search, sizeof(vp_smaa_search) },
};
#define VP_DATA_COUNT (sizeof(vp_data_files) / sizeof(vp_data_files[0]))
