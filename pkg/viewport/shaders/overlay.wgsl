// SPDX-License-Identifier: GPL-3.0-or-later
//
// Lines, points and tints over the render. From source/blender/draw/engines/overlay/shaders:
// overlay_wireframe, overlay_grid, overlay_edit_mesh_*, overlay_extra_*, overlay_facing,
// overlay_outline_prepass.
//
// Every line writes its colour and, for the antialiasing pass, where it runs.

struct Pass { a: vec4f, b: vec4f, c: vec4f, d: vec4f, steps: array<vec4f, 8> }
@group(0) @binding(1) var<uniform> p: Pass;
@group(0) @binding(2) var<storage, read> objects: array<Object>;
@group(0) @binding(3) var<storage, read> positions: array<f32>;
@group(0) @binding(4) var<storage, read> corners: array<vec4u>;
@group(0) @binding(5) var<storage, read> elems: array<vec4u>;   // edges or faces
@group(0) @binding(6) var<storage, read> vert_data: array<vec2u>; // normal, flags
@group(0) @binding(7) var<storage, read> marks: array<vec4f>;   // loose lines, points, labels
@group(0) @binding(9) var depth_tx: texture_depth_2d;

fn position(v: u32) -> vec3f { return vec3f(positions[3u * v], positions[3u * v + 1u], positions[3u * v + 2u]); }
const HIDDEN = 0x80000000u;

struct L {
    @builtin(position) pos: vec4f,
    @location(0) @interpolate(flat, first) color: vec4f,
    @location(1) @interpolate(flat, first) start: vec2f,
    @location(2) @interpolate(linear) at: vec2f,
    @location(3) world_pos: vec3f,
}
struct Out { @location(0) color: vec4f, @location(1) line: vec4f }

@fragment fn fs_line(v: L) -> Out {
    if (clipped(v.world_pos)) { discard; }
    return Out(v.color, pack_line(px(v.pos), v.start, v.at));
}

// --- Wireframe. p.a: threshold, opacity, colour by selection, how to colour (0 theme, 1 random,
// 4 object). p.b.x: depth_tx holds the scene.

fn hsv(h: f32, s: f32, v: f32) -> vec3f {
    let n = clamp(abs(h * 6.0 - vec3f(3.0, 2.0, 4.0)) * vec3f(1.0, -1.0, -1.0) + vec3f(-1.0, 2.0, 2.0), vec3f(0.0), vec3f(1.0));
    return ((n - 1.0) * s + 1.0) * v;
}
@vertex fn vs_wire(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> L {
    let ob = objects[o];
    let e = elems[i / 2u];
    let k = e[i & 1u];
    var n = vec3f(0.0);
    var vert = k;
    if (e.w == 0u) { let c = corners[k]; vert = c.x; n = unpack_normal(c.y); }
    let wd = bitcast<f32>(e.z);
    let wpos = (ob.model * vec4f(position(vert), 1.0)).xyz;
    var out: L;
    if (e.w == 0u && wd > p.a.x) { out.pos = no_vertex(); return out; }
    let theme_color = p.a.w == 0.0;
    var facing = select(0.5, 0.0, theme_color);
    var wnor = vec3f(0.0);
    if (e.w == 0u) {
        let w = normal_to_world(ob, n);
        wnor = w / max(length(w), 1e-12);
        let v = select(view.viewinv[2].xyz, normalize(view.viewinv[3].xyz - wpos), is_persp());
        facing = dot(wnor, v);
    }
    var pos = view.winmat * (view.viewmat * vec4f(wpos, 1.0));
    if (view.clipd.z == 0.0) {
        let ratio = clamp(1.0 - facing * facing, 0.0, 1.0);
        let curvature = 1.0 - wd * 0.75;
        let ofs = world_to_view_dir(wnor * (ratio * curvature * sign(facing)));
        pos = vec4f(pos.xy + ofs.xy * view.size.zw * pos.w, pos.z - ratio * curvature * 1.0e-6 * pos.w, pos.w);
    }
    pos.z -= view.misc.y * 0.5;
    var rim = view.theme[WIRE].rgb;
    var wire = view.theme[BACKGROUND].rgb;
    let selected = (ob.info.x & OB_SELECTED) != 0u && p.a.z != 0.0;
    if (theme_color) {
        if (selected) {
            rim = view.theme[SELECT].rgb;
            if ((ob.info.x & OB_ACTIVE) != 0u) { rim = view.theme[ACTIVE].rgb; }
            if ((ob.info.x & OB_TRANSFORM) != 0u) { rim = view.theme[TRANSFORM].rgb; }
            wire = view.theme[WIRE].rgb;
        }
    } else {
        rim = select(hsv(ob.extra.x, 0.75, 0.8), ob.color.rgb * 0.5, p.a.w == 4.0);
        wire = rim;
        if (selected) {
            wire += 1e-4;
            wire *= 0.5 / max(wire.x, max(wire.y, wire.z));
            rim += 0.75;
        } else { rim *= 0.5; wire += 0.5; }
    }
    rim = pow(rim, vec3f(1.0 / 2.2));
    wire = pow(wire, vec3f(1.0 / 2.2));
    let color = pow(mix(rim, mix(rim, wire, 0.35), clamp(abs(facing), 0.0, 1.0)), vec3f(2.2));
    out.pos = clip(pos);
    out.color = vec4f(color * p.a.y, p.a.y);
    out.world_pos = wpos;
    out.start = screen_of(pos);
    out.at = out.start;
    return out;
}
struct WireOut { @location(0) color: vec4f, @location(1) line: vec4f, @builtin(frag_depth) depth: f32 }
fn depth_at(t: vec2i) -> f32 { return textureLoad(depth_tx, clamp(t, vec2i(0), vec2i(view.size.xy) - 1), 0); }
@fragment fn fs_wire(v: L) -> WireOut {
    if (clipped(v.world_pos)) { discard; }
    let line = pack_line(px(v.pos), v.start, v.at);
    var z = v.pos.z;
    if (p.b.x != 0.0 && view.clipd.z != 0.0) {
        let s = (line.x - 0.5) * 2.0;
        let across = abs(s) > sqrt(max(1.0 - s * s, 0.0));
        let t = vec2i(v.pos.xy);
        let step1 = select(vec2i(0, 1), vec2i(1, 0), across);
        let here = depth_at(t);
        let least = min(here, min(depth_at(t - step1), depth_at(t + step1)));
        if (z < here + abs(here - least) && z > here) { z = here; }
    }
    return WireOut(v.color, line, z);
}

// --- Selected objects as numbers, for their outline.
struct Id { @builtin(position) pos: vec4f, @location(0) @interpolate(flat) id: u32, @location(1) world_pos: vec3f }
fn outline_id(ob: Object) -> u32 {
    var which = 1u;
    if ((ob.info.x & OB_ACTIVE) != 0u) { which = 3u; }
    if ((ob.info.x & OB_TRANSFORM) != 0u) { which = 0u; }
    return (which << 14u) | (ob.info.y & 0x3FFFu);
}
@vertex fn vs_outline(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> Id {
    let ob = objects[o];
    var pos = view.winmat * vec4f(to_view(ob.model, position(corners[i].x)), 1.0);
    pos.z -= 1e-3;
    return Id(clip(pos), outline_id(ob), (ob.model * vec4f(position(corners[i].x), 1.0)).xyz);
}
@vertex fn vs_outline_wire(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> Id {
    let ob = objects[o];
    let e = elems[i / 2u];
    let k = e[i & 1u];
    var pos = view.winmat * vec4f(to_view(ob.model, position(select(k, corners[k].x, e.w == 0u))), 1.0);
    pos.z -= 1e-3;
    return Id(clip(pos), outline_id(ob), (ob.model * vec4f(position(select(k, corners[k].x, e.w == 0u)), 1.0)).xyz);
}
@fragment fn fs_id(v: Id) -> @location(0) u32 {
    if (clipped(v.world_pos)) { discard; }
    return v.id;
}

// --- The faces' sides, blue in front and red behind.
struct Side { @builtin(position) pos: vec4f, @location(0) @interpolate(flat) mirrored: u32, @location(1) world_pos: vec3f }
@vertex fn vs_surface(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> Side {
    let w = objects[o].model * vec4f(position(corners[i].x), 1.0);
    return Side(clip(view.winmat * (view.viewmat * w)), objects[o].info.x & OB_MIRRORED, w.xyz);
}
@fragment fn fs_facing(v: Side, @builtin(front_facing) facing: bool) -> Out {
    if (clipped(v.world_pos)) { discard; }
    let c = select(view.theme[FACE_BACK], view.theme[FACE_FRONT], facing == (v.mirrored == 0u));
    return Out(vec4f(c.rgb * c.a, c.a), LINE_NONE);
}

// --- Edit mode. p.a: opacity of what is hidden, vertices/edges/faces are selectable (a bit each),
// depth_tx holds the scene, wireframe shading. p.b: offset towards the viewer, 1 to blend by facing,
// opacity of faces. p.c: masks of the data shown: edge flags, creases, bevel weights.

fn hidden_behind(pos: vec4f) -> bool {
    if (p.a.z == 0.0) { return false; }
    let n = pos.xyz / pos.w * 0.5 + 0.5;
    return n.z > depth_at(vec2i(floor(vec2f(n.x, 1.0 - n.y) * view.size.xy)));
}
fn mix_non_linear(a: vec3f, b: vec3f, f: f32) -> vec3f {
    return pow(mix(pow(a, vec3f(1.0 / 2.2)), pow(b, vec3f(1.0 / 2.2)), f), vec3f(2.2));
}
fn by_facing(color: vec4f, ob: Object, n: vec3f, vp: vec3f) -> vec4f {
    let vn = normalize(world_to_view_dir(normal_to_world(ob, n)) + 1e-4);
    let f = 1.0 - abs(dot(select(vec3f(0.0, 0.0, 1.0), normalize(vp), is_persp()), vn)) * 0.2;
    return vec4f(mix(color.rgb, mix_non_linear(view.theme[EDIT_MIDDLE].rgb, color.rgb, f), p.b.y), color.a);
}
fn selects(bit: u32) -> bool { return (u32(p.a.y) & bit) != 0u; }

struct Tint { @builtin(position) pos: vec4f, @location(0) @interpolate(flat) color: vec4f, @location(1) world_pos: vec3f }
@vertex fn vs_edit_face(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> Tint {
    let c = corners[i];
    let f = elems[c.w].w;
    let on = selects(4u);
    let selected = (f & 2u) != 0u && p.b.w != 0.0;
    let is_active = (f & 1u) != 0u;
    let selected_color = view.theme[select(FACE_SELECT, FACE_MODE_SELECT, on)];
    var color = view.theme[FACE];
    if (selected) { color = selected_color; }
    if (on && is_active) { color = vec4f(mix(selected_color.rgb, view.theme[EDIT_ACTIVE].rgb, 0.5), selected_color.a); }
    if (p.a.w != 0.0) { if (selected) { color.a *= 0.6; } }
    else if (!(on || selected || is_active)) { color.a = 0.0; }
    color.a *= p.b.z;
    var pos = view.winmat * vec4f(to_view(objects[o].model, position(c.x)), 1.0);
    pos.z -= view.misc.y * p.b.x;
    if ((f & HIDDEN) != 0u) { return Tint(no_vertex(), color, vec3f(0)); }
    return Tint(clip(pos), color, (objects[o].model * vec4f(position(c.x), 1.0)).xyz);
}
@fragment fn fs_tint(v: Tint) -> Out {
    if (clipped(v.world_pos)) { discard; }
    return Out(v.color, LINE_NONE);
}

struct Edge {
    @builtin(position) pos: vec4f,
    @location(0) color: vec4f,
    @location(1) @interpolate(flat) outer: vec4f,
    @location(2) @interpolate(linear) coord: f32,
    @location(3) world_pos: vec3f,
}
struct End { pos: vec4f, color: vec4f, world_pos: vec3f }
fn edit_end(ob: Object, v: u32, edge: u32) -> End {
    let d = vert_data[v];
    let vp = to_view(ob.model, position(v));
    var pos = view.winmat * vec4f(vp, 1.0);
    let selected = view.theme[select(EDGE_SELECT, EDGE_MODE_SELECT, selects(2u))];
    var color = view.theme[WIRE_EDIT];
    if (selects(1u)) { if ((d.y & 3u) != 0u) { color = selected; } }
    else {
        if ((edge & 16u) != 0u) { color = selected; }
        if ((edge & 8u) != 0u) { color = view.theme[EDIT_ACTIVE]; }
    }
    color.a = 1.0;
    pos.z -= view.misc.y * p.b.x;
    return End(pos, by_facing(color, ob, unpack_normal(d.x), vp), (ob.model * vec4f(position(v), 1.0)).xyz);
}
fn edge_outer(e: u32) -> vec4f {
    let flags = e & u32(p.c.x);
    let crease = f32((e >> 8u) & 15u) / 15.0 * p.c.y;
    let bevel = f32((e >> 16u) & 255u) / 255.0 * p.c.z;
    var color = vec4f(0.0);
    if ((flags & 64u) != 0u) { color = view.theme[SHARP]; }
    if (crease > 0.0) { color = vec4f(view.theme[CREASE].rgb, crease); }
    if (bevel > 0.0) { color = vec4f(view.theme[BWEIGHT].rgb, bevel); }
    if ((flags & 32u) != 0u) { color = view.theme[SEAM]; }
    return color;
}
@vertex fn vs_edit_edge(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> Edge {
    let ob = objects[o];
    let e = elems[i / 6u];
    var out: Edge;
    out.pos = no_vertex();
    if ((e.w & HIDDEN) != 0u) { return out; }
    var a = edit_end(ob, e.x, e.w);
    var b = edit_end(ob, e.y, e.w);
    out.outer = edge_outer(e.w);
    if (out.outer.a > 0.0) { a.pos.z -= 5e-7 * abs(a.pos.w); b.pos.z -= 5e-7 * abs(b.pos.w); }
    // Cut at the near plane, or a line that passes the eye is torn apart.
    let za = a.pos.z + a.pos.w;
    let zb = b.pos.z + b.pos.w;
    if (za < 0.0 && zb < 0.0) { return out; }
    if (za < 0.0 || zb < 0.0) {
        let cut = za / (za - zb);
        let end = End(mix(a.pos, b.pos, cut), mix(a.color, b.color, cut), mix(a.world_pos, b.world_pos, cut));
        if (za < 0.0) { a = end; } else { b = end; }
    }
    let run = abs(a.pos.xy / a.pos.w - b.pos.xy / b.pos.w) * view.size.xy;
    let width = view.theme[SIZES].y;
    var half_size = width;
    if (out.outer.a > 0.0) { half_size += max(width, 1.0); }
    half_size += 0.5;
    var ofs = vec2f(half_size * view.size.z, 0.0);
    if (run.x > run.y) { ofs = vec2f(0.0, half_size * view.size.w); }
    // Two triangles over the four ends: a+, a-, b+ and b+, a-, b-.
    let k = array<u32, 6>(0u, 1u, 2u, 2u, 1u, 3u)[i % 6u];
    let side = select(1.0, -1.0, (k & 1u) != 0u);
    var end = a;
    if (k >= 2u) { end = b; if (selects(1u) && (e.w & 16u) != 0u) { end.color = a.color; } }
    out.pos = clip(vec4f(end.pos.xy + ofs * side * 2.0 * end.pos.w, end.pos.zw));
    out.color = end.color;
    out.world_pos = end.world_pos;
    out.coord = half_size * side;
    return out;
}
@fragment fn fs_edit_edge(v: Edge) -> Out {
    if (clipped(v.world_pos)) { discard; }
    let width = view.theme[SIZES].y;
    let dist = abs(v.coord) - max(width - 0.5, 0.0);
    let w = smoothstep(LINE_SMOOTH_START, LINE_SMOOTH_END, dist);
    let w_outer = smoothstep(LINE_SMOOTH_START, LINE_SMOOTH_END, dist - max(width, 1.0));
    var color = mix(v.outer, v.color, 1.0 - w * v.outer.a);
    color.a *= 1.0 - select(w, w_outer, v.outer.a > 0.0);
    if (p.a.z != 0.0 && v.pos.z > depth_at(vec2i(v.pos.xy))) { color.a *= p.a.x; }
    return Out(color, LINE_NO_AA);
}

struct Dot {
    @builtin(position) pos: vec4f,
    @location(0) @interpolate(flat) color: vec4f,
    @location(1) @interpolate(linear) uv: vec2f,
    @location(2) @interpolate(flat) crease: f32,
}
fn point_quad(i: u32) -> vec2f { return array<vec2f, 6>(vec2f(-1.0, -1.0), vec2f(1.0, -1.0), vec2f(1.0, 1.0), vec2f(-1.0, -1.0), vec2f(1.0, 1.0), vec2f(-1.0, 1.0))[i % 6u]; }
fn dot_at(pos: vec4f, size: f32, i: u32, color: vec4f, crease: f32) -> Dot {
    let q = point_quad(i);
    if (pos.w <= 0.0 && is_persp()) { return Dot(no_vertex(), color, q, crease); }
    return Dot(clip(vec4f(pos.xy + q * size * view.size.zw * pos.w, pos.zw)), color, q * 0.5, crease);
}
@vertex fn vs_edit_vert(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> Dot {
    let ob = objects[o];
    let d = vert_data[i / 6u];
    let crease = f32((d.y >> 4u) & 15u) / 15.0 * p.c.y;
    var color = view.theme[VERT];
    if ((d.y & 1u) != 0u) { color = vec4f(view.theme[EDIT_ACTIVE].rgb, 1.0); }
    else if ((d.y & 2u) != 0u) { color = view.theme[VERT_SELECT]; }
    else if (crease > 0.0) { color = mix(color, view.theme[CREASE], crease); }
    let vp = to_view(ob.model, position(i / 6u));
    var pos = view.winmat * vec4f(vp, 1.0);
    if ((d.y & 2u) != 0u) { pos.z -= 5e-7 * abs(pos.w); }
    if ((d.y & 1u) != 0u) { pos.z -= 5e-7 * abs(pos.w); }
    if (hidden_behind(pos)) { color.a *= p.a.x; }
    color = by_facing(color, ob, unpack_normal(d.x), vp);
    pos.z -= view.misc.y * p.b.x;
    if ((d.y & HIDDEN) != 0u) { pos = vec4f(0.0, 0.0, 0.0, -1.0); }
    var out = dot_at(pos, view.theme[SIZES].x * select(2.0, 3.0, crease > 0.0), i, color, crease);
    if ((d.y & HIDDEN) != 0u || clipped((ob.model * vec4f(position(i / 6u), 1.0)).xyz)) { out.pos = no_vertex(); }
    return out;
}
// Faces' middles: elems holds the middle's place and normal, vert_data nothing.
@vertex fn vs_facedot(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> Dot {
    let ob = objects[o];
    let m = marks[i / 6u];
    let f = elems[i / 6u];
    var color = view.theme[VERT];
    if ((f.w & 1u) != 0u) { color = vec4f(view.theme[EDIT_ACTIVE].rgb, 1.0); }
    else if ((f.w & 2u) != 0u) { color = view.theme[FACEDOT]; }
    let vp = to_view(ob.model, m.xyz);
    var pos = view.winmat * vec4f(vp, 1.0);
    pos.z -= select(1e-6, 0.00035, is_persp());
    if (hidden_behind(pos)) { color.a *= p.a.x; }
    color = by_facing(color, ob, unpack_normal(bitcast<u32>(m.w)), vp);
    pos.z -= view.misc.y * p.b.x;
    var out = dot_at(pos, view.theme[SIZES].z, i, color, 0.0);
    if ((f.w & HIDDEN) != 0u || clipped((ob.model * vec4f(m.xyz, 1.0)).xyz)) { out.pos = no_vertex(); }
    return out;
}
@fragment fn fs_dot(v: Dot) -> Out {
    let d = dot(v.uv, v.uv);
    if (d > 0.25) { discard; }
    var color = v.color;
    if (v.crease > 0.0 && d > 0.125) { color = vec4f(mix(color.rgb, view.theme[CREASE].rgb, v.crease), color.a); }
    return Out(color, LINE_NONE);
}

// Normals. p.b.x length, p.b.y 1 for a length in pixels. p.b.z 0 of vertices, 1 of faces, 2 of corners.
@vertex fn vs_normal(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> L {
    let ob = objects[o];
    let k = i / 2u;
    var at: vec3f;
    var n: vec3f;
    var color: vec4f;
    if (p.b.z == 0.0) { at = position(k); n = unpack_normal(vert_data[k].x); color = view.theme[VNORMAL]; }
    else if (p.b.z == 1.0) { let m = marks[k]; at = m.xyz; n = unpack_normal(bitcast<u32>(m.w)); color = view.theme[NORMAL]; }
    else { let c = corners[k]; at = position(c.x); n = unpack_normal(c.y); color = view.theme[LNORMAL]; }
    let wn = normalize(normal_to_world(ob, n));
    var w = (ob.model * vec4f(at, 1.0)).xyz;
    if ((i & 1u) == 0u) {
        var length = p.b.x;
        if (p.b.y != 0.0) {
            length *= view.misc.x * view.misc.z;
            if (is_persp()) { length *= -(view.viewmat * vec4f(w, 1.0)).z; }
        }
        w += wn * length;
    }
    let pos = view.winmat * (view.viewmat * vec4f(w, 1.0));
    if (hidden_behind(vec4f(pos.xy, pos.z - 0.0007 * pos.w, pos.w))) { color.a *= p.a.x; }
    let s = screen_of(pos);
    return L(clip(pos), color, s, s, w);
}

// --- Loose lines: marks holds a place and a colour for each end. Places are in the world.
@vertex fn vs_line(@builtin(vertex_index) i: u32) -> L {
    let pos = view.winmat * (view.viewmat * vec4f(marks[2u * i].xyz, 1.0));
    let s = screen_of(pos);
    return L(clip(pos), marks[2u * i + 1u], s, s, marks[2u * i].xyz);
}
// Loose points with a ring around them: a place and a size, then a colour.
struct Origin { @builtin(position) pos: vec4f, @location(0) @interpolate(flat) color: vec4f, @location(1) @interpolate(linear) uv: vec2f, @location(2) @interpolate(flat) size: f32 }
@vertex fn vs_origin(@builtin(vertex_index) i: u32) -> Origin {
    let m = marks[2u * (i / 6u)];
    let pos = view.winmat * (view.viewmat * vec4f(m.xyz, 1.0));
    let d = dot_at(pos, m.w, i, marks[2u * (i / 6u) + 1u], 0.0);
    return Origin(select(d.pos, no_vertex(), clipped(m.xyz)), d.color, d.uv, m.w);
}
@fragment fn fs_origin(v: Origin) -> @location(0) vec4f {
    let radius = 0.5 * v.size;
    let width = view.misc.z;
    let r = vec4f(radius, radius - 1.0, radius - width, radius - width - 1.0) / v.size;
    let d = length(v.uv);
    let ring = view.theme[OUTLINE];
    if (d > 0.5 * (r.y + r.z)) { return vec4f(ring.rgb, mix(ring.a, 0.0, smoothstep(r.y, r.x, d))); }
    return mix(v.color, ring, smoothstep(r.w, r.z, d));
}

// --- The floor and the axes. steps: the size of each level. p.a: offset of the grid, how far lines
// reach. p.b: level with its fraction, lines a level, which time it is drawn, flags. p.c.x: axes (0) or grid (1).

struct G {
    @builtin(position) pos: vec4f,
    @location(0) world: vec3f,
    @location(1) coord: vec2f,
    @location(2) @interpolate(flat, first) emphasis: f32,
    @location(3) @interpolate(flat, first) alpha: f32,
    @location(4) @interpolate(flat, first) start: vec2f,
    @location(5) @interpolate(linear) at: vec2f,
}
const SHOW_X = 1u; const SHOW_Y = 2u; const SHOW_Z = 4u;
const PLANE_XY = 8u; const PLANE_XZ = 16u; const PLANE_YZ = 32u;
const ALIGNED = 64u; const BEHIND = 128u;
struct GridEnd { world: vec3f, coord: vec2f, shown: bool }
fn grid_end(axis: u32, side: u32, line: f32, size: f32, level: i32, line_level: i32, flags: u32) -> GridEnd {
    let grid = p.c.x != 0.0;
    let lines = u32(p.b.y);
    var at: vec2f;
    if (grid) {
        let half_lines = max(f32(lines >> 1u), 1.0);
        at = vec2f((line - half_lines) / half_lines, select(-1.0, 1.0, side != 0u));
        if (axis != 0u) { at = at.yx; }
    } else { at = vec2f(select(-1.0, 1.0, side != 0u), 0.0); }
    var out = GridEnd(vec3f(0.0), at, false);
    var ofs = p.a.xy;
    if (grid) {
        if (axis != 0u) { ofs.y = round(ofs.y / size) * size; } else { ofs.x = round(ofs.x / size) * size; }
    } else { ofs = vec2f(view.viewinv[3][axis], 0.0); }
    at = ofs + size * at * max(f32(lines >> 1u), 1.0);
    let low = ofs - p.a.zw;
    let high = ofs + p.a.zw;
    if (grid) {
        if (all(at < low) || all(at > high)) { return out; }
        at = clamp(at, low, high);
        if ((flags & PLANE_XZ) != 0u) { out.world = vec3f(at.x, 0.0, at.y); }
        else if ((flags & PLANE_YZ) != 0u) { out.world = vec3f(0.0, at); }
        else { out.world = vec3f(at, 0.0); }
        if (line_level < 2 && level < 7) {
            let j = abs(at[axis]) / p.steps[level + 1].x;
            if (abs(floor(j + 0.5) - j) <= 1e-4) { return out; }
        }
    } else {
        if ((flags & (1u << axis)) == 0u) { return out; }
        out.world[axis] = clamp(at.x, view.viewinv[3][axis] - p.a.z, view.viewinv[3][axis] + p.a.z);
    }
    out.shown = true;
    return out;
}
@vertex fn vs_grid(@builtin(vertex_index) id: u32) -> G {
    let flags = u32(p.b.w);
    let grid = p.c.x != 0.0;
    let lines = u32(p.b.y);
    let side = id & 1u;
    var axis = id >> 1u;
    var line_level = 2;
    var line = 0.0;
    if (grid) {
        axis = (id >> 1u) & 1u;
        let n = id >> 2u;
        line_level = 2 - i32(n / lines);
        line = f32(n % lines);
    }
    let level = clamp(i32(p.b.x) + line_level - select(1, 0, (flags & ALIGNED) != 0u), 0, 7);
    let size = p.steps[level].x;
    var out: G;
    out.pos = no_vertex();
    let part = fract(p.b.x);
    out.emphasis = saturate(f32(line_level) - part);
    out.alpha = saturate(f32(line_level) + 1.0 - part);
    if (!is_persp()) { out.alpha *= 1.0 - smoothstep(size * 0.015625, size * 0.25, view.misc.x); }
    let e = array<GridEnd, 2>(grid_end(axis, 0u, line, size, level, line_level, flags), grid_end(axis, 1u, line, size, level, line_level, flags));
    if (!e[0].shown || !e[1].shown) { return out; }
    // Lines are cut to the view here: software Vulkan (lavapipe) fills whole tiles for ones this long.
    let a = view.winmat * (view.viewmat * vec4f(e[0].world, 1.0));
    let b = view.winmat * (view.viewmat * vec4f(e[1].world, 1.0));
    var from_t = 0.0;
    var to_t = 1.0;
    for (var k = 0u; k < 5u; k++) {
        let s = select(1.0, -1.0, (k & 1u) != 0u);
        var da = a.w * 1.01 + s * a[k >> 1u];
        var db = b.w * 1.01 + s * b[k >> 1u];
        if (k == 4u) { da = a.w + a.z; db = b.w + b.z; }
        if (da < 0.0 && db < 0.0) { return out; }
        if (da < 0.0) { from_t = max(from_t, da / (da - db)); } else if (db < 0.0) { to_t = min(to_t, da / (da - db)); }
    }
    if (from_t >= to_t) { return out; }
    let t = select(from_t, to_t, side != 0u);
    out.world = mix(e[0].world, e[1].world, t);
    out.coord = mix(e[0].coord, e[1].coord, t);
    var pos = mix(a, b, t);
    out.start = screen_of(a);
    out.at = screen_of(pos);
    if (is_persp()) { pos.z += mix(0.00025, -0.00020, (p.b.z * 3.0 + f32(line_level)) / 12.0); }
    else if ((flags & BEHIND) != 0u) { pos.z = 1.0; }
    out.pos = clip(pos);
    return out;
}
fn near_zero(v: vec2f) -> bool { return all(abs(v) <= vec2f(2e-7)); }
@fragment fn fs_grid(v: G) -> Out {
    let flags = u32(p.b.w);
    let on = vec3<bool>((flags & SHOW_X) != 0u && near_zero(v.world.yz), (flags & SHOW_Y) != 0u && near_zero(v.world.xz), (flags & SHOW_Z) != 0u && near_zero(v.world.xy));
    if (any(on) && p.c.x != 0.0) { discard; }
    var color = mix(view.theme[GRID], view.theme[GRID_EMPHASIS], v.emphasis);
    if (on.x) { color = view.theme[AXIS_X]; }
    else if (on.y) { color = view.theme[AXIS_Y]; }
    else if (on.z) { color = view.theme[AXIS_Z]; }
    color.a *= v.alpha;
    if (is_persp()) {
        color.a *= 1.0 - min(1.0, length(v.coord));
        let to = view.viewinv[3].xyz - v.world;
        let dist = length(to);
        if (v.world.z == 0.0) { color.a *= 1.0 - pow(1.0 - abs(to.z / dist), 3.0); }
        color.a *= 1.0 - smoothstep(0.0, 0.5 * view.clipd.y, dist - 0.5 * view.clipd.y);
    } else {
        if ((flags & ALIGNED) == 0u) { let f = 1.0 - min(1.0, dot(v.coord, v.coord)); color.a *= f * f; }
        if ((flags & PLANE_XY) != 0u) { color.a *= 1.0 - pow(1.0 - abs(view.viewinv[2].z), 3.0); }
    }
    var line = LINE_NONE;
    if (color.a != 0.0 && (flags & ALIGNED) == 0u) { line = pack_line(px(v.pos), v.start, v.at); }
    if (color.a < 0.1 && 10.0 * color.a < fract(distance(v.start, v.at) / 4.0)) { discard; }
    if (is_persp()) { color.a *= array<f32, 4>(1.0, 0.5, 0.25, 0.125)[u32(p.b.z)]; }
    return Out(color, line);
}

// --- Flat shapes over everything, in pixels: marks holds a place, a distance across the line and half
// its width (negative: a filled shape), then a colour. gpu_shader_3D_polyline_frag.glsl.
struct Flat { @builtin(position) pos: vec4f, @location(0) color: vec4f, @location(1) @interpolate(linear) across: vec2f }
@vertex fn vs_flat(@builtin(vertex_index) i: u32) -> Flat {
    let m = marks[2u * i];
    return Flat(vec4f(m.xy * view.size.zw * 2.0 - 1.0, 0.0, 1.0), marks[2u * i + 1u], m.zw);
}
@fragment fn fs_flat(v: Flat) -> @location(0) vec4f {
    if (v.across.y < 0.0) { return v.color; }
    return vec4f(v.color.rgb, v.color.a * clamp(v.across.y + 0.5 - abs(v.across.x), 0.0, 1.0));
}
// Loose triangles in the world, without lighting: a camera's marker.
@vertex fn vs_fill(@builtin(vertex_index) i: u32) -> Tint {
    return Tint(clip(view.winmat * (view.viewmat * vec4f(marks[2u * i].xyz, 1.0))), marks[2u * i + 1u], marks[2u * i].xyz);
}
