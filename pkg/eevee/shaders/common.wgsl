// SPDX-License-Identifier: GPL-3.0-or-later
//
// In front of every shader of EEVEE: the numbers of a sample, and the maths they share. From
// source/blender: draw/engines/eevee/shaders (eevee_bxdf_lut_lib, eevee_octahedron_lib,
// eevee_lightprobe_sphere, eevee_gbuffer_types) and gpu/shaders/common (gpu_shader_math_*).
//
// Bindings mean the same everywhere: 0 the sample, 1 to 5 buffers, 6 the look-up tables, 7 a sampler.

struct Uniforms {
    winmat: mat4x4f,   // moved by part of a pixel
    viewmat: mat4x4f,
    viewinv: mat4x4f,
    wininv: mat4x4f,
    size: vec4f,       // width, height and one over each
    lens: vec4f,       // near, far, 1 in perspective, lights
    rng: vec4f,        // closure, transparency, light probe, film
    clamp: vec4f,      // direct, indirect, then what each is multiplied by
    world: vec4f,      // resolution of the world's probe, opacity of the background, sun threshold, sample
    shadow: vec4f,     // three random numbers, steps of a ray
    filter_: vec4f,    // two random numbers, rays, texels of a shadow map
    ray: vec4f,        // 0 seen by the camera, 1 a shadow, 2 diffuse light, 3 reflections
    sh: array<vec4f, 4>, // the world's light: L0, then L1 -1, 0, 1
}
@group(0) @binding(0) var<uniform> u: Uniforms;
@group(0) @binding(6) var util_tx: texture_2d_array<f32>;
@group(0) @binding(7) var smp: sampler;

struct Object {
    model: mat4x4f,
    normal0: vec4f, normal1: vec4f, normal2: vec4f, // columns of the inverse transpose
    color: vec4f,
    info: vec4u,  // flags (8: mirrored), first material slot, slots, pass index
    extra: vec4f, // random number
    space: vec4f, // where generated coordinates are zero in the middle
    span: vec4f,  // and half their size
}

const PI = 3.14159265358979323846;
const INV_PI = 0.318309886183790671538;

fn sq(x: f32) -> f32 { return x * x; }
fn sq3(x: vec3f) -> vec3f { return x * x; }
fn max3(v: vec3f) -> f32 { return max(v.x, max(v.y, v.z)); }
fn sum3(v: vec3f) -> f32 { return v.x + v.y + v.z; }
fn safe_rcp(x: f32) -> f32 { return select(0.0, 1.0 / x, x != 0.0); }
fn safe_div(a: f32, b: f32) -> f32 { return select(0.0, a / b, b != 0.0); }
fn safe_div3(a: vec3f, b: vec3f) -> vec3f { return vec3f(safe_div(a.x, b.x), safe_div(a.y, b.y), safe_div(a.z, b.z)); }
fn sqrt_fast(v: f32) -> f32 { return bitcast<f32>(0x1fbd1df5 + (bitcast<i32>(v) >> 1u)); }
fn normalize_or(v: vec3f, other: vec3f) -> vec3f {
    let d = dot(v, v);
    return select(other, v / sqrt(d), d > 1e-35);
}
fn safe_normalize(v: vec3f) -> vec3f { return normalize_or(v, vec3f(1.0, 0.0, 0.0)); }
fn is_persp() -> bool { return u.lens.z != 0.0; }
// Clip space is OpenGL's, as in Blender, until this turns it into WebGPU's.
fn to_clip(p: vec4f) -> vec4f { return vec4f(p.xy, (p.z + p.w) * 0.5, p.w); }
fn fullscreen(i: u32) -> vec4f { return vec4f(f32((i & 1u) << 2u) - 1.0, f32((i & 2u) << 1u) - 1.0, 1.0, 1.0); }

// Towards the camera.
fn incident(p: vec3f) -> vec3f {
    return select(u.viewinv[2].xyz, normalize(u.viewinv[3].xyz - p), is_persp());
}
fn screen_to_world(frag: vec2f, depth: f32) -> vec3f {
    let uv = vec2f(frag.x * u.size.z, 1.0 - frag.y * u.size.w);
    let h = u.wininv * vec4f(vec3f(uv, depth) * 2.0 - 1.0, 1.0);
    return (u.viewinv * vec4f(h.xyz / h.w, 1.0)).xyz;
}

const UTIL_SCALE = 63.0 / 64.0;
const UTIL_BIAS = 0.5 / 64.0;
fn util_lut(uv: vec2f, layer: i32) -> vec4f { return textureSampleLevel(util_tx, smp, uv * UTIL_SCALE + UTIL_BIAS, layer, 0.0); }
fn util_bsdf(uv: vec2f, z: f32) -> vec4f {
    let layer = z * 16.0 + 4.0;
    let low = floor(layer);
    return mix(util_lut(uv, i32(low)), util_lut(uv, min(i32(low) + 1, 19)), layer - low);
}
fn blue_noise(frag: vec2f) -> vec4f { return textureLoad(util_tx, vec2i(frag) % 64, 0, 0); }

fn basis_up(n: vec3f) -> mat3x3f {
    // from_up_axis: Duff et al., "Building an orthonormal basis, revisited".
    let s = select(-1.0, 1.0, n.z >= 0.0);
    let a = -1.0 / (s + n.z);
    let b = n.x * n.y * a;
    return mat3x3f(vec3f(1.0 + s * n.x * n.x * a, s * b, -s * n.x), vec3f(b, s + n.y * n.y * a, -n.y), n);
}
fn basis_incident(up: vec3f, forward: vec3f) -> mat3x3f {
    let c = dot(up, forward);
    if (c > 0.999999) { return basis_up(up); }
    let x = normalize(forward - up * c);
    return mat3x3f(x, cross(up, x), up);
}

fn oct_from_direction(d: vec3f) -> vec2f {
    let co = d / dot(vec3f(1.0), abs(d));
    var p = co.xy;
    if (co.z < 0.0) { p = (1.0 - abs(co.yx)) * (step(vec2f(0.0), co.xy) * 2.0 - 1.0); }
    return p * 0.5 + 0.5;
}
fn oct_to_direction(uv: vec2f) -> vec3f {
    let co = uv * 2.0 - 1.0;
    let a = abs(co);
    var v = vec3f(co, 1.0 - (a.x + a.y));
    if (a.x + a.y > 1.0) { v = vec3f((abs(co.yx) - 1.0) * -sign(co), v.z); }
    return v;
}
// The normal of the face in 6 bits, for pushing shadow rays off the surface; none when the shading normal
// is nearer to it than that (geometry_normal_pack).
fn face_normal_pack(ng: vec3f, n: vec3f) -> u32 {
    let q = normalize(round(1.36 * ng));
    if (dot(n, ng) > dot(ng, q)) { return 0u; }
    let a = select(vec3u(0u), vec3u(1u, 2u, 4u), q > vec3f(0.0)) | select(vec3u(0u), vec3u(8u, 16u, 32u), q < vec3f(0.0));
    return (a.x | a.y | a.z) << 20u;
}
fn face_normal_unpack(data: u32, n: vec3f) -> vec3f {
    if ((data & (63u << 20u)) == 0u) { return n; }
    return normalize(vec3f((vec3u(data) >> vec3u(20u, 21u, 22u)) & vec3u(1u)) - vec3f((vec3u(data) >> vec3u(23u, 24u, 25u)) & vec3u(1u)));
}
fn normal_pack(n: vec3f) -> vec2f { return oct_from_direction(n) * 2.0 - 1.0; }
fn normal_unpack(p: vec2f) -> vec3f { return normalize(oct_to_direction(p * 0.5 + 0.5)); }

fn clamp_brightness(c: vec3f, limit: f32) -> vec3f {
    let m = max3(abs(c));
    return select(c, c * (limit / m), m > limit);
}

// Spherical harmonics of the first two bands.
fn sh_coef(v: vec3f) -> vec4f { return vec4f(0.282094792, -0.488602512 * v.y, 0.488602512 * v.z, -0.488602512 * v.x); }
fn sh_lambert(sh: array<vec4f, 4>, n: vec3f) -> vec3f {
    let c = sh_coef(n);
    return max(vec3f(0.0), sh[0].rgb * c.x + (sh[1].rgb * c.y + sh[2].rgb * c.z + sh[3].rgb * c.w) * (2.0 / 3.0));
}

// Sphere probes: an octahedral map a layer, its mips blurred more and more.
const PROBE_MIPS = 5;
const PROBE_MAX_ROUGHNESS = 0.7;
fn roughness_to_lod(r: f32) -> f32 {
    let ratio = saturate(r / PROBE_MAX_ROUGHNESS);
    return mix(ratio, sqrt_fast(ratio), 0.4) * f32(PROBE_MIPS - 1);
}
fn lod_to_roughness(lod: f32) -> f32 {
    let a = lod / f32(PROBE_MIPS - 1);
    let b = 0.6;
    let c2 = 0.16;
    return (-sqrt(4.0 * a * b * c2 + c2 * c2) + 2.0 * a * b + c2) / (2.0 * b * b) * PROBE_MAX_ROUGHNESS;
}
fn roughness_to_mix(r: f32) -> f32 { return sq(saturate((r - 0.7) / (0.9 - 0.7))); }
fn probe_uv(dir: vec3f, lod: f32) -> vec2f {
    let res = f32(i32(u.world.x + 0.5) >> u32(lod));
    return oct_from_direction(dir) * ((res - 2.0) / res) + 0.5 / res;
}

// What a pixel of the G-buffer holds of a closure.
const CL_NONE = 0u;
const CL_DIFFUSE = 1u;
const CL_SUBSURFACE = 2u;
const CL_TRANSLUCENT = 3u;
const CL_REFLECTION = 4u;
const CL_REFRACTION = 5u;
const CL_THIN = 6u;
struct Closure { kind: u32, color: vec3f, n: vec3f, data: vec3f } // roughness and IOR, or the radii of subsurface
