// SPDX-License-Identifier: GPL-3.0-or-later
//
// Adds a sample to the picture through the pixel filter, and shows the picture. From
// source/blender/draw/engines/eevee/shaders/eevee_film.bsl.hh.

struct Film {
    total: vec4f,              // weight of all samples, texels, exposure, 0 for the first sample
    texels: array<vec4f, 16>,  // offset, weight; in the first also the view: 0 Standard, 1 AgX
}
@group(0) @binding(1) var<uniform> film: Film;
@group(0) @binding(8) var from_tx: texture_2d<f32>;
@group(0) @binding(9) var before_tx: texture_2d<f32>;
// Half as wide and high, for mipmaps.
@fragment fn fs_shrink(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let size = vec2f(max(textureDimensions(from_tx) / 2u, vec2u(1u)));
    return textureSampleLevel(from_tx, smp, frag.xy / size, 0.0);
}
@group(0) @binding(10) var agx_tx: texture_3d<f32>;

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

// Blender's AgX for an sRGB display (datafiles/colormanagement/config.ocio): into E-Gamut, 25 stops as
// a logarithm, Blender's table, and from its power of 2.4 to sRGB. The numbers are from tools/agx.py.
fn agx_at(p: vec3i) -> vec3f { return textureLoad(agx_tx, p, 0).rgb; }
fn agx(c: vec3f) -> vec3f {
    let gamut = mat3x3f(vec3f(0.559371133, 0.0762207055, 0.0655267118), vec3f(0.304783347, 0.78797177, 0.164546755), vec3f(0.13584556, 0.135807466, 0.769926502));
    let stops = log2(max(gamut * c, vec3f(1.17549435e-38))) * 0.04 + 0.49895723;
    let at = clamp(stops, vec3f(0.0), vec3f(1.0)) * 56.0;
    let lo = min(vec3i(at), vec3i(55));
    let f = at - vec3f(lo);
    // Along the edges of the tetrahedron that holds the point, the largest step first.
    var a = vec3i(1, 0, 0);
    var b = vec3i(1, 1, 0);
    var k = f;
    if (f.x >= f.y) {
        if (f.y >= f.z) { }
        else if (f.x >= f.z) { b = vec3i(1, 0, 1); k = f.xzy; }
        else { a = vec3i(0, 0, 1); b = vec3i(1, 0, 1); k = f.zxy; }
    } else if (f.z >= f.y) { a = vec3i(0, 0, 1); b = vec3i(0, 1, 1); k = f.zyx; }
    else if (f.z >= f.x) { a = vec3i(0, 1, 0); b = vec3i(0, 1, 1); k = f.yzx; }
    else { a = vec3i(0, 1, 0); k = f.yxz; }
    let out = agx_at(lo) * (1.0 - k.x) + agx_at(lo + a) * (k.x - k.y) + agx_at(lo + b) * (k.y - k.z) + agx_at(lo + vec3i(1)) * k.z;
    return to_srgb(pow(max(out, vec3f(0.0)), vec3f(2.4)));
}
// Display colours with straight alpha.
@fragment fn fs_show(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let sum = textureLoad(from_tx, vec2i(frag.xy), 0) / film.total.x;
    var c = sum.rgb * film.total.z;
    if (sum.a > 0.0 && sum.a < 1.0) { c /= sum.a; }
    if (film.texels[0].w == 1.0) { c = agx(c); } else { c = to_srgb(c); }
    return vec4f(c, sum.a);
}
