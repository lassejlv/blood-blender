// SPDX-License-Identifier: GPL-3.0-or-later
//
// How far things are from a lamp: only depth, one view at a time.

struct Pass { win: mat4x4f }
@group(0) @binding(1) var<uniform> view: Pass;
@group(0) @binding(2) var<storage, read> objects: array<Object>;
@group(0) @binding(3) var<storage, read> positions: array<f32>;
@group(0) @binding(4) var<storage, read> corners: array<vec4u>;

@vertex fn vs(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> @builtin(position) vec4f {
    let v = corners[i].x;
    return view.win * (objects[o].model * vec4f(positions[3u * v], positions[3u * v + 1u], positions[3u * v + 2u], 1.0));
}
