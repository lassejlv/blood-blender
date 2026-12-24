// SPDX-License-Identifier: GPL-3.0-or-later
//
// Enhanced subpixel morphological antialiasing (Jimenez and others, MIT licence), at the "high"
// preset, as Blender uses it while a view is moving: gpu_shader_smaa_lib.glsl and
// workbench_effect_smaa_frag.glsl. Coordinates start at the bottom left, as there.

struct Pass { a: vec4f }
@group(0) @binding(1) var<uniform> p: Pass; // how much of it shows, one over the weight of the samples
@group(0) @binding(8) var color_tx: texture_2d<f32>;
@group(0) @binding(9) var edges_tx: texture_2d<f32>;
@group(0) @binding(10) var area_tx: texture_2d<f32>;
@group(0) @binding(11) var search_tx: texture_2d<f32>;
@group(0) @binding(12) var smp: sampler;

const THRESHOLD = 0.1;
const STEPS = 16.0;
const STEPS_DIAG = 8.0;
const ROUNDING = 0.25;
const AREA_PIXEL = vec2f(1.0 / 160.0, 1.0 / 560.0);

@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return fullscreen(i); }

fn color(uv: vec2f) -> vec4f { return textureSampleLevel(color_tx, smp, vec2f(uv.x, 1.0 - uv.y), 0.0); }
fn edge(uv: vec2f) -> vec2f { return textureSampleLevel(edges_tx, smp, vec2f(uv.x, 1.0 - uv.y), 0.0).rg; }
fn edge_at(uv: vec2f, o: vec2f) -> vec2f { return edge(uv + o * view.size.zw); }
fn luma(uv: vec2f) -> f32 { return dot(color(uv), vec4f(1.0)); }

@fragment fn fs_edges(@builtin(position) frag: vec4f) -> @location(0) vec2f {
    let uv = px(frag) * view.size.zw;
    let m = view.size.zw;
    let l = luma(uv);
    let left = luma(uv - vec2f(m.x, 0.0));
    let top = luma(uv - vec2f(0.0, m.y));
    let d = abs(l - vec2f(left, top));
    var e = step(vec2f(THRESHOLD), d);
    if (e.x + e.y == 0.0) { discard; }
    let right = luma(uv + vec2f(m.x, 0.0));
    let bottom = luma(uv + vec2f(0.0, m.y));
    var most = max(d, abs(l - vec2f(right, bottom)));
    let left2 = luma(uv - vec2f(2.0 * m.x, 0.0));
    let top2 = luma(uv - vec2f(0.0, 2.0 * m.y));
    most = max(most, abs(vec2f(left, top) - vec2f(left2, top2)));
    e *= step(vec2f(max(most.x, most.y)), 2.0 * d);
    if (e.x + e.y == 0.0) { discard; }
    return e;
}

fn decode_diag2(e: vec2f) -> vec2f { return round(vec2f(e.x * abs(5.0 * e.x - 3.75), e.y)); }
fn decode_diag4(e: vec4f) -> vec4f { return round(vec4f(e.x * abs(5.0 * e.x - 3.75), e.y, e.z * abs(5.0 * e.z - 3.75), e.w)); }

struct Diag { found: vec2f, e: vec2f }
fn search_diag(uv: vec2f, dir: vec2f, second: bool) -> Diag {
    var at = uv;
    if (second) { at.x += 0.25 * view.size.z; }
    var steps = -1.0;
    var w = 1.0;
    var e = vec2f(0.0);
    while (steps < STEPS_DIAG - 1.0 && w > 0.9) {
        at += view.size.zw * dir;
        steps += 1.0;
        e = edge(at);
        if (second) { e = decode_diag2(e); }
        w = dot(e, vec2f(0.5));
    }
    return Diag(vec2f(steps, w), e);
}
fn area_diag(dist: vec2f, e: vec2f) -> vec2f {
    var uv = AREA_PIXEL * (20.0 * e + dist) + 0.5 * AREA_PIXEL;
    uv.x += 0.5;
    return textureSampleLevel(area_tx, smp, uv, 0.0).rg;
}
fn diag_weights(uv: vec2f, e: vec2f) -> vec2f {
    var weights = vec2f(0.0);
    var d = vec4f(0.0);
    if (e.x > 0.0) {
        let s = search_diag(uv, vec2f(-1.0, 1.0), false);
        d.x = s.found.x + f32(s.e.y > 0.9);
        d.z = s.found.y;
    }
    let s2 = search_diag(uv, vec2f(1.0, -1.0), false);
    d.y = s2.found.x;
    d.w = s2.found.y;
    if (d.x + d.y > 2.0) {
        let at = vec4f(-d.x + 0.25, d.x, d.y, -d.y - 0.25) * view.size.zwzw + uv.xyxy;
        let c0 = decode_diag4(vec4f(edge_at(at.xy, vec2f(-1.0, 0.0)), edge_at(at.zw, vec2f(1.0, 0.0))));
        let c = c0.yxwz;
        let cc = select(2.0 * c.xz + c.yw, vec2f(0.0), d.zw >= vec2f(0.9));
        weights += area_diag(d.xy, cc);
    }
    let s3 = search_diag(uv, vec2f(-1.0, -1.0), true);
    d.x = s3.found.x;
    d.z = s3.found.y;
    d.y = 0.0;
    d.w = 0.0;
    if (edge_at(uv, vec2f(1.0, 0.0)).x > 0.0) {
        let s4 = search_diag(uv, vec2f(1.0, 1.0), true);
        d.y = s4.found.x + f32(s4.e.y > 0.9);
        d.w = s4.found.y;
    }
    if (d.x + d.y > 2.0) {
        let at = vec4f(-d.x, -d.x, d.y, d.y) * view.size.zwzw + uv.xyxy;
        let c = vec4f(edge_at(at.xy, vec2f(-1.0, 0.0)).y, edge_at(at.xy, vec2f(0.0, -1.0)).x, edge_at(at.zw, vec2f(1.0, 0.0)).yx);
        let cc = select(2.0 * c.xz + c.yw, vec2f(0.0), d.zw >= vec2f(0.9));
        weights += area_diag(d.xy, cc).yx;
    }
    return weights;
}

fn search_length(e: vec2f, offset: f32) -> f32 {
    let scale = (vec2f(66.0, 33.0) * vec2f(0.5, -1.0) + vec2f(-1.0, 1.0)) / vec2f(64.0, 16.0);
    let bias = (vec2f(66.0, 33.0) * vec2f(offset, 1.0) + vec2f(0.5, -0.5)) / vec2f(64.0, 16.0);
    return textureSampleLevel(search_tx, smp, scale * e + bias, 0.0).r;
}
// Along a line until it ends or is crossed: `axis` is the way, `sign` which side.
fn search(start: vec2f, end: f32, along_x: bool, sign: f32) -> f32 {
    var at = start;
    var e = select(vec2f(1.0, 0.0), vec2f(0.0, 1.0), along_x);
    let move_by = select(vec2f(0.0, 2.0), vec2f(2.0, 0.0), along_x) * view.size.zw * sign;
    loop {
        let here = select(at.y, at.x, along_x);
        let on = select(e.x, e.y, along_x);
        let crossed = select(e.y, e.x, along_x);
        if (!((end - here) * sign > 0.0 && on > 0.8281 && crossed == 0.0)) { break; }
        e = edge(at);
        at += move_by;
    }
    let offset = -(255.0 / 127.0) * search_length(select(e.yx, e, along_x), select(0.5, 0.0, sign < 0.0)) + 3.25;
    return select(at.y, at.x, along_x) - sign * offset * select(view.size.w, view.size.z, along_x);
}
fn area(dist: vec2f, e1: f32, e2: f32) -> vec2f {
    return textureSampleLevel(area_tx, smp, AREA_PIXEL * (16.0 * round(4.0 * vec2f(e1, e2)) + dist) + 0.5 * AREA_PIXEL, 0.0).rg;
}
fn corner_rounding(d: vec2f) -> vec2f {
    let side = step(d.xy, d.yx);
    return (1.0 - ROUNDING) * side / (side.x + side.y);
}

@fragment fn fs_weights(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let pixel = px(frag);
    let m = view.size.zw;
    let uv = pixel * m;
    let o0 = m.xyxy * vec4f(-0.25, -0.125, 1.25, -0.125) + uv.xyxy;
    let o1 = m.xyxy * vec4f(-0.125, -0.25, -0.125, 1.25) + uv.xyxy;
    let o2 = m.xxyy * vec4f(-2.0, 2.0, -2.0, 2.0) * STEPS + vec4f(o0.xz, o1.yw);
    var weights = vec4f(0.0);
    var e = edge(uv);
    if (e.y > 0.0) {
        let diag = diag_weights(uv, e);
        weights = vec4f(diag, 0.0, 0.0);
        if (diag.x == -diag.y) {
            let left = search(o0.xy, o2.x, true, -1.0);
            let e1 = edge(vec2f(left, o1.y)).x;
            let right = search(o0.zw, o2.y, true, 1.0);
            let d = abs(round(view.size.xx * vec2f(left, right) - pixel.xx));
            let e2 = edge_at(vec2f(right, o1.y), vec2f(1.0, 0.0)).x;
            let r = corner_rounding(d);
            let a = vec2f(left, uv.y);
            let b = vec2f(right, uv.y);
            let f = vec2f(1.0 - r.x * edge_at(a, vec2f(0.0, 1.0)).x - r.y * edge_at(b, vec2f(1.0, 1.0)).x,
                1.0 - r.x * edge_at(a, vec2f(0.0, -2.0)).x - r.y * edge_at(b, vec2f(1.0, -2.0)).x);
            weights = vec4f(area(sqrt(d), e1, e2) * saturate(f), 0.0, 0.0);
        } else { e.x = 0.0; }
    }
    if (e.x > 0.0) {
        let up = search(o1.xy, o2.z, false, -1.0);
        let e1 = edge(vec2f(o0.x, up)).y;
        let down = search(o1.zw, o2.w, false, 1.0);
        let d = abs(round(view.size.yy * vec2f(up, down) - pixel.yy));
        let e2 = edge_at(vec2f(o0.x, down), vec2f(0.0, 1.0)).y;
        let r = corner_rounding(d);
        let a = vec2f(uv.x, up);
        let b = vec2f(uv.x, down);
        let f = vec2f(1.0 - r.x * edge_at(a, vec2f(1.0, 0.0)).y - r.y * edge_at(b, vec2f(1.0, 1.0)).y,
            1.0 - r.x * edge_at(a, vec2f(-2.0, 0.0)).y - r.y * edge_at(b, vec2f(-2.0, 1.0)).y);
        weights = vec4f(weights.xy, area(sqrt(d), e1, e2) * saturate(f));
    }
    return weights;
}

@group(0) @binding(10) var weight_tx: texture_2d<f32>;
fn weight(uv: vec2f) -> vec4f { return textureSampleLevel(weight_tx, smp, vec2f(uv.x, 1.0 - uv.y), 0.0); }
@fragment fn fs_resolve(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let m = view.size.zw;
    let uv = px(frag) * m;
    let here = weight(uv);
    let a = vec4f(weight(uv + vec2f(m.x, 0.0)).a, weight(uv + vec2f(0.0, m.y)).g, here.z, here.x);
    var smooth_color: vec4f;
    if (dot(a, vec4f(1.0)) < 1e-5) { smooth_color = color(uv); }
    else {
        let across = max(a.x, a.z) > max(a.y, a.w);
        let ofs = select(vec4f(0.0, a.y, 0.0, a.w), vec4f(a.x, 0.0, a.z, 0.0), across);
        var w = select(a.yw, a.xz, across);
        w /= w.x + w.y;
        let at = ofs * vec4f(m, -m) + uv.xyxy;
        smooth_color = w.x * color(at.xy) + w.y * color(at.zw);
    }
    let c = mix(color(uv), smooth_color, p.a.x) * p.a.y;
    return vec4f(exp2(c.rgb) - 1.0, select(c.a, 1.0, c.a > 0.999));
}
