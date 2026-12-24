// SPDX-License-Identifier: GPL-3.0-or-later
struct View { winmat: mat4x4f, viewmat: mat4x4f, size: vec4f }
@group(0) @binding(0) var<uniform> view: View;
