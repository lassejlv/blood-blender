// SPDX-License-Identifier: GPL-3.0-or-later
//
// The nodes that make numbers, vectors and colours. From source/blender/gpu/shaders/material
// (gpu_shader_material_*.bsl.hh) and gpu/shaders/nodes (gpu_shader_common_math, _hash, _color_utils).
//
// Which operation a node does is a number that codegen writes into the call, so the driver drops the
// others. The numbers are the places in the enums of pkg/shade/enums.blood.

fn safe_mod(a: f32, b: f32) -> f32 { return select(0.0, a - trunc(a / b) * b, b != 0.0); }
fn safe_mod3(a: vec3f, b: vec3f) -> vec3f { return vec3f(safe_mod(a.x, b.x), safe_mod(a.y, b.y), safe_mod(a.z, b.z)); }
// Of a negative number too, when the exponent is whole.
fn any_pow(x: f32, y: f32) -> f32 {
    if (y == 0.0) { return 1.0; }
    if (x < 0.0) {
        if (safe_mod(-y, 2.0) == 0.0) { return pow(-x, y); }
        return -pow(-x, y);
    }
    if (x == 0.0) { return 0.0; }
    return pow(x, y);
}
fn wrap_in(a: f32, b: f32, c: f32) -> f32 {
    let r = b - c;
    if (r == 0.0) { return c; }
    return a - r * select(1.0, floor((a - c) / r), a != b);
}
fn smooth_min(a: f32, b: f32, c: f32) -> f32 {
    if (c == 0.0) { return min(a, b); }
    let h = max(c - abs(a - b), 0.0) / c;
    return min(a, b) - h * h * h * c * (1.0 / 6.0);
}

fn node_math(op: i32, a: f32, b: f32, c: f32, limited: f32, out: ptr<function, f32>) {
    var r = 0.0;
    switch op {
        case 0: { r = a + b; }
        case 1: { r = a - b; }
        case 2: { r = a * b; }
        case 3: { r = safe_div(a, b); }
        case 4: { r = a * b + c; }
        case 5: {
            if (a >= 0.0) { r = any_pow(a, b); }
            else {
                let f = fract(abs(b));
                if (f > 0.999 || f < 0.001) { r = any_pow(a, floor(b + 0.5)); }
            }
        }
        case 6: { if (a > 0.0 && b > 0.0) { r = log2(a) / log2(b); } }
        case 7: { if (a > 0.0) { r = sqrt(a); } }
        case 8: { r = inverseSqrt(a); }
        case 9: { r = abs(a); }
        case 10: { r = exp(a); }
        case 11: { r = min(a, b); }
        case 12: { r = max(a, b); }
        case 13: { r = select(0.0, 1.0, a < b); }
        case 14: { r = select(0.0, 1.0, a > b); }
        case 15: { r = sign(a); }
        case 16: { r = select(0.0, 1.0, abs(a - b) <= max(c, 1e-5)); }
        case 17: { r = smooth_min(a, b, c); }
        case 18: { r = -smooth_min(-a, -b, c); }
        case 19: { r = floor(a + 0.5); }
        case 20: { r = floor(a); }
        case 21: { r = ceil(a); }
        case 22: { r = trunc(a); }
        case 23: { r = a - floor(a); }
        case 24: { r = safe_mod(a, b); }
        case 25: { if (b != 0.0) { r = a - floor(a / b) * b; } }
        case 26: { r = wrap_in(a, b, c); }
        case 27: { r = floor(safe_div(a, b)) * b; }
        case 28: { if (b != 0.0) { r = abs(fract((a - b) / (b * 2.0)) * b * 2.0 - b); } }
        case 29: { r = sin(a); }
        case 30: { r = cos(a); }
        case 31: { r = tan(a); }
        case 32: { if (abs(a) <= 1.0) { r = asin(a); } }
        case 33: { if (abs(a) <= 1.0) { r = acos(a); } }
        case 34: { r = atan(a); }
        case 35: { if (a != 0.0 || b != 0.0) { r = atan2(a, b); } }
        case 36: { r = sinh(a); }
        case 37: { r = cosh(a); }
        case 38: { r = tanh(a); }
        case 39: { r = radians(a); }
        case 40: { r = degrees(a); }
        default: {}
    }
    *out = select(r, saturate(r), limited != 0.0);
}
fn node_vector_math(op: i32, a: vec3f, b: vec3f, c: vec3f, scale: f32, out: ptr<function, vec3f>, value: ptr<function, f32>) {
    var r = vec3f(0.0);
    switch op {
        case 0: { r = a + b; }
        case 1: { r = a - b; }
        case 2: { r = a * b; }
        case 3: { r = safe_div3(a, b); }
        case 4: { r = a * b + c; }
        case 5: { r = cross(a, b); }
        case 6: { r = b * safe_div(dot(a, b), dot(b, b)); }
        case 7: { r = reflect(a, normalize_or(b, vec3f(0.0))); }
        case 8: { r = refract(a, normalize_or(b, vec3f(0.0)), scale); }
        case 9: { r = faceForward(a, b, c); }
        case 10: { *value = dot(a, b); }
        case 11: { *value = distance(a, b); }
        case 12: { *value = length(a); }
        case 13: { r = a * scale; }
        case 14: { r = normalize_or(a, a); }
        case 15: { r = abs(a); }
        case 16: { r = vec3f(any_pow(a.x, b.x), any_pow(a.y, b.y), any_pow(a.z, b.z)); }
        case 17: { r = sign(a); }
        case 18: { r = min(a, b); }
        case 19: { r = max(a, b); }
        case 20: { r = floor(a + 0.5); }
        case 21: { r = floor(a); }
        case 22: { r = ceil(a); }
        case 23: { r = fract(a); }
        case 24: { r = safe_mod3(a, b); }
        case 25: { r = vec3f(wrap_in(a.x, b.x, c.x), wrap_in(a.y, b.y, c.y), wrap_in(a.z, b.z, c.z)); }
        case 26: { r = floor(safe_div3(a, b)) * b; }
        case 27: { r = sin(a); }
        case 28: { r = cos(a); }
        case 29: { r = tan(a); }
        default: {}
    }
    *out = r;
}

// --- Colours.

fn rgb_hsv(c: vec3f) -> vec3f {
    let v = max3(c);
    let d = v - min(c.x, min(c.y, c.z));
    let s = safe_div(d, v);
    if (s == 0.0) { return vec3f(0.0, 0.0, v); }
    let k = (vec3f(v) - c) / d;
    var h = 4.0 + k.y - k.x;
    if (c.x == v) { h = k.z - k.y; } else if (c.y == v) { h = 2.0 + k.x - k.z; }
    h /= 6.0;
    return vec3f(select(h, h + 1.0, h < 0.0), s, v);
}
fn hsv_rgb(c: vec3f) -> vec3f {
    let v = c.z;
    if (c.y == 0.0) { return vec3f(v); }
    let h = select(c.x, 0.0, c.x == 1.0) * 6.0;
    let i = floor(h);
    let f = h - i;
    let p = v * (1.0 - c.y);
    let q = v * (1.0 - c.y * f);
    let t = v * (1.0 - c.y * (1.0 - f));
    if (i == 0.0) { return vec3f(v, t, p); }
    if (i == 1.0) { return vec3f(q, v, p); }
    if (i == 2.0) { return vec3f(p, v, t); }
    if (i == 3.0) { return vec3f(p, q, v); }
    if (i == 4.0) { return vec3f(t, p, v); }
    return vec3f(v, p, q);
}
fn rgb_hsl(c: vec3f) -> vec3f {
    let hi = max3(c);
    let lo = min(c.x, min(c.y, c.z));
    let l = min(1.0, (hi + lo) / 2.0);
    if (hi == lo) { return vec3f(0.0, 0.0, l); }
    let d = hi - lo;
    let s = select(d / (hi + lo), d / (2.0 - hi - lo), l > 0.5);
    var h = (c.x - c.y) / d + 4.0;
    if (hi == c.x) { h = (c.y - c.z) / d + select(0.0, 6.0, c.y < c.z); } else if (hi == c.y) { h = (c.z - c.x) / d + 2.0; }
    return vec3f(h / 6.0, s, l);
}
fn hsl_rgb(c: vec3f) -> vec3f {
    let k = saturate(vec3f(abs(c.x * 6.0 - 3.0) - 1.0, 2.0 - abs(c.x * 6.0 - 2.0), 2.0 - abs(c.x * 6.0 - 4.0)));
    return (k - 0.5) * ((1.0 - abs(2.0 * c.z - 1.0)) * c.y) + c.z;
}
fn dodge(a: f32, b: f32, f: f32) -> f32 {
    if (a == 0.0) { return 0.0; }
    let t = 1.0 - f * b;
    if (t <= 0.0) { return 1.0; }
    return min(a / t, 1.0);
}
fn burn(a: f32, b: f32, f: f32) -> f32 {
    let t = 1.0 - f + f * b;
    if (t <= 0.0) { return 0.0; }
    return saturate(1.0 - (1.0 - a) / t);
}
fn blend(mode: i32, f: f32, a: vec3f, b: vec3f) -> vec3f {
    let g = 1.0 - f;
    switch mode {
        case 0: { return a * g + b * f; }
        case 1: { return mix(a, min(a, b), f); }
        case 2: { return a * (g + f * b); }
        case 3: { return vec3f(burn(a.x, b.x, f), burn(a.y, b.y, f), burn(a.z, b.z, f)); }
        case 4: { return mix(a, max(a, b), f); }
        case 5: { return 1.0 - (g + f * (1.0 - b)) * (1.0 - a); }
        case 6: { return vec3f(dodge(a.x, b.x, f), dodge(a.y, b.y, f), dodge(a.z, b.z, f)); }
        case 7: { return a + f * b; }
        case 8: { return select(1.0 - (g + 2.0 * f * (1.0 - b)) * (1.0 - a), a * (g + 2.0 * f * b), a < vec3f(0.5)); }
        case 9: { return g * a + f * ((1.0 - a) * b * a + a * (1.0 - (1.0 - b) * (1.0 - a))); }
        case 10: { return a + f * (2.0 * (b - 0.5)); }
        case 11: { return mix(a, abs(a - b), f); }
        case 12: { return max(mix(a, a + b - 2.0 * a * b, f), vec3f(0.0)); }
        case 13: { return a - f * b; }
        case 14: { return select(a, g * a + f * a / b, b != vec3f(0.0)); }
        default: {}
    }
    let y = rgb_hsv(b);
    var x = rgb_hsv(a);
    switch mode {
        case 15: { if (y.y != 0.0) { return mix(a, hsv_rgb(vec3f(y.x, x.yz)), f); } return a; }
        case 16: { if (x.y != 0.0) { return hsv_rgb(vec3f(x.x, g * x.y + f * y.y, x.z)); } return a; }
        case 17: { if (y.y != 0.0) { return mix(a, hsv_rgb(vec3f(y.xy, x.z)), f); } return a; }
        default: { return hsv_rgb(vec3f(x.xy, g * x.z + f * y.z)); }
    }
}
fn node_mix_color(mode: i32, f: f32, a: vec3f, b: vec3f, clamp_factor: f32, clamp_result: f32, out: ptr<function, vec3f>) {
    let c = blend(mode, select(f, saturate(f), clamp_factor != 0.0), a, b);
    *out = select(c, saturate(c), clamp_result != 0.0);
}
fn node_mix_number(f: f32, a: f32, b: f32, clamp_factor: f32, out: ptr<function, f32>) {
    let k = select(f, saturate(f), clamp_factor != 0.0);
    *out = a * (1.0 - k) + b * k;
}
fn node_mix_vector(f: vec3f, a: vec3f, b: vec3f, clamp_factor: f32, out: ptr<function, vec3f>) {
    let k = select(f, saturate(f), clamp_factor != 0.0);
    *out = a * (1.0 - k) + b * k;
}
fn node_separate(mode: i32, c: vec3f, x: ptr<function, f32>, y: ptr<function, f32>, z: ptr<function, f32>) {
    var r = c;
    if (mode == 1) { r = rgb_hsv(c); } else if (mode == 2) { r = rgb_hsl(c); }
    *x = r.x;
    *y = r.y;
    *z = r.z;
}
fn node_combine(mode: i32, x: f32, y: f32, z: f32, out: ptr<function, vec3f>) {
    let c = vec3f(x, y, z);
    if (mode == 1) { *out = hsv_rgb(c); } else if (mode == 2) { *out = hsl_rgb(c); } else { *out = c; }
}
fn node_hue_sat(hue: f32, sat: f32, value: f32, f: f32, c: vec3f, out: ptr<function, vec3f>) {
    let h = rgb_hsv(c);
    *out = mix(c, hsv_rgb(vec3f(fract(h.x + hue + 0.5), saturate(h.y * sat), h.z * value)), f);
}
fn node_invert(f: f32, c: vec3f, out: ptr<function, vec3f>) { *out = mix(c, 1.0 - c, f); }
fn node_gamma(c: vec3f, g: f32, out: ptr<function, vec3f>) {
    *out = select(c, vec3f(any_pow(c.x, g), any_pow(c.y, g), any_pow(c.z, g)), c > vec3f(0.0));
}
fn node_bright(c: vec3f, bright: f32, contrast: f32, out: ptr<function, vec3f>) { *out = max((1.0 + contrast) * c + bright - contrast * 0.5, vec3f(0.0)); }
fn node_to_bw(c: vec3f, out: ptr<function, f32>) { *out = to_gray(c); }

fn node_clamp(kind: i32, v: f32, lo: f32, hi: f32, out: ptr<function, f32>) {
    if (kind == 1 && lo > hi) { *out = clamp(v, hi, lo); } else { *out = min(max(v, lo), hi); }
}
fn range_factor(kind: i32, f_in: f32, steps: f32) -> f32 {
    switch kind {
        case 1: { return select(0.0, floor(f_in * (steps + 1.0)) / steps, steps > 0.0); }
        case 2: { let f = saturate(f_in); return (3.0 - 2.0 * f) * f * f; }
        case 3: { let f = saturate(f_in); return f * f * f * (f * (f * 6.0 - 15.0) + 10.0); }
        default: { return f_in; }
    }
}
fn node_map_range(kind: i32, v: f32, a: f32, b: f32, c: f32, d: f32, steps: f32, limited: f32, out: ptr<function, f32>) {
    if (a == b) { *out = 0.0; return; }
    let r = c + range_factor(kind, (v - a) / (b - a), steps) * (d - c);
    *out = select(r, clamp(r, min(c, d), max(c, d)), limited != 0.0 && kind < 2);
}
fn node_map_range_vector(kind: i32, v: vec3f, a: vec3f, b: vec3f, c: vec3f, d: vec3f, steps: vec3f, limited: f32, out: ptr<function, vec3f>) {
    var f = safe_div3(v - a, b - a);
    if (kind == 1) { f = safe_div3(floor(f * (steps + 1.0)), steps); }
    else { f = vec3f(range_factor(kind, f.x, 0.0), range_factor(kind, f.y, 0.0), range_factor(kind, f.z, 0.0)); }
    let r = c + f * (d - c);
    *out = select(r, clamp(r, min(c, d), max(c, d)), limited != 0.0 && kind < 2);
}
// Rows of a table in `params`, from `first`, for 0 to 1.
fn table_at(first: i32, count: i32, x: f32) -> vec4f {
    let at = saturate(x) * f32(count - 1);
    let i = min(i32(at), count - 2);
    return mix(params[first + i], params[first + i + 1], at - f32(i));
}
fn node_ramp(first: i32, count: i32, stepped: i32, f: f32, color: ptr<function, vec3f>, alpha: ptr<function, f32>) {
    var c = table_at(first, count, f);
    if (stepped != 0) { c = params[first + i32(saturate(f) * f32(count - 1) + 0.5)]; }
    *color = c.rgb;
    *alpha = c.a;
}

// Three curves in the columns of a table, beyond its ends straight on or level.
fn curve_at(first: i32, count: i32, straight: bool, x: f32) -> vec3f {
    if (straight && x < 0.0) { let a = params[first].rgb; return a + (params[first + 1].rgb - a) * x * f32(count - 1); }
    if (straight && x > 1.0) { let a = params[first + count - 1].rgb; return a + (a - params[first + count - 2].rgb) * (x - 1.0) * f32(count - 1); }
    return table_at(first, count, x).rgb;
}
fn node_curves(first: i32, count: i32, straight: i32, lo: f32, hi: f32, f: f32, v: vec3f, out: ptr<function, vec3f>) {
    let x = (v - lo) / (hi - lo);
    let s = straight != 0;
    *out = mix(v, vec3f(curve_at(first, count, s, x.x).x, curve_at(first, count, s, x.y).y, curve_at(first, count, s, x.z).z), f);
}
fn node_curve(first: i32, count: i32, straight: i32, lo: f32, hi: f32, f: f32, v: f32, out: ptr<function, f32>) {
    *out = mix(v, curve_at(first, count, straight != 0, (v - lo) / (hi - lo)).x, f);
}
fn node_camera(direction: ptr<function, vec3f>, z: ptr<function, f32>, dist: ptr<function, f32>) {
    let c = (u.viewmat * vec4f(sd.p, 1.0)).xyz;
    *z = abs(c.z);
    *dist = length(c);
    *direction = normalize(vec3f(c.xy, -c.z));
}

// --- Vectors.

fn euler(r: vec3f) -> mat3x3f {
    let c = cos(r);
    let s = sin(r);
    return mat3x3f(vec3f(c.y * c.z, c.y * s.z, -s.y), vec3f(s.x * s.y * c.z - c.x * s.z, s.x * s.y * s.z + c.x * c.z, s.x * c.y),
        vec3f(c.x * s.y * c.z + s.x * s.z, c.x * s.y * s.z - s.x * c.z, c.x * c.y));
}
fn node_mapping(kind: i32, v: vec3f, at: vec3f, rotation: vec3f, scale: vec3f, out: ptr<function, vec3f>) {
    let m = euler(rotation);
    switch kind {
        case 0: { *out = m * (v * scale) + at; }
        case 1: { *out = safe_div3(transpose(m) * (v - at), scale); }
        case 2: { *out = m * (v * scale); }
        default: { *out = normalize(m * safe_div3(v, scale)); }
    }
}
// A colour of a table that Blender reads as a texture: the first and last half texel stay the same.
fn node_spectrum(first: i32, count: i32, from_x: f32, to_x: f32, x: f32, color: ptr<function, vec3f>) {
    let at = (x - from_x) / (to_x - from_x) * f32(count) - 0.5;
    *color = table_at(first, count, at / f32(count - 1)).rgb;
}
// kind: 0 around an axis, 1 to 3 around X, Y or Z, 4 by angles.
fn node_vector_rotate(kind: i32, invert: f32, v: vec3f, center: vec3f, axis_in: vec3f, angle_in: f32, rotation: vec3f, out: ptr<function, vec3f>) {
    let p = v - center;
    if (kind == 4) {
        let m = euler(rotation);
        *out = select(m * p, transpose(m) * p, invert < 0.0) + center;
        return;
    }
    var axis = vec3f(f32(kind == 1), f32(kind == 2), f32(kind == 3));
    if (kind == 0) {
        if (length(axis_in) == 0.0) { *out = v; return; }
        axis = normalize(axis_in);
    }
    let angle = angle_in * invert;
    *out = p * cos(angle) + cross(axis, p) * sin(angle) + axis * dot(axis, p) * (1.0 - cos(angle)) + center;
}
// kind: 0 point, 1 vector, 2 normal. Spaces: 0 world, 1 object, 2 camera, whose Z is turned around.
fn node_vector_transform(kind: i32, from_space: i32, to_space: i32, v_in: vec3f, out: ptr<function, vec3f>) {
    var v = v_in;
    if (from_space != to_space) {
        let ob = objects[sd.object];
        let w = f32(kind == 0);
        if (from_space == 1) {
            if (kind == 2) { v = ob.normal0.xyz * v.x + ob.normal1.xyz * v.y + ob.normal2.xyz * v.z; } else { v = (ob.model * vec4f(v, w)).xyz; }
        } else if (from_space == 2) { v = (u.viewinv * vec4f(v.xy, -v.z, w)).xyz; }
        if (to_space == 1) {
            if (kind == 2) { v = vec3f(dot(ob.model[0].xyz, v), dot(ob.model[1].xyz, v), dot(ob.model[2].xyz, v)); }
            else {
                v -= ob.model[3].xyz * w;
                v = vec3f(dot(ob.normal0.xyz, v), dot(ob.normal1.xyz, v), dot(ob.normal2.xyz, v));
            }
        } else if (to_space == 2) { v = (u.viewmat * vec4f(v, w)).xyz * vec3f(1.0, 1.0, -1.0); }
    }
    *out = select(v, normalize_or(v, vec3f(0.0)), kind == 2);
}
// What asks for the colour: `u.ray`. Transparency and depth are not counted, as in Blender.
fn node_light_path(camera: ptr<function, f32>, shadow: ptr<function, f32>, diffuse: ptr<function, f32>, glossy: ptr<function, f32>, singular: ptr<function, f32>,
    reflection: ptr<function, f32>, transmission: ptr<function, f32>, volume: ptr<function, f32>, ray_length: ptr<function, f32>, depth: ptr<function, f32>,
    diffuse_depth: ptr<function, f32>, glossy_depth: ptr<function, f32>, transparent_depth: ptr<function, f32>, transmission_depth: ptr<function, f32>, portal_depth: ptr<function, f32>) {
    *camera = f32(sd.ray == 0);
    *shadow = f32(sd.ray == 1);
    *diffuse = f32(sd.ray == 2);
    *glossy = f32(sd.ray == 3);
    *singular = *glossy;
    *reflection = *glossy;
    *transmission = *glossy;
    *ray_length = distance(sd.p, u.viewinv[3].xyz);
}
fn world_to_object(p: vec3f) -> vec3f {
    let ob = objects[sd.object];
    let d = p - ob.model[3].xyz;
    return vec3f(dot(ob.normal0.xyz, d), dot(ob.normal1.xyz, d), dot(ob.normal2.xyz, d));
}
fn node_tex_coord(uv_in: vec3f, generated: ptr<function, vec3f>, normal: ptr<function, vec3f>, uv: ptr<function, vec3f>, object: ptr<function, vec3f>,
    camera: ptr<function, vec3f>, window: ptr<function, vec3f>, reflection: ptr<function, vec3f>) {
    let ob = objects[sd.object];
    *generated = sd.orco;
    *normal = normalize_or(vec3f(dot(ob.model[0].xyz, sd.n), dot(ob.model[1].xyz, sd.n), dot(ob.model[2].xyz, sd.n)), vec3f(0.0));
    *uv = uv_in;
    *object = world_to_object(sd.p);
    let c = (u.viewmat * vec4f(sd.p, 1.0)).xyz;
    *camera = vec3f(c.xy, -c.z);
    let w = u.winmat * vec4f(c, 1.0);
    *window = vec3f(w.xy / w.w * 0.5 + 0.5, 0.0);
    *reflection = -reflect(sd.v, sd.n);
}

// --- Hashes and noise.

fn rot(x: u32, k: u32) -> u32 { return (x << k) | (x >> (32u - k)); }
fn hash_final(a_in: u32, b_in: u32, c_in: u32) -> u32 {
    var a = a_in; var b = b_in; var c = c_in;
    c ^= b; c -= rot(b, 14u); a ^= c; a -= rot(c, 11u); b ^= a; b -= rot(a, 25u); c ^= b; c -= rot(b, 16u);
    a ^= c; a -= rot(c, 4u); b ^= a; b -= rot(a, 14u); c ^= b; c -= rot(b, 24u);
    return c;
}
// Of the first `n` numbers of k.
fn hash_of(k: vec4u, n: u32) -> u32 {
    let s = 0xdeadbeefu + (n << 2u) + 13u;
    if (n < 4u) { return hash_final(s + k.x, select(s, s + k.y, n > 1u), select(s, s + k.z, n > 2u)); }
    var a = s + k.x; var b = s + k.y; var c = s + k.z;
    a -= c; a ^= rot(c, 4u); c += b; b -= a; b ^= rot(a, 6u); a += c; c -= b; c ^= rot(b, 8u); b += a;
    a -= c; a ^= rot(c, 16u); c += b; b -= a; b ^= rot(a, 19u); a += c; c -= b; c ^= rot(b, 4u); b += a;
    return hash_final(a + k.w, b, c);
}
fn hash_unit(k: vec4f, n: u32) -> f32 { return f32(hash_of(bitcast<vec4u>(k), n)) / 4294967295.0; }
// The hashes over whole numbers, `hash_pcg2d_i` to `hash_pcg4d_i`.
fn pcg_two(k: vec2i) -> vec2i {
    var v = k * 1664525 + 1013904223;
    v.x += v.y * 1664525; v.y += v.x * 1664525;
    v = v ^ (v >> vec2u(16u));
    v.x += v.y * 1664525; v.y += v.x * 1664525;
    return v & vec2i(0x7fffffff);
}
fn pcg_three(k: vec3i) -> vec3i {
    var v = k * 1664525 + 1013904223;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    v = v ^ (v >> vec3u(16u));
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    return v & vec3i(0x7fffffff);
}
fn pcg_four(k: vec4i) -> vec4i {
    var v = k * 1664525 + 1013904223;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    v = v ^ (v >> vec4u(16u));
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    return v & vec4i(0x7fffffff);
}

// --- Voronoi: gpu_shader_material_voronoi and _fractal_voronoi, for one to four dimensions at once.
// What a pattern has fewer of stays zero.

const PCG_UNIT = 1.0 / 2147483647.0;
struct Vor { dims: i32, metric: i32, exponent: f32, random: f32, smoothness: f32 }
struct Cell { distance: f32, color: vec3f, at: vec4f }
fn vor_point(v: Vor, cell: vec4i, off: vec4i) -> vec4f {
    let k = cell + off;
    var h = vec4f(0.0);
    switch v.dims {
        case 1: { h.x = hash_unit(vec4f(f32(k.x), 0.0, 0.0, 0.0), 1u); }
        case 2: { h = vec4f(vec2f(pcg_two(k.xy)) * PCG_UNIT, 0.0, 0.0); }
        case 3: { h = vec4f(vec3f(pcg_three(k.xyz)) * PCG_UNIT, 0.0); }
        default: { h = vec4f(pcg_four(k)) * PCG_UNIT; }
    }
    return vec4f(off) + h * v.random;
}
fn vor_color(v: Vor, k: vec4i) -> vec3f {
    let x = f32(k.x);
    switch v.dims {
        case 1: { return vec3f(hash_unit(vec4f(x, 0.0, 0.0, 0.0), 1u), hash_unit(vec4f(x, 1.0, 0.0, 0.0), 2u), hash_unit(vec4f(x, 2.0, 0.0, 0.0), 2u)); }
        case 2: { return vec3f(pcg_three(vec3i(k.xy, 0))) * PCG_UNIT; }
        case 3: { return vec3f(pcg_three(k.xyz)) * PCG_UNIT; }
        default: { return vec3f(pcg_four(k).xyz) * PCG_UNIT; }
    }
}
fn vor_distance(v: Vor, d: vec4f) -> f32 {
    let a = abs(d);
    if (v.dims == 1) { return a.x; }
    switch v.metric {
        case 0: { return length(d); }
        case 1: { return a.x + a.y + a.z + a.w; }
        case 2: { return max(max(a.x, a.y), max(a.z, a.w)); }
        default: {
            let p = pow(a, vec4f(v.exponent)) * vec4f(1.0, 1.0, f32(v.dims > 2), f32(v.dims > 3));
            return pow(p.x + p.y + p.z + p.w, 1.0 / v.exponent);
        }
    }
}
// The steps from cell to cell: `side` to each side, along as many axes as there are.
fn vor_reach(v: Vor, side: i32) -> vec4i { return select(vec4i(0), vec4i(side), vec4i(1, 2, 3, 4) <= vec4i(v.dims)); }
fn vor_nearest(v: Vor, coord: vec4f, second: bool) -> Cell {
    let base = floor(coord);
    let local = coord - base;
    let cell = vec4i(base);
    let r = vor_reach(v, 1);
    var da = 3.4e38; var db = 3.4e38;
    var oa = vec4i(0); var ob = vec4i(0);
    var pa = vec4f(0.0); var pb = vec4f(0.0);
    for (var w = -r.w; w <= r.w; w++) { for (var z = -r.z; z <= r.z; z++) { for (var y = -r.y; y <= r.y; y++) { for (var x = -r.x; x <= r.x; x++) {
        let off = vec4i(x, y, z, w);
        let p = vor_point(v, cell, off);
        let d = vor_distance(v, p - local);
        if (d < da) { db = da; ob = oa; pb = pa; da = d; oa = off; pa = p; }
        else if (d < db) { db = d; ob = off; pb = p; }
    } } } }
    if (second) { return Cell(db, vor_color(v, cell + ob), pb + base); }
    return Cell(da, vor_color(v, cell + oa), pa + base);
}
fn vor_smooth(v: Vor, coord: vec4f) -> Cell {
    let base = floor(coord);
    let local = coord - base;
    let cell = vec4i(base);
    let r = vor_reach(v, 2);
    let used = vec4f(r) * 0.5;
    var c = Cell(0.0, vec3f(0.0), vec4f(0.0));
    var first = true;
    for (var w = -r.w; w <= r.w; w++) { for (var z = -r.z; z <= r.z; z++) { for (var y = -r.y; y <= r.y; y++) { for (var x = -r.x; x <= r.x; x++) {
        let off = vec4i(x, y, z, w);
        let p = vor_point(v, cell, off);
        let d = vor_distance(v, p - local);
        var h = 1.0;
        if (!first) { h = smoothstep(0.0, 1.0, 0.5 + 0.5 * (c.distance - d) / v.smoothness); }
        first = false;
        var less = v.smoothness * h * (1.0 - h);
        c.distance = mix(c.distance, d, h) - less;
        less /= 1.0 + 3.0 * v.smoothness;
        c.color = mix(c.color, vor_color(v, cell + off), h) - less;
        c.at = mix(c.at, p, h) - less * used;
    } } } }
    c.at += base;
    return c;
}
fn vor_edge(v: Vor, coord: vec4f) -> f32 {
    let base = floor(coord);
    let local = coord - base;
    let cell = vec4i(base);
    if (v.dims == 1) {
        let mid = vor_point(v, cell, vec4i(0)).x;
        let left = vor_point(v, cell, vec4i(-1, 0, 0, 0)).x;
        let right = vor_point(v, cell, vec4i(1, 0, 0, 0)).x;
        return min(abs((mid + left) * 0.5 - local.x), abs((mid + right) * 0.5 - local.x));
    }
    let r = vor_reach(v, 1);
    var near = 3.4e38;
    var closest = vec4f(0.0);
    for (var w = -r.w; w <= r.w; w++) { for (var z = -r.z; z <= r.z; z++) { for (var y = -r.y; y <= r.y; y++) { for (var x = -r.x; x <= r.x; x++) {
        let p = vor_point(v, cell, vec4i(x, y, z, w)) - local;
        let d = dot(p, p);
        if (d < near) { near = d; closest = p; }
    } } } }
    near = 3.4e38;
    for (var w = -r.w; w <= r.w; w++) { for (var z = -r.z; z <= r.z; z++) { for (var y = -r.y; y <= r.y; y++) { for (var x = -r.x; x <= r.x; x++) {
        let p = vor_point(v, cell, vec4i(x, y, z, w)) - local;
        let across = p - closest;
        if (dot(across, across) > 0.0001) { near = min(near, dot((closest + p) * 0.5, normalize(across))); }
    } } } }
    return near;
}
fn vor_radius(v: Vor, coord: vec4f) -> f32 {
    let base = floor(coord);
    let local = coord - base;
    let cell = vec4i(base);
    let r = vor_reach(v, 1);
    var near = 3.4e38;
    var closest = vec4f(0.0);
    var at = vec4i(0);
    for (var w = -r.w; w <= r.w; w++) { for (var z = -r.z; z <= r.z; z++) { for (var y = -r.y; y <= r.y; y++) { for (var x = -r.x; x <= r.x; x++) {
        let off = vec4i(x, y, z, w);
        let p = vor_point(v, cell, off);
        let d = distance(p, local);
        if (d < near) { near = d; closest = p; at = off; }
    } } } }
    near = 3.4e38;
    for (var w = -r.w; w <= r.w; w++) { for (var z = -r.z; z <= r.z; z++) { for (var y = -r.y; y <= r.y; y++) { for (var x = -r.x; x <= r.x; x++) {
        if (x == 0 && y == 0 && z == 0 && w == 0) { continue; }
        near = min(near, distance(closest, vor_point(v, cell, vec4i(x, y, z, w) + at)));
    } } } }
    return near * 0.5;
}
// feature: 0 F1, 1 F2, 2 smooth F1, 3 distance to the edge, 4 radius of a cell.
fn node_voronoi(dims: i32, feature: i32, metric: i32, normalized: i32, vector: vec3f, w_in: f32, scale_in: f32, detail_in: f32, roughness_in: f32, lacunarity: f32, smoothness: f32,
    exponent: f32, random: f32, distance_out: ptr<function, f32>, color: ptr<function, vec3f>, position: ptr<function, vec3f>, w_out: ptr<function, f32>, radius: ptr<function, f32>) {
    let v = Vor(dims, metric, exponent, saturate(random), clamp(smoothness * 0.5, 0.0, 0.5));
    let detail = clamp(detail_in, 0.0, 15.0);
    let roughness = saturate(roughness_in);
    var at = vec4f(vector, w_in) * scale_in;
    switch dims { case 1: { at = vec4f(at.w, 0.0, 0.0, 0.0); } case 2: { at = vec4f(at.xy, 0.0, 0.0); } case 3: { at.w = 0.0; } default: {} }
    if (feature == 4) { *radius = vor_radius(v, at); return; }
    let single = detail == 0.0 || roughness == 0.0;
    let half_way = 0.5 + 0.5 * v.random;
    var amplitude = 1.0;
    var scale = 1.0;
    let rest = detail - floor(detail);
    if (feature == 3) {
        var most = half_way;
        var out = 8.0;
        for (var i = 0; i <= i32(ceil(detail)); i++) {
            let d = vor_edge(v, at * scale);
            if (single) { out = d; break; }
            let next = mix(out, min(out, d / scale), amplitude);
            if (f32(i) <= detail) {
                most = mix(most, half_way / scale, amplitude);
                out = next;
                scale *= lacunarity;
                amplitude *= roughness;
            } else if (rest != 0.0) {
                most = mix(most, mix(most, half_way / scale, amplitude), rest);
                out = mix(out, min(out, next), rest);
            }
        }
        *distance_out = select(out, out / most, normalized != 0);
        return;
    }
    var far = vor_distance(v, half_way * vec4f(vec4i(1, 2, 3, 4) <= vec4i(dims)));
    if (feature == 1) { far *= 2.0; }
    var most = 0.0;
    var sum = Cell(0.0, vec3f(0.0), vec4f(0.0));
    for (var i = 0; i <= i32(ceil(detail)); i++) {
        var c: Cell;
        if (feature == 2 && v.smoothness != 0.0) { c = vor_smooth(v, at * scale); } else { c = vor_nearest(v, at * scale, feature == 1); }
        if (single) { most = 1.0; sum = c; break; }
        let place = mix(sum.at, c.at / scale, amplitude);
        if (f32(i) <= detail) {
            most += amplitude;
            sum = Cell(sum.distance + c.distance * amplitude, sum.color + c.color * amplitude, place);
            scale *= lacunarity;
            amplitude *= roughness;
        } else if (rest != 0.0) {
            most += amplitude * rest;
            sum = Cell(sum.distance + c.distance * amplitude * rest, sum.color + c.color * amplitude * rest, mix(sum.at, place, rest));
        }
    }
    if (normalized != 0) { sum.distance /= most * far; sum.color /= most; }
    sum.at = select(vec4f(0.0), sum.at / scale_in, scale_in != 0.0);
    *distance_out = sum.distance;
    *color = sum.color;
    if (dims == 1) { *w_out = sum.at.x; } else { *position = sum.at.xyz; *w_out = sum.at.w; }
}
fn node_white_noise(dims: i32, v: vec3f, w: f32, value: ptr<function, f32>, color: ptr<function, vec3f>) {
    switch dims {
        case 1: { *value = hash_unit(vec4f(w, 0.0, 0.0, 0.0), 1u); *color = vec3f(*value, hash_unit(vec4f(w, 1.0, 0.0, 0.0), 2u), hash_unit(vec4f(w, 2.0, 0.0, 0.0), 2u)); }
        case 2: { *value = hash_unit(vec4f(v.xy, 0.0, 0.0), 2u); *color = vec3f(*value, hash_unit(vec4f(v.xy, 1.0, 0.0), 3u), hash_unit(vec4f(v.xy, 2.0, 0.0), 3u)); }
        case 3: { *value = hash_unit(vec4f(v, 0.0), 3u); *color = vec3f(*value, hash_unit(vec4f(v, 1.0), 4u), hash_unit(vec4f(v, 2.0), 4u)); }
        default: { let k = vec4f(v, w); *value = hash_unit(k, 4u); *color = vec3f(*value, hash_unit(k.zxwy, 4u), hash_unit(k.wzyx, 4u)); }
    }
}

fn flip(v: f32, on: u32) -> f32 { return select(v, -v, on != 0u); }
fn grad(cell: vec4i, f: vec4f, n: u32) -> f32 {
    let hash = hash_of(bitcast<vec4u>(cell), n);
    if (n == 1u) { let h = hash & 15u; return flip(1.0 + f32(h & 7u), h & 8u) * f.x; }
    if (n == 2u) {
        let h = hash & 7u;
        return flip(select(f.y, f.x, h < 4u), h & 1u) + flip(2.0 * select(f.x, f.y, h < 4u), h & 2u);
    }
    if (n == 3u) {
        let h = hash & 15u;
        let v = select(select(f.z, f.x, h == 12u || h == 14u), f.y, h < 4u);
        return flip(select(f.y, f.x, h < 8u), h & 1u) + flip(v, h & 2u);
    }
    let h = hash & 31u;
    return flip(select(f.y, f.x, h < 24u), h & 1u) + flip(select(f.z, f.y, h < 16u), h & 2u) + flip(select(f.w, f.z, h < 8u), h & 4u);
}
// Perlin's noise in `n` dimensions, about -1 to 1.
fn snoise(p_in: vec4f, n: u32) -> f32 {
    let big = 0.5 * select(vec4f(0.0), vec4f(1.0), abs(p_in) >= vec4f(1000000.0));
    let p = p_in - trunc(p_in / 100000.0) * 100000.0 + big;
    let lo = floor(p);
    let f = p - lo;
    let cell = vec4i(lo);
    let k = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    var sum = 0.0;
    for (var i = 0u; i < (1u << n); i++) {
        let step = vec4u(i & 1u, (i >> 1u) & 1u, (i >> 2u) & 1u, (i >> 3u) & 1u);
        let w = select(1.0 - k, k, step == vec4u(1u));
        var weight = w.x;
        if (n > 1u) { weight *= w.y; }
        if (n > 2u) { weight *= w.z; }
        if (n > 3u) { weight *= w.w; }
        sum += weight * grad(cell + vec4i(step), f - vec4f(step), n);
    }
    switch n {
        case 1u: { return 0.25 * sum; }
        case 2u: { return 0.6616 * sum; }
        case 3u: { return 0.9820 * sum; }
        default: { return 0.8344 * sum; }
    }
}
fn fractal(kind: i32, co: vec4f, n: u32, detail: f32, rough: f32, lacunarity: f32, offset: f32, gain: f32, unit: bool) -> f32 {
    let whole = i32(detail);
    let rest = detail - floor(detail);
    var p = co;
    if (kind == 1) {
        var scale = 1.0; var amp = 1.0; var top = 0.0; var sum = 0.0;
        for (var i = 0; i <= whole; i++) { sum += snoise(scale * co, n) * amp; top += amp; amp *= rough; scale *= lacunarity; }
        if (rest != 0.0) {
            let more = sum + snoise(scale * co, n) * amp;
            if (unit) { return mix(0.5 * sum / top + 0.5, 0.5 * more / (top + amp) + 0.5, rest); }
            return mix(sum, more, rest);
        }
        return select(sum, 0.5 * sum / top + 0.5, unit);
    }
    if (kind == 0) {
        var value = 1.0; var pwr = 1.0;
        for (var i = 0; i <= whole; i++) { value *= pwr * snoise(p, n) + 1.0; pwr *= rough; p *= lacunarity; }
        if (rest != 0.0) { value *= rest * pwr * snoise(p, n) + 1.0; }
        return value;
    }
    if (kind == 4) {
        var pwr = rough; var value = offset + snoise(p, n);
        p *= lacunarity;
        for (var i = 1; i <= whole; i++) { value += (snoise(p, n) + offset) * pwr * value; pwr *= rough; p *= lacunarity; }
        if (rest != 0.0) { value += rest * ((snoise(p, n) + offset) * pwr * value); }
        return value;
    }
    if (kind == 2) {
        var pwr = 1.0; var value = 0.0; var weight = 1.0;
        for (var i = 0; weight > 0.001 && i <= whole; i++) {
            weight = min(weight, 1.0);
            let s = (snoise(p, n) + offset) * pwr;
            pwr *= rough;
            value += weight * s;
            weight *= gain * s;
            p *= lacunarity;
        }
        if (rest != 0.0 && weight > 0.001) { value += rest * min(weight, 1.0) * (snoise(p, n) + offset) * pwr; }
        return value;
    }
    // Ridged multifractal.
    var pwr = rough;
    var s = offset - abs(snoise(p, n));
    s *= s;
    var value = s;
    for (var i = 1; i <= whole; i++) {
        p *= lacunarity;
        let weight = saturate(s * gain);
        s = offset - abs(snoise(p, n));
        s *= s;
        s *= weight;
        value += s * pwr;
        pwr *= rough;
    }
    return value;
}
fn seed_offset(seed: f32, n: u32) -> vec4f {
    if (n == 1u) { return vec4f(100.0 + hash_unit(vec4f(seed, 0.0, 0.0, 0.0), 1u) * 100.0, 0.0, 0.0, 0.0); }
    var o: vec4f;
    for (var i = 0u; i < n; i++) { o[i] = 100.0 + hash_unit(vec4f(seed, f32(i), 0.0, 0.0), 2u) * 100.0; }
    return o;
}
// kind: 0 multifractal, 1 fBM, 2 hybrid, 3 ridged, 4 hetero terrain.
fn node_noise(kind: i32, dims: i32, unit: f32, colored: i32, v: vec3f, w: f32, scale: f32, detail_in: f32, rough_in: f32, lacunarity: f32, offset: f32, gain: f32, distortion: f32,
    value: ptr<function, f32>, color: ptr<function, vec3f>) {
    let n = u32(dims);
    var p = vec4f(v, w) * scale;
    if (n == 1u) { p = vec4f(w * scale, 0.0, 0.0, 0.0); } else if (n == 2u) { p = vec4f(p.xy, 0.0, 0.0); } else if (n == 3u) { p.w = 0.0; }
    let detail = clamp(detail_in, 0.0, 15.0);
    let rough = max(rough_in, 0.0);
    if (distortion != 0.0) {
        var d: vec4f;
        for (var i = 0u; i < n; i++) { d[i] = snoise(p + seed_offset(f32(i), n), n) * distortion; }
        p += d;
    }
    let u1 = unit != 0.0;
    *value = fractal(kind, p, n, detail, rough, lacunarity, offset, gain, u1);
    *color = vec3f(*value);
    if (colored != 0) {
        *color = vec3f(*value, fractal(kind, p + seed_offset(f32(n), n), n, detail, rough, lacunarity, offset, gain, u1),
            fractal(kind, p + seed_offset(f32(n) + 1.0, n), n, detail, rough, lacunarity, offset, gain, u1));
    }
}

// --- Patterns.

fn node_checker(v: vec3f, a: vec3f, b: vec3f, scale: f32, color: ptr<function, vec3f>, fac: ptr<function, f32>) {
    let k = vec3i(abs(floor((v * scale + 0.000001) * 0.999999))) & vec3i(1);
    let on = (k.x == k.y) == (k.z != 0);
    *color = select(b, a, on);
    *fac = select(0.0, 1.0, on);
}
fn node_gradient(kind: i32, v: vec3f, color: ptr<function, vec3f>, fac: ptr<function, f32>) {
    var f = 0.0;
    let r = max(0.999999 - length(v), 0.0);
    switch kind {
        case 0: { f = v.x; }
        case 1: { f = sq(max(v.x, 0.0)); }
        case 2: { let x = saturate(v.x); f = 3.0 * x * x - 2.0 * x * x * x; }
        case 3: { f = (v.x + v.y) * 0.5; }
        case 4: { f = atan2(v.y, v.x) / (PI * 2.0) + 0.5; }
        case 5: { f = r * r; }
        default: { f = r; }
    }
    *fac = saturate(f);
    *color = vec3f(*fac);
}
fn node_wave(rings: i32, axis: i32, profile: i32, v: vec3f, scale: f32, distortion: f32, detail: f32, detail_scale: f32, rough: f32, phase: f32,
    color: ptr<function, vec3f>, fac: ptr<function, f32>) {
    let p = (v * scale + 0.000001) * 0.999999;
    var n: f32;
    if (rings == 0) {
        if (axis == 3) { n = (p.x + p.y + p.z) * 10.0; } else { n = p[axis] * 20.0; }
    } else {
        var q = p;
        if (axis < 3) { q[axis] = 0.0; }
        n = length(q) * 20.0;
    }
    n += phase;
    if (distortion != 0.0) { n += distortion * (fractal(1, vec4f(p * detail_scale, 0.0), 3u, detail, rough, 2.0, 0.0, 0.0, true) * 2.0 - 1.0); }
    var f: f32;
    if (profile == 0) { f = 0.5 + 0.5 * sin(n - PI / 2.0); }
    else {
        n /= 2.0 * PI;
        if (profile == 1) { f = n - floor(n); } else { f = abs(n - floor(n + 0.5)) * 2.0; }
    }
    *fac = f;
    *color = vec3f(f);
}
fn node_magic(depth: i32, v: vec3f, scale: f32, distortion: f32, color: ptr<function, vec3f>, fac: ptr<function, f32>) {
    let q = v * scale;
    let p = q - floor(q / (2.0 * PI)) * 2.0 * PI;
    var x = sin((p.x + p.y + p.z) * 5.0);
    var y = cos((-p.x + p.y - p.z) * 5.0);
    var z = -cos((-p.x - p.y + p.z) * 5.0);
    let d = distortion;
    if (depth > 0) { x *= d; y *= d; z *= d; y = -cos(x - y + z) * d; }
    if (depth > 1) { x = cos(x - y - z) * d; }
    if (depth > 2) { z = sin(-x - y - z) * d; }
    if (depth > 3) { x = -cos(-x + y - z) * d; }
    if (depth > 4) { y = -sin(-x + y + z) * d; }
    if (depth > 5) { y = -cos(-x + y + z) * d; }
    if (depth > 6) { x = cos(x + y + z) * d; }
    if (depth > 7) { z = sin(x + y - z) * d; }
    if (depth > 8) { x = -cos(-x - y + z) * d; }
    if (depth > 9) { y = -sin(x - y + z) * d; }
    var c = vec3f(x, y, z);
    if (d != 0.0) { c /= d * 2.0; }
    *color = 0.5 - c;
    *fac = to_average(*color);
}
fn integer_noise(n_in: i32) -> f32 {
    var n = bitcast<u32>(n_in);
    n = (n + 1013u) & 0x7fffffffu;
    n = (n >> 13u) ^ n;
    let nn = (n * (n * n * 60493u + 19990303u) + 1376312589u) & 0x7fffffffu;
    return 0.5 * (f32(nn) / 1073741824.0);
}
fn node_brick(shift_every: i32, squash_every: i32, shift: f32, squash: f32, v: vec3f, a: vec3f, b: vec3f, mortar: vec3f, scale: f32, size: f32, soft: f32, bias: f32,
    width_in: f32, height: f32, color: ptr<function, vec3f>, fac: ptr<function, f32>) {
    let p = v * scale;
    let row = i32(floor(p.y / height));
    var width = width_in;
    var moved = 0.0;
    if (shift_every != 0 && squash_every != 0) {
        if (row % squash_every == 0) { width *= squash; }
        if (row % shift_every == 0) { moved = width * shift; }
    }
    let brick = i32(floor((p.x + moved) / width));
    let x = p.x + moved - width * f32(brick);
    let y = p.y - height * f32(row);
    let tint = saturate(integer_noise((row << 16u) + (brick & 0xffff)) + bias);
    let near = min(min(x, y), min(width - x, height - y));
    var f = 0.0;
    if (near < size) { f = 1.0; if (soft != 0.0) { f = smoothstep(0.0, soft, 1.0 - near / size); } }
    *color = mix(mix(a, b, tint), mortar, f);
    *fac = f;
}
