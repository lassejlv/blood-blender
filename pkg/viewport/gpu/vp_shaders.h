// SPDX-License-Identifier: GPL-3.0-or-later
//
// The shader files, built into the program. gpu.blood's SHADER_* constants are the places here.
// Every WGSL file has common.wgsl in front of it. The Metal ones are made from the same WGSL by
// ../tools/wgsl2msl; run it after changing a shader.
#pragma once

#ifdef __APPLE__
#define VP_SHADER(name) static const char vp_##name[] = {
#define VP_END , 0 };
static const char vp_mesh[] = {
#embed "../shaders/msl/mesh.metal"
, 0 };
static const char *const vp_shader_files[] = { vp_mesh };
#else
static const char vp_common[] = {
#embed "../shaders/common.wgsl"
, 0 };
static const char vp_mesh[] = {
#embed "../shaders/mesh.wgsl"
, 0 };
static const char *const vp_shader_files[] = { vp_mesh };
#endif
#define VP_SHADER_COUNT (sizeof(vp_shader_files) / sizeof(vp_shader_files[0]))
