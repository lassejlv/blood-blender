// SPDX-License-Identifier: GPL-3.0-or-later
//
// Adds a sample to the picture through the pixel filter, and shows the picture. From
// source/blender/draw/engines/eevee/shaders/eevee_film.bsl.hh.

struct Film {
    total: vec4f,              // weight of all samples, texels, exposure, 0 for the first sample
    texels: array<vec4f, 16>,  // offset, weight
}
@group(0) @binding(1) var<uniform> film: Film;
@group(0) @binding(8) var from_tx: texture_2d<f32>;
@group(0) @binding(9) var before_tx: texture_2d<f32>;

@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return fullscreen(i); }

// Colour and how much of the pixel is covered, times the weight; the weights are added on the CPU.
@fragment fn fs_add(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let last = vec2i(textureDimensions(from_tx)) - 1;
    var sum = textureLoad(before_tx, vec2i(frag.xy), 0) * film.total.w;
    for (var i = 0u; i < u32(film.total.y); i++) {
        let t = film.texels[i];
        let c = textureLoad(from_tx, clamp(vec2i(frag.xy) + vec2i(t.xy), vec2i(0), last), 0);
        // A pixel that is not a number would stay for good.
        if (all(c == c)) { sum += vec4f(min(c.rgb, vec3f(65504.0)), 1.0 - c.a) * t.z; }
    }
    return sum;
}

fn to_srgb(c: vec3f) -> vec3f {
    return select(1.055 * pow(max(c, vec3f(0.0)), vec3f(1.0 / 2.4)) - 0.055, 12.92 * c, c < vec3f(0.0031308));
}
@fragment fn fs_linear(@builtin(position) frag: vec4f) -> @location(0) vec4f { return textureLoad(from_tx, vec2i(frag.xy), 0) / film.total.x; }
@fragment fn fs_show(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let c = textureLoad(from_tx, vec2i(frag.xy), 0) / film.total.x;
    return vec4f(to_srgb(c.rgb * film.total.z), c.a);
}
