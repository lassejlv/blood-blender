// SPDX-License-Identifier: GPL-3.0-or-later
//
// Strokes of Grease Pencil: gpencil_frag.glsl and draw_grease_pencil_lib.glsl. Their corners come in pixels, ready made by
// pkg/grease_pencil. A layer is drawn into a picture of its own, where a stroke does not cover itself, and that is laid over
// the scene.

struct Pass { a: vec4f, b: vec4f, c: vec4f, d: vec4f }
@group(0) @binding(1) var<uniform> p: Pass;
@group(0) @binding(7) var<storage, read> marks: array<vec4f>;
@group(0) @binding(8) var color_tx: texture_2d<f32>;
@group(0) @binding(9) var depth_tx: texture_depth_2d;
@group(0) @binding(10) var mask_tx: texture_2d<f32>;

// Fifteen a shape: four corners of a place with its depth and one over its distance, a colour times its alpha, and thickness,
// hardness and where in the dot; then the middle of the segment, those beside it, and its kind, its corners and its order.
struct Ink {
    @builtin(position) pos: vec4f,
    @location(0) color: vec4f,
    @location(1) @interpolate(linear) line: vec2f,
    @location(2) uv: vec2f,
    @location(3) @interpolate(flat) ends: vec4f,
    @location(4) @interpolate(flat) beside: vec4f,
    @location(5) @interpolate(flat) kind: vec4f,
}
@vertex fn vs_ink(@builtin(vertex_index) i: u32) -> Ink {
    let at = i / 6u * 15u;
    let corner = array<u32, 6>(0u, 1u, 2u, 2u, 1u, 3u)[i % 6u];
    let q = marks[at + corner * 3u];
    let line = marks[at + corner * 3u + 2u];
    let w = 1.0 / q.w;
    var pos = vec4f((q.xy * view.size.zw * 2.0 - 1.0) * w, q.z * w, w);
    if (q.w <= 0.0) { pos = no_vertex(); }
    return Ink(pos, marks[at + corner * 3u + 1u], line.xy, line.zw, marks[at + 12u], marks[at + 13u], marks[at + 14u]);
}

fn across(a: vec2f) -> vec2f { return vec2f(-a.y, a.x); }
fn unit(a: vec2f) -> vec2f { let l = length(a); return select(vec2f(0.0), a / l, l > 1e-20); }
fn cut(pos: vec2f, n0: vec2f, n1: vec2f) -> f32 {
    let t = across(n0 - n1);
    let d = dot(pos, t) / dot(n1, t);
    return d * d;
}
// How far from the middle of a segment, in pixels, with the shapes its corners have.
fn from_segment(at: vec2f, s: Ink) -> f32 {
    let a = s.ends.xy; let b = s.ends.zw; let p0 = s.beside.xy; let p3 = s.beside.zw;
    let start = dot(p0 - a, p0 - a) < 1e-6;
    let end = dot(b - p3, b - p3) < 1e-6;
    let pos1 = at - a;
    let line1 = b - a;
    let t1 = dot(pos1, line1) / dot(line1, line1);
    let near = pos1 - clamp(t1, 0.0, 1.0) * line1;
    var d = dot(near, near);
    if ((s.kind.y == -2.0 && s.kind.z == -2.0) || (start && end)) { return sqrt(d); }
    let straight = pos1 - t1 * line1;
    let n1 = unit(across(line1));
    let line0 = a - p0;
    if (t1 <= 0.0 && !start && s.kind.y != -2.0 && dot(pos1, line0) >= 0.0) {
        d = select(dot(straight, straight), cut(pos1, unit(across(line0)), n1), s.kind.y == -1.0);
    }
    let pos2 = at - b;
    let line2 = p3 - b;
    if (t1 >= 1.0 && !end && s.kind.z != -2.0 && dot(pos2, line2) <= 0.0) {
        d = select(dot(straight, straight), cut(pos2, unit(across(line2)), n1), s.kind.z == -1.0);
    }
    return sqrt(d);
}

struct Drawn { @location(0) color: vec4f, @builtin(frag_depth) depth: f32 }
// p.a.x: 1 when strokes hide each other by depth. p.a.y: 1 when the scene does not hide them.
@fragment fn fs_ink(v: Ink) -> Drawn {
    let half_width = v.line.x * 0.5;
    var distance = 0.0;
    if (v.kind.x == 1.0) { distance = from_segment(px(v.pos), v); }
    else if (v.kind.x == 2.0) { distance = length(v.uv) * half_width; }
    else if (v.kind.x == 3.0) { distance = max(abs(v.uv.x), abs(v.uv.y)) * half_width; }
    var cover = 1.0;
    if (v.kind.x != 0.0) {
        if (v.line.y > 0.999) { cover = clamp(half_width - distance + 0.5, 0.0, 1.0); }
        else { cover = smoothstep(0.0, 1.0, pow(clamp(1.0 - distance / half_width, 0.0, 1.0), 10.0 * (1.0 - v.line.y))); }
        cover *= smoothstep(0.0, 1.0, v.line.x);
    }
    let color = v.color * cover;
    if (color.a < 0.001) { discard; }
    if (p.a.y == 0.0 && v.pos.z > textureLoad(depth_tx, vec2i(v.pos.xy), 0)) { discard; }
    // Later strokes are nearer.
    return Drawn(color, select(1.0 - v.kind.w * 2e-7, v.pos.z, p.a.x == 1.0));
}

@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return fullscreen(i); }

// A mask from the layers that make it: p.a.x turns it around.
@fragment fn fs_mask(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let a = textureLoad(color_tx, vec2i(frag.xy), 0).a;
    return vec4f(select(a, 1.0 - a, p.a.x == 1.0));
}

// gpencil_layer_blend_frag.glsl. p.a: opacity, blend mode, 1 with a mask, and 1 for the second pass of a hard light.
@fragment fn fs_layer(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let t = vec2i(frag.xy);
    let c = textureLoad(color_tx, t, 0);
    let o = p.a.x * select(1.0, textureLoad(mask_tx, t, 0).r, p.a.z == 1.0);
    let a = c.a * o;
    if (a == 0.0) { discard; }
    switch (u32(p.a.y)) {
        case 1u: {
            let m = mix(vec3f(0.5), c.rgb, a);
            if (p.a.w == 1.0) { return vec4f(select(vec3f(0.0), 2.0 * m - 1.0, m <= vec3f(0.5)), 0.0); }
            return vec4f(select(2.0 * m, 2.0 - 2.0 * m, m <= vec3f(0.5)), 1.0);
        }
        case 2u: { return vec4f(c.rgb * a, 0.0); }
        case 3u: { return vec4f(-c.rgb * a, 0.0); }
        case 4u: { return vec4f(1.0 - a + c.rgb * o, 1.0); }
        case 5u: { return vec4f(1.0 / max(vec3f(1e-6), 1.0 - c.rgb * a), 1.0); }
        default: { return c * o; }
    }
}
