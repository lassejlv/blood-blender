// SPDX-License-Identifier: GPL-3.0-or-later
//
// Blurs the world's octahedral map mip by mip, and sums it up as spherical harmonics. From
// source/blender/draw/engines/eevee/shaders/eevee_lightprobe_sphere_bake.bsl.hh.

@group(0) @binding(1) var<uniform> pass_: vec4f; // the mip that is read
@group(0) @binding(8) var from_tx: texture_2d<f32>;
@group(0) @binding(9) var to_img: texture_storage_2d<rgba16float, write>;
@group(0) @binding(2) var<storage, read_write> sums: array<vec4f>; // four a group, then the total

const SAMPLES = 196u;
fn cone_cos(r: f32) -> f32 {
    let m = r * r;
    let c = 1.0 + log(mix(0.01, 0.14, m)) * m * m / 2.0;
    return c * c - max(1.0 - c * c, 0.0);
}
fn radical_inverse(i: u32) -> f32 { return f32(reverseBits(i)) * 2.3283064365386963e-10; }

@compute @workgroup_size(16, 16) fn cs_blur(@builtin(global_invocation_id) id: vec3u) {
    let size = textureDimensions(to_img);
    if (any(id.xy >= size)) { return; }
    let before = lod_to_roughness(pass_.x);
    let now = lod_to_roughness(pass_.x + 1.0);
    let r = max(pow(now * now * now - before * before * before, 1.0 / 3.0), 2e-2);
    let edge = cone_cos(r);
    let m = r * r;
    let dir = normalize(oct_to_direction(vec2f(id.xy) / vec2f(size - 2u)));
    let basis = basis_up(dir);
    let res = f32(textureDimensions(from_tx).x);
    var sum = vec4f(0.0);
    var total = 0.0;
    for (var i = 0u; i < SAMPLES; i++) {
        // sample_uniform_cone
        let c = mix(edge, 1.0, (f32(i) + 0.0) / f32(SAMPLES));
        let s = sqrt(max(1.0 - c * c, 0.0));
        let a = radical_inverse(i) * 2.0 * PI;
        let to = basis * vec3f(s * cos(a), s * sin(a), c);
        let h = saturate(dot(dir, normalize(dir + to)));
        let w = exp(2.0 * (h - 1.0) / (m * m));
        sum += textureSampleLevel(from_tx, smp, oct_from_direction(to) * ((res - 2.0) / res) + 0.5 / res, 0.0) * w;
        total += w;
    }
    textureStore(to_img, vec2i(id.xy), sum * safe_rcp(total));
}

fn solid_angle(a: vec3f, b: vec3f, c: vec3f) -> f32 { return 2.0 * atan2(abs(dot(a, cross(b, c))), 1.0 + dot(b, c) + dot(a, c) + dot(a, b)); }
fn texel_solid_angle(at: vec2i, extent: i32) -> f32 {
    if (any(at >= vec2i(extent - 1))) { return 0.0; }
    let half = extent / 2;
    let w = select(at, vec2i(extent - 2) - at, at >= vec2i(half));
    let lo = clamp(vec2f(w) - 0.5, vec2f(0.0), vec2f(f32(half - 1)));
    let hi = clamp(vec2f(w) + 0.5, vec2f(0.0), vec2f(f32(half - 1)));
    let k = f32(extent - 2);
    let a = normalize(oct_to_direction(lo / k));
    let b = normalize(oct_to_direction(vec2f(hi.x, lo.y) / k));
    let c = normalize(oct_to_direction(vec2f(lo.x, hi.y) / k));
    let d = normalize(oct_to_direction(hi / k));
    var s = solid_angle(a, b, c) + solid_angle(c, b, d);
    if (w.x == half - 1) { s *= 2.0; }
    if (w.y == half - 1) { s *= 2.0; }
    return s;
}
// One group a square of 32 texels, one direction a group, as in Blender.
@compute @workgroup_size(1) fn cs_sum(@builtin(workgroup_id) id: vec3u, @builtin(num_workgroups) n: vec3u) {
    let extent = i32(textureDimensions(from_tx).x);
    var sum = vec3f(0.0);
    for (var y = 0; y < 32; y++) {
        for (var x = 0; x < 32; x++) {
            let at = vec2i(id.xy) * 32 + vec2i(x, y);
            sum += textureLoad(from_tx, at, 0).rgb * texel_solid_angle(at, extent);
        }
    }
    let k = f32(extent - 2);
    let a = normalize(oct_to_direction(vec2f(id.xy * 32u) / k));
    let b = normalize(oct_to_direction(vec2f(id.xy * 32u + 32u) / k));
    let c = sh_coef(normalize(a + b));
    let at = 4u * (id.y * n.x + id.x);
    for (var i = 0u; i < 4u; i++) { sums[at + i] = vec4f(sum * c[i], 0.0); }
}
