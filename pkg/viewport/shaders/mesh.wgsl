// SPDX-License-Identifier: GPL-3.0-or-later
struct View { winmat: mat4x4f, viewmat: mat4x4f, size: vec4f }
@group(0) @binding(0) var<uniform> view: View;
@group(0) @binding(1) var<storage, read> positions: array<f32>;
struct V { @builtin(position) pos: vec4f, @location(0) n: vec3f }
@vertex fn vs(@builtin(vertex_index) i: u32) -> V {
    let p = vec3f(positions[3 * i], positions[3 * i + 1], positions[3 * i + 2]);
    return V(view.winmat * view.viewmat * vec4f(p, 1.0), (view.viewmat * vec4f(normalize(p), 0.0)).xyz);
}
@fragment fn fs(v: V) -> @location(0) vec4f {
    let l = 0.25 + 0.75 * max(dot(normalize(v.n), normalize(vec3f(0.4, 0.6, 0.7))), 0.0);
    return vec4f(vec3f(l), 1.0);
}
