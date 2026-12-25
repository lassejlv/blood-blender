// SPDX-License-Identifier: GPL-3.0-or-later
//
// What happens to whole pictures: samples added up (workbench_fx_taa.bsl.hh), the antialiasing of
// lines (overlay_antialiasing.bsl.hh), the background (overlay_background_frag.glsl), the outline of
// selected objects (overlay_outline_detect_frag.glsl), and the last step to sRGB bytes
// (gpu_shader_display_transform_frag.glsl).

struct Pass { a: vec4f, b: vec4f, c: vec4f, d: vec4f }
@group(0) @binding(1) var<uniform> p: Pass;
@group(0) @binding(8) var color_tx: texture_2d<f32>;
@group(0) @binding(9) var depth_tx: texture_depth_2d;
@group(0) @binding(10) var line_tx: texture_2d<f32>;
@group(0) @binding(11) var overlay_tx: texture_2d<f32>;
@group(0) @binding(13) var id_tx: texture_2d<u32>;
@group(0) @binding(14) var id_depth_tx: texture_depth_2d;

@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return fullscreen(i); }

fn held(t: vec2i) -> vec2i { return clamp(t, vec2i(0), vec2i(view.size.xy) - 1); }

// p.a, p.b, p.c.x: the weights of the nine texels around, x first, y up.
@fragment fn fs_accumulate(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    var w = array<f32, 9>(p.a.x, p.a.y, p.a.z, p.a.w, p.b.x, p.b.y, p.b.z, p.b.w, p.c.x);
    var sum = vec4f(0.0);
    for (var x = -1; x <= 1; x++) {
        for (var y = -1; y <= 1; y++) {
            let c = clamp(textureLoad(color_tx, held(vec2i(frag.xy) + vec2i(x, -y)), 0), vec4f(0.0), vec4f(1e10));
            sum += vec4f(log2(c.rgb + 1.0), c.a) * w[(x + 1) * 3 + y + 1];
        }
    }
    return sum;
}
// p.a.x: all the weights together.
@fragment fn fs_average(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let c = textureLoad(color_tx, vec2i(frag.xy), 0) / p.a.x;
    return vec4f(exp2(c.rgb) - 1.0, select(c.a, 1.0, c.a > 0.999));
}

// Depth of what is in front of everything, where there is some: first as it is, for the light, then 0,
// which keeps the other overlays off it (workbench_depth.bsl.hh).
@fragment fn fs_merge_depth(@builtin(position) frag: vec4f) -> @builtin(frag_depth) f32 {
    let d = textureLoad(depth_tx, vec2i(frag.xy), 0);
    if (d == 1.0) { discard; }
    return select(d, 0.0, p.a.x != 0.0);
}
// Overlays behind what is seen through, by how opaque that is (overlay_xray_fade.bsl.hh). depth_tx is
// the scene, id_depth_tx the overlays; the same for what is in front.
@group(0) @binding(3) var front_tx: texture_depth_2d;
@group(0) @binding(4) var front_overlay_tx: texture_depth_2d;
@fragment fn fs_xray_fade(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let t = vec2i(frag.xy);
    let front = textureLoad(front_tx, t, 0);
    let front_overlay = textureLoad(front_overlay_tx, t, 0);
    var hidden = front < front_overlay;
    if (front_overlay == 1.0) { hidden = select(textureLoad(depth_tx, t, 0), 0.0, front != 1.0) < textureLoad(id_depth_tx, t, 0); }
    if (!hidden) { discard; }
    return vec4f(p.a.x);
}

struct Line { dir: vec2f, dist: f32, raw: f32 }
struct Texel { color: vec4f, depth: f32, line: Line }

fn valid(l: Line) -> bool { return l.raw != 0.0 && l.raw != 1.0; }
fn coverage(l: Line, kernel: f32) -> f32 {
    if (view.clipd.z != 0.0) { return 1.0 - smoothstep(LINE_SMOOTH_START, LINE_SMOOTH_END, abs(l.dist) - kernel); }
    return step(-0.5, kernel - abs(l.dist));
}
fn fetch(t: vec2i, o: vec2i) -> Texel {
    let at = held(t + vec2i(o.x, -o.y));
    let d = textureLoad(line_tx, at, 0).rg;
    let raw = select(d.y, 0.0, d.y == 1.0);
    let sin_theta = (d.x - 0.5) * 2.0;
    var l = Line(normalize(vec2f(sin_theta, sqrt(max(1.0 - sin_theta * sin_theta, 0.0)))), (d.y - 0.5) * 2.5, raw);
    if (any(o != vec2i(0))) {
        if (!valid(l) || (o.x != 0) != (abs(l.dir.x) > abs(l.dir.y))) { l.dist = 1e10; }
        else { l.dist += dot(vec2f(o), -l.dir); }
    }
    return Texel(textureLoad(color_tx, at, 0), textureLoad(depth_tx, at, 0), l);
}
fn neighbor(target_in: Texel, n: Texel, kernel: f32) -> Texel {
    var t = target_in;
    if (!valid(n.line)) { return t; }
    let c = coverage(n.line, kernel);
    if (c == 0.0) { return t; }
    let color = n.color * c;
    let behind = t.depth < n.depth;
    let over = select(color, t.color, behind);
    let under = select(t.color, color, behind);
    t.color = over + under * (1.0 - over.a);
    if (!behind) { t.depth = n.depth; }
    return t;
}
// Overlays with their lines smoothed, premultiplied.
fn antialiased(t: vec2i) -> vec4f {
    var center = fetch(t, vec2i(0));
    if (view.clipd.z == 0.0 && center.line.dist <= 1.0) { return center.color; }
    let n0 = fetch(t, vec2i(1, 0));
    let n1 = fetch(t, vec2i(-1, 0));
    let n2 = fetch(t, vec2i(0, 1));
    let n3 = fetch(t, vec2i(0, -1));
    let had_alpha = center.color.a < 1.0;
    let kernel = view.misc.z * 0.5 - 0.5;
    if (valid(center.line)) { center.color *= coverage(center.line, kernel); }
    let was_line = valid(center.line);
    center = neighbor(center, n0, kernel);
    center = neighbor(center, n1, kernel);
    center = neighbor(center, n2, kernel);
    center = neighbor(center, n3, kernel);
    if (!had_alpha && was_line && kernel < 0.45) {
        let raw = vec4f(n0.line.raw, n1.line.raw, n2.line.raw, n3.line.raw);
        let blend = clamp(dot(vec4f(0.25), step(vec4f(1e-2), raw)) * 2.0 - 1.0, 0.0, 1.0);
        center.color = mix(center.color, center.color / center.color.a, blend);
    }
    return center.color;
}

fn dither(frag: vec2f) -> f32 {
    var m = array<f32, 16>(0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
    let c = vec2u(frag) % 4u;
    return ((m[c.x * 4u + c.y] + 0.5) / 16.0 - 0.5) / 255.0;
}

// The overlays in front of the background. color_tx holds the overlays, overlay_tx the render.
// p.a: background colour to use instead of the theme's, by its alpha. p.b.x: 0 one colour,
// 1 gradient, 3 radial.
@fragment fn fs_output(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let t = vec2i(frag.xy);
    let uv = px(frag) * view.size.zw;
    var bg = view.theme[BACKGROUND].rgb;
    if (p.b.x != 0.0) {
        let high = pow(bg, vec3f(1.0 / 2.2));
        let low = pow(view.theme[BACKGROUND_GRAD].rgb, vec3f(1.0 / 2.2));
        if (p.b.x == 1.0) { bg = mix(low, high, uv.y); } else { bg = mix(high, low, length(uv - 0.5) * sqrt(2.0)); }
        bg = pow(bg, vec3f(2.2)) + dither(px(frag));
    }
    bg = mix(bg, p.a.rgb, p.a.a);
    let alpha = textureLoad(overlay_tx, t, 0).a;
    var out = vec4f(bg, 1.0) * (1.0 - alpha);
    if (p.b.y != 0.0) { out = vec4f(0.0); } // see-through film
    if (p.b.z == 0.0) { return out; }
    let o = antialiased(t);
    return o + out * (1.0 - o.a);
}

fn srgb(c: vec3f) -> vec3f { return select(1.055 * pow(max(c, vec3f(0.0)), vec3f(1.0 / 2.4)) - 0.055, c * 12.92, c <= vec3f(0.0031308)); }

// To the bytes a window shows. color_tx is the render, overlay_tx what goes over it.
@fragment fn fs_display(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let t = vec2i(frag.xy);
    let r = textureLoad(color_tx, t, 0);
    let o = textureLoad(overlay_tx, t, 0);
    var c = r.rgb;
    if (r.a > 0.0 && r.a < 1.0) { c /= r.a; }
    if (p.b.x == 0.0) { c = srgb(c); } else { c = r.rgb; } // another engine's picture is as it is shown
    c = pow(clamp(c, vec3f(0.0), vec3f(1.0)), vec3f(2.2));
    if (p.b.y != 0.0) { c *= r.a; }
    let mixed = c * (1.0 - o.a) + o.rgb;
    let a = select(1.0, r.a * (1.0 - o.a) + o.a, p.b.y != 0.0);
    var rgb = pow(max(mixed / max(a, 1e-6), vec3f(0.0)), vec3f(1.0 / 2.2));
    if (p.b.z > 0.0) {
        let d = (frag.xy - p.c.xy) * vec2f(p.b.w, 1.0);
        let point = p.c.xy + vec2f(d.x * p.c.z - d.y * p.c.w, d.x * p.c.w + d.y * p.c.z);
        if (any(point < p.a.xy) || any(point > p.a.zw)) { rgb *= pow(1.0 - p.b.z, 1.0 / 2.2); }
    }
    return vec4f(rgb, a);
}

// The outline of what is selected.
fn id_at(t: vec2f) -> u32 { return textureLoad(id_tx, held(vec2i(i32(floor(t.x)), i32(floor(view.size.y - t.y)))), 0).r; }
// textureGather's order: top left, top right, bottom right, bottom left of the point.
fn gather(c: vec2f, id: u32) -> vec4<bool> {
    let q = vec4u(id_at(c + vec2f(-0.5, 0.5)), id_at(c + vec2f(0.5, 0.5)), id_at(c + vec2f(0.5, -0.5)), id_at(c + vec2f(-0.5, -0.5)));
    return q != vec4u(id);
}
fn r90(v: vec2f) -> vec2f { return vec2f(v.y, -v.x); }
fn r270(v: vec2f) -> vec2f { return vec2f(-v.y, v.x); }

struct Ends { start: vec2f, end: vec2f }
fn line_offset(edges: vec2<bool>, ofs: vec2f, pt: vec2f) -> vec3f {
    if (all(edges)) { return vec3f(pt.x, pt.y - ofs.y, 0.0); }
    if (!edges.x) { return vec3f(pt.x, pt.y + ofs.y, 0.0); }
    return vec3f(pt.x + ofs.x, pt.y, 1.0);
}
const PROXIMITY = -0.35;
fn straight(e1: vec4<bool>, e2: vec4<bool>) -> Ends {
    var end = vec3f(1.5, 0.5 + PROXIMITY, 0.0);
    var start = vec3f(-end.x, end.y, 0.0);
    end = line_offset(e1.xw, vec2f(1.0, 0.5), end.xy);
    if (end.z != 0.0) { end = line_offset(e1.yz, vec2f(1.0, 0.5), end.xy); }
    start = line_offset(e2.yz, vec2f(-1.0, 0.5), start.xy);
    if (start.z != 0.0) { start = line_offset(e2.xw, vec2f(-1.0, 0.5), start.xy); }
    return Ends(start.xy, end.xy);
}
fn diag_offset(e: vec4<bool>) -> vec2f {
    if (all(e.wz)) { return vec2f(2.5, 0.5); }
    if (!e.x && !e.w) { return vec2f(0.5, 2.5); }
    if (e.w) { return vec2f(2.5, 0.5); }
    return vec2f(0.5, 2.5);
}
fn diagonal(e1: vec4<bool>, e2_in: vec4<bool>) -> Ends {
    let e2 = (!e2_in).zwxy;
    var end = diag_offset(e1) + diag_offset(e2);
    var start = -vec2f(PROXIMITY, 0.0);
    if (end.x == end.y) { start = vec2f(-1.0, 1.0) * PROXIMITY * 0.4; }
    else if (end.x > end.y) { start = vec2f(0.0, PROXIMITY); }
    return Ends(start, end + start);
}
struct Outlined { @location(0) color: vec4f, @location(1) line: vec4f }
// p.a.x how much of a hidden outline shows, p.a.y thick, p.a.z xray wires.
@fragment fn fs_outline(@builtin(position) frag: vec4f) -> Outlined {
    let c = px(frag);
    let id = id_at(c);
    var ref_id = id;
    var at = c;
    var edge = vec4<bool>(false);
    let sides = array<vec2f, 4>(vec2f(1.0, 0.0), vec2f(-1.0, 0.0), vec2f(0.0, 1.0), vec2f(0.0, -1.0));
    for (var reach = 1.0; reach <= 1.0 + p.a.y; reach += 1.0) {
        for (var k = 0u; k < 4u; k++) {
            let q = c + sides[k] * reach;
            let other = id_at(q);
            if (ref_id == 0u) { ref_id = other; at = q; }
            edge[k] = other != id;
        }
        if (any(edge)) { break; }
    }
    if (p.a.z != 0.0) { edge.y = false; edge.w = false; }
    if (!any(edge) || all(edge)) { discard; }
    var out: Outlined;
    let which = ref_id >> 14u;
    out.color = view.theme[TRANSFORM];
    if (ref_id == 0u) { out.color = vec4f(0.0); }
    else if (which == 1u) { out.color = view.theme[SELECT]; }
    else if (which == 3u) { out.color = view.theme[ACTIVE]; }
    let t = held(vec2i(i32(floor(at.x)), i32(floor(view.size.y - at.y))));
    let hidden = textureLoad(id_depth_tx, t, 0) > textureLoad(depth_tx, t, 0) + 3.0 / 8388608.0;
    out.color *= select(1.0, p.a.x, hidden) * (254.0 / 255.0);
    out.line = LINE_NONE;
    if (view.clipd.z == 0.0) { return out; }
    var l = Ends(vec2f(0.0), vec2f(0.0));
    let e = u32(edge.x) | u32(edge.y) << 1u | u32(edge.z) << 2u | u32(edge.w) << 3u;
    switch (e) {
        case 4u: { l = straight(gather(c + vec2f(2.5, 0.5), id), gather(c + vec2f(-2.5, 0.5), id)); }
        case 8u: {
            l = straight(gather(c + vec2f(-2.5, -0.5), id).zwxy, gather(c + vec2f(2.5, -0.5), id).zwxy);
            l = Ends(-l.start, -l.end);
        }
        case 1u: {
            l = straight(gather(c + vec2f(0.5, 2.5), id).yzwx, gather(c + vec2f(0.5, -2.5), id).yzwx);
            l = Ends(r90(l.start), r90(l.end));
        }
        case 2u: {
            l = straight(gather(c + vec2f(-0.5, 2.5), id).wxyz, gather(c + vec2f(-0.5, -2.5), id).wxyz);
            l = Ends(r270(l.start), r270(l.end));
        }
        case 6u: { l = diagonal(gather(c + vec2f(1.5, 1.5), id), gather(c - vec2f(1.5, 1.5), id)); }
        case 9u: {
            l = diagonal(gather(c - vec2f(1.5, 1.5), id).zwxy, gather(c + vec2f(1.5, 1.5), id).zwxy);
            l = Ends(-l.start, -l.end);
        }
        case 5u: {
            l = diagonal(gather(c + vec2f(1.5, -1.5), id).yzwx, gather(c - vec2f(1.5, -1.5), id).yzwx);
            l = Ends(r90(l.start), r90(l.end));
        }
        case 10u: {
            l = diagonal(gather(c - vec2f(1.5, -1.5), id).wxyz, gather(c + vec2f(1.5, -1.5), id).wxyz);
            l = Ends(r270(l.start), r270(l.end));
        }
        case 14u, 13u: { l = Ends(vec2f(-0.5, 0.0), vec2f(0.5, 0.0)); }
        case 11u, 7u: { l = Ends(vec2f(0.0, -0.5), vec2f(0.0, 0.5)); }
        default: {}
    }
    out.line = pack_line(vec2f(0.0), l.start, l.end);
    return out;
}
