// SPDX-License-Identifier: GPL-3.0-or-later
//
// Lights what the G-buffer holds, by lamps and by the world. From
// source/blender/draw/engines/eevee/shaders: eevee_light_lib, eevee_light_eval, eevee_ltc_lib,
// eevee_ltc_lut_lib, eevee_bxdf_diffuse, eevee_bxdf_microfacet, eevee_lightprobe, eevee_deferred_eval
// and eevee_deferred_combine (.bsl.hh).

struct Light {
    x: vec4f,       // the lamp's axes; w is its place
    y: vec4f,
    z: vec4f,
    color: vec4f,   // w: what it is
    power: vec4f,   // diffuse, specular, transmission, volume, each with the shape's radiance in it
    shape: vec4f,   // half sizes of an area or the radius twice, one over the square of its reach, radius
    spot: vec4f,    // size inverse, mul, bias
}
const SUN = 0.0;
const POINT = 1.0;      // a sphere
const POINT_DISK = 2.0; // a disk that faces the shaded point
const SPOT = 3.0;
const SPOT_DISK = 4.0;
const RECT = 5.0;
const ELLIPSE = 6.0;
fn is_area(l: Light) -> bool { return l.color.w >= RECT; }
fn is_spot(l: Light) -> bool { return l.color.w == SPOT || l.color.w == SPOT_DISK; }
fn is_sphere(l: Light) -> bool { return l.color.w == POINT || l.color.w == SPOT; }

@group(0) @binding(1) var<storage, read> lights: array<Light>;
@group(0) @binding(8) var depth_tx: texture_depth_2d;
@group(0) @binding(9) var emit_tx: texture_2d<f32>;
@group(0) @binding(10) var bin0_tx: texture_2d<f32>;
@group(0) @binding(11) var bin1_tx: texture_2d<f32>;
@group(0) @binding(12) var bin2_tx: texture_2d<f32>;
@group(0) @binding(13) var normal_tx: texture_2d<f32>;
@group(0) @binding(14) var extra_tx: texture_2d<f32>;
@group(0) @binding(15) var kind_tx: texture_2d<u32>;
@group(0) @binding(17) var probe_tx: texture_2d<f32>;

// --- Linearly transformed cosines.

struct Ltc { minv: mat3x3f, attenuation: f32, two_sided: bool }
fn ltc_ggx(n: vec3f, v: vec3f, cos_theta: f32, roughness: f32) -> Ltc {
    let m = util_lut(vec2f(roughness, sqrt(saturate(1.0 - cos_theta))), 2);
    let minv = mat3x3f(vec3f(m.x, 0.0, m.y), vec3f(0.0, 1.0, 0.0), vec3f(m.z, 0.0, m.w));
    return Ltc(minv * transpose(basis_incident(n, v)), saturate((roughness - 0.15) * 2.5), false);
}
fn ltc_cosine(n: vec3f, v: vec3f) -> Ltc { return Ltc(transpose(basis_incident(n, v)), 1.0, false); }

fn clipped_sphere(z: f32, form: f32) -> f32 { return util_lut(vec2f(z * 0.5 + 0.5, form), 1).w; }

fn solve_cubic(c_in: vec4f) -> vec3f {
    var c = vec4f(c_in.xyz / c_in.w, c_in.w);
    c = vec4f(c.x, c.yz / 3.0, c.w);
    let a = c.w;
    let b = c.z;
    let cc = c.y;
    let d = c.x;
    let delta = vec3f(-c.zy * c.zz + c.yx, dot(vec2f(c.z, -c.y), c.xy));
    let root_discr = sqrt(clamp(dot(vec2f(4.0 * delta.x, -delta.y), delta.zy), 0.0, 3.4e38));
    var xlc: vec2f;
    var xsc: vec2f;
    {
        let da = -2.0 * b * delta.x + delta.y;
        let theta = atan2(root_discr, -da) / 3.0;
        let k = 2.0 * sqrt(-delta.x);
        let x1 = k * cos(theta);
        let x3 = k * cos(theta + (2.0 / 3.0) * PI);
        xlc = vec2f(select(x3, x1, x1 + x3 > 2.0 * b) - b, a);
    }
    {
        let dd = -d * delta.y + 2.0 * cc * delta.z;
        let theta = atan2(d * root_discr, -dd) / 3.0;
        let k = 2.0 * sqrt(-delta.z);
        let x1 = k * cos(theta);
        let x3 = k * cos(theta + (2.0 / 3.0) * PI);
        xsc = vec2f(-d, select(x3, x1, x1 + x3 < 2.0 * cc) + cc);
    }
    let e = xlc.y * xsc.y;
    let f = -xlc.x * xsc.y - xlc.y * xsc.x;
    let g = xlc.x * xsc.x;
    let xmc = vec2f(cc * f - b * g, -b * f + cc * e);
    let root = vec3f(xsc.x / xsc.y, xmc.x / xmc.y, xlc.x / xlc.y);
    if (root.x < root.y && root.x < root.z) { return root.yxz; }
    if (root.z < root.x && root.z < root.y) { return root.xzy; }
    return root;
}
fn edge_integral(a: vec3f, b: vec3f) -> vec3f {
    let x = dot(a, b);
    let y = abs(x);
    let v = (0.8543985 + (0.4965155 + 0.0145206 * y) * y) / (3.4175940 + (4.1616724 + y) * y);
    return cross(a, b) * select(0.5 * inverseSqrt(max(1.0 - x * x, 1e-7)) - v, v, x > 0.0);
}

struct Shape { a: vec3f, b: vec3f, c: vec3f, d: vec3f, n: vec3f, radius: f32 }
fn shape_of(l: Light, dir: vec3f, dist: f32) -> Shape {
    var px = l.x.xyz;
    var py = l.y.xyz;
    if (!is_area(l)) {
        let m = basis_up(dir);
        px = m[0];
        py = m[1];
    }
    var size = l.shape.xy;
    if (is_sphere(l)) { size = vec2f(size.x * inverseSqrt(max(1e-8, 1.0 - sq(size.x / dist)))); }
    var s: Shape;
    let at = dir * dist;
    s.n = cross(px, py);
    if (l.color.w == RECT) {
        s.a = px * size.x - py * size.y;
        s.b = px * size.x + py * size.y;
        s.c = -s.a + at;
        s.d = -s.b + at;
        s.a += at;
        s.b += at;
        s.radius = 0.5 * distance(s.a, s.c) / dist;
    } else {
        s.a = -px * size.x - py * size.y;
        s.b = px * size.x - py * size.y;
        s.c = -s.a + at;
        s.a += at;
        s.b += at;
        s.radius = max(size.x, size.y) / dist;
    }
    return s;
}

fn form_attenuation(s: Shape, t: Ltc, l: vec3f) -> f32 {
    let m = t.minv;
    let d = normalize(vec3f(m[1][0] * m[2][1] - m[2][0] * m[1][1], -(m[0][0] * m[2][1] - m[2][0] * m[0][1]), m[0][0] * m[1][1] - m[1][0] * m[0][1]));
    let v = normalize_or(d * dot(l, s.n) - l * dot(d, s.n), vec3f(0.0));
    let vd = dot(v, d);
    var x = safe_div(dot(d, l) * vd - dot(v, l), 1.0 - vd * vd);
    if (x >= 0.0 && x < s.radius) { return 1.0; }
    x = min(abs(x), s.radius);
    var a = saturate(normalize(m * (l + x * v)).z);
    a = saturate(a / 0.5);
    a = saturate((a * 0.15 + a) / (0.15 + a));
    return a + (1.0 - a) * t.attenuation;
}
fn finish_form(form: f32, z: f32, s: Shape, t: Ltc, l: vec3f) -> f32 {
    if (t.two_sided) { return form * INV_PI; }
    let f = form * form_attenuation(s, t, l);
    return f * clipped_sphere(z, f);
}
fn ltc_quad(s: Shape, t: Ltc, l: vec3f) -> f32 {
    let a = normalize(t.minv * s.a);
    let b = normalize(t.minv * s.b);
    let c = normalize(t.minv * s.c);
    let d = normalize(t.minv * s.d);
    let avg = edge_integral(a, b) + edge_integral(b, c) + edge_integral(c, d) + edge_integral(d, a);
    let inv = inverseSqrt(dot(avg, avg));
    return finish_form(saturate(1.0 / inv), avg.z * inv, s, t, l);
}
fn ltc_disk(s: Shape, t: Ltc, l: vec3f) -> f32 {
    let c = t.minv * (0.5 * (s.a + s.c));
    var v1 = t.minv * (0.5 * (s.b - s.c));
    var v2 = t.minv * (0.5 * (s.b - s.a));
    let d11 = dot(v1, v1);
    let d22 = dot(v2, v2);
    let d12 = dot(v1, v2);
    var a: f32;
    var inv_b: f32;
    if (abs(d12) / sqrt(d11 * d22) > 0.0007) {
        let tr = d11 + d22;
        let det = sqrt(-d12 * d12 + d11 * d22);
        let p = 0.5 * sqrt(tr - 2.0 * det);
        let q = 0.5 * sqrt(tr + 2.0 * det);
        let e_max = sq(p + q);
        let e_min = sq(p - q);
        var w1: vec3f;
        var w2: vec3f;
        if (d11 > d22) {
            w1 = d12 * v1 + (e_max - d11) * v2;
            w2 = d12 * v1 + (e_min - d11) * v2;
        } else {
            w1 = d12 * v2 + (e_max - d22) * v1;
            w2 = d12 * v2 + (e_min - d22) * v1;
        }
        a = 1.0 / e_max;
        inv_b = e_min;
        v1 = normalize(w1);
        v2 = normalize(w2);
    } else {
        a = 1.0 / d11;
        inv_b = d22;
        v1 *= sqrt(a);
        v2 *= inverseSqrt(inv_b);
    }
    var v3 = normalize(cross(v1, v2));
    if (dot(c, v3) < 0.0) { v3 = -v3; }
    let inv_l = 1.0 / dot(v3, c);
    let x0 = dot(v1, c) * inv_l;
    let y0 = dot(v2, c) * inv_l;
    let ab = a * inv_b;
    inv_b *= inv_l * inv_l;
    let k = 1.0 + x0 * x0;
    let c0 = ab * inv_b;
    let e = solve_cubic(vec4f(c0, ab * (k + y0 * y0) - c0 - inv_b, inv_b - ab * k - (1.0 + y0 * y0), 1.0));
    let avg = normalize(mat3x3f(v1, v2, v3) * vec3f(ab * x0 / (ab - e.y), y0 / (1.0 - e.y), 1.0));
    let l1 = inverseSqrt(-e.z / e.y);
    let l2 = inverseSqrt(-e.x / e.y);
    return finish_form(saturate(l1 * l2 * inverseSqrt((1.0 + l1 * l1) * (1.0 + l2 * l2))), avg.z, s, t, l);
}

// --- One lamp on one closure.

struct Lit { ltc: Ltc, power: u32 }
fn dominant_reflection(n: vec3f, v: vec3f, r: f32) -> vec3f {
    let m = r * r;
    let s = 1.0 - m;
    return normalize(mix(n, -reflect(v, n), s * (sqrt(s) + m)));
}
fn dominant_transmission(n: vec3f, v: vec3f, ior: f32, r: f32) -> vec3f {
    let m = r * r;
    let s = 1.0 - m;
    return normalize(mix(-n, refract(-v, n, 1.0 / ior), s * (sqrt(s) + m)));
}
fn transmission_roughness(r: f32, ior: f32) -> f32 {
    return r * sqrt_fast(select(saturate(1.0 - ior) * 0.64, 1.0 - 1.0 / ior, ior > 1.0));
}
fn lit_of(c: Closure, v: vec3f) -> Lit {
    switch c.kind {
        case CL_REFLECTION: { return Lit(ltc_ggx(c.n, v, dot(c.n, v), c.data.x), 1u); }
        case CL_TRANSLUCENT: { return Lit(ltc_cosine(-c.n, v), 0u); }
        case CL_REFRACTION: {
            let r = refract(-v, c.n, 1.0 / c.data.y);
            return Lit(ltc_ggx(-c.n, v, dot(-c.n, r), transmission_roughness(c.data.x, c.data.y)), 2u);
        }
        case CL_THIN: { return Lit(ltc_ggx(-c.n, v, dot(c.n, v), c.data.x), 2u); }
        default: { return Lit(ltc_cosine(c.n, v), 0u); }
    }
}
struct Ray { dir: vec3f, dist: f32, fade: f32 }
fn ray_to(l: Light, p: vec3f) -> Ray {
    if (l.color.w == SUN) { return Ray(l.z.xyz, 1.0, 1.0); }
    let to = vec3f(l.x.w, l.y.w, l.z.w) - p;
    let dist = length(to);
    let dir = to / dist;
    var fade = 1.0;
    if (is_spot(l)) {
        let q = vec3f(dot(l.x.xyz, dir), dot(l.y.xyz, dir), dot(l.z.xyz, dir));
        let w = q.xy * l.spot.xy / q.z;
        fade = select(0.0, smoothstep(0.0, 1.0, inverseSqrt(1.0 + dot(w, w)) * l.spot.z + l.spot.w), q.z > 0.0);
    } else if (is_area(l)) { fade = f32(dot(dir, l.z.xyz) > 0.0); }
    return Ray(dir, dist, fade * sq(saturate(1.0 - sq(dist * dist * l.shape.z))));
}
fn lamp(l: Light, r: Ray, s: Shape, c: Lit) -> vec3f {
    let power = r.fade * l.power[c.power];
    if (power < 1e-30) { return vec3f(0.0); }
    var form = 1.0;
    if (l.color.w == RECT) { form = ltc_quad(s, c.ltc, r.dir); }
    else if (!is_sphere(l) || r.dist >= l.shape.w) { form = ltc_disk(s, c.ltc, r.dir); }
    return l.color.rgb * (power * form);
}

// --- The world.

fn probe(dir: vec3f, lod: f32) -> vec3f {
    let a = floor(lod);
    let b = ceil(lod);
    return mix(textureSampleLevel(probe_tx, smp, probe_uv(dir, a), a).rgb, textureSampleLevel(probe_tx, smp, probe_uv(dir, b), b).rgb, lod - a);
}
fn world_light(c: Closure, v: vec3f) -> vec3f {
    var dir = c.n;
    var r = 1.0;
    switch c.kind {
        case CL_REFLECTION: { r = c.data.x; dir = dominant_reflection(c.n, v, r); }
        case CL_REFRACTION: { r = transmission_roughness(c.data.x, c.data.y); dir = dominant_transmission(c.n, v, c.data.y, r); }
        case CL_THIN: { r = c.data.x; dir = dominant_reflection(-c.n, reflect(v, c.n), r); }
        case CL_TRANSLUCENT: { dir = -c.n; }
        default: {}
    }
    let k = roughness_to_mix(r);
    var out = vec3f(0.0);
    if (k < 1.0) { out = probe(dir, roughness_to_lod(r)) * (1.0 - k); }
    if (k > 0.0) { out += sh_lambert(u.sh, dir) * k; }
    return out;
}

@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return fullscreen(i); }

@fragment fn fs_light(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let at = vec2i(frag.xy);
    let emit = textureLoad(emit_tx, at, 0);
    let kinds = textureLoad(kind_tx, at, 0).x;
    if (kinds == 0u) { return emit; }
    let p = screen_to_world(frag.xy, textureLoad(depth_tx, at, 0));
    let v = incident(p);
    let n01 = textureLoad(normal_tx, at, 0);
    let extra = textureLoad(extra_tx, at, 0);
    let t0 = textureLoad(bin0_tx, at, 0);
    let t1 = textureLoad(bin1_tx, at, 0);
    let t2 = textureLoad(bin2_tx, at, 0);
    var c: array<Closure, 3>;
    c[0] = Closure(kinds & 15u, t0.rgb, normal_unpack(n01.xy), vec3f(t0.a, extra.zw));
    c[1] = Closure((kinds >> 4u) & 15u, t1.rgb, normal_unpack(n01.zw), vec3f(t1.a, 0.0, 0.0));
    c[2] = Closure((kinds >> 8u) & 15u, t2.rgb, normal_unpack(extra.xy), vec3f(t2.a, 0.0, 0.0));
    var lit: array<Lit, 3>;
    var sums: array<vec3f, 3>;
    for (var k = 0u; k < 3u; k++) { if (c[k].kind != CL_NONE) { lit[k] = lit_of(c[k], v); } }
    for (var i = 0u; i < u32(u.lens.w); i++) {
        let l = lights[i];
        let r = ray_to(l, p);
        if (r.fade < 1e-6) { continue; }
        let s = shape_of(l, r.dir, r.dist);
        for (var k = 0u; k < 3u; k++) { if (c[k].kind != CL_NONE) { sums[k] += lamp(l, r, s, lit[k]); } }
    }
    var direct = vec3f(0.0);
    var indirect = vec3f(0.0);
    for (var k = 0u; k < 3u; k++) {
        if (c[k].kind == CL_NONE) { continue; }
        direct += sums[k] * c[k].color;
        indirect += world_light(c[k], v) * c[k].color;
    }
    direct = clamp_brightness(direct, u.clamp.x) * u.clamp.z;
    indirect = clamp_brightness(indirect, u.clamp.y) * u.clamp.w;
    return vec4f(emit.rgb + direct + indirect, emit.a);
}
