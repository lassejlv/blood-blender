// SPDX-License-Identifier: GPL-3.0-or-later
//
// The workbench engine: meshes into its G-buffer, light on what the G-buffer holds, and see-through
// meshes with their light already on them. From source/blender/draw/engines/workbench/shaders:
// workbench_prepass, _common, _material, _matcap, _world_light, _composite, _cavity, _curvature,
// _fx_outline.

struct Light { direction: vec4f, specular: vec4f, diffuse_wrap: vec4f }
struct World {
    lights: array<Light, 4>,
    ambient: vec4f,
    // lighting (0 studio, 1 matcap, 2 flat), specular on, matcap flipped, xray alpha
    mode: vec4f,
    // first cavity sample, one past the last, one over their count, attenuation
    cavity: vec4f,
    // valley, ridge, distance, 1 with cavity
    cavity_factor: vec4f,
    // curvature ridge, valley, which materials (0 all, 1 opaque, 2 see-through), 1 with curvature
    curvature: vec4f,
    outline: vec4f,
    // 1 to leave out the backs of faces
    options: vec4f,
}
@group(0) @binding(1) var<uniform> world: World;
@group(0) @binding(2) var<storage, read> objects: array<Object>;
@group(0) @binding(3) var<storage, read> positions: array<f32>;
// vertex, normal, material, face
@group(0) @binding(4) var<storage, read> corners: array<vec4u>;
@group(0) @binding(5) var<storage, read> materials: array<vec4f>;
@group(0) @binding(6) var<storage, read> colors: array<vec2u>;
@group(0) @binding(8) var matcap: texture_2d_array<f32>;
@group(0) @binding(12) var linear_clamp: sampler;
@group(0) @binding(7) var<storage, read> cavity_samples: array<vec4f>;
// Every picture after the other, sRGB with straight alpha, bottom row first.
@group(0) @binding(7) var<storage, read> texels: array<u32>;
@group(0) @binding(15) var<storage, read> uvs: array<vec2f>;
@group(0) @binding(9) var depth_tx: texture_depth_2d;
@group(0) @binding(10) var normal_tx: texture_2d<f32>;
@group(0) @binding(11) var material_tx: texture_2d<f32>;
@group(0) @binding(13) var id_tx: texture_2d<u32>;
@group(0) @binding(14) var jitter_tx: texture_2d<f32>;

struct V {
    @builtin(position) pos: vec4f,
    @location(0) normal: vec3f,
    @location(1) color: vec3f,
    @location(2) @interpolate(flat) surface: vec3f, // alpha, roughness, metallic
    @location(3) @interpolate(flat) id: u32,
    @location(4) @interpolate(flat) mirrored: u32,
    @location(5) world_pos: vec3f,
    @location(6) uv: vec2f,
    @location(7) @interpolate(flat) picture: vec2u, // where it starts, its width and height
}

fn position(v: u32) -> vec3f { return vec3f(positions[3u * v], positions[3u * v + 1u], positions[3u * v + 2u]); }

@vertex fn vs(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> V {
    let ob = objects[o];
    let c = corners[i];
    var out: V;
    out.world_pos = (ob.model * vec4f(position(c.x), 1.0)).xyz;
    out.pos = clip(view.winmat * (view.viewmat * vec4f(out.world_pos, 1.0)));
    out.normal = normalize(world_to_view_dir(normal_to_world(ob, unpack_normal(c.y))));
    let m = materials[ob.info.z + min(c.z, ob.info.w - 1u)];
    out.color = m.rgb;
    if (m.r == -1.0) {
        let k = colors[i];
        out.color = vec3f(unpack2x16float(k.x), unpack2x16float(k.y).x);
    }
    if (m.r == -2.0) {
        out.picture = bitcast<vec2u>(m.gb);
        out.uv = uvs[i];
    }
    let bits = bitcast<u32>(m.w);
    out.surface = vec3f(vec3u((bits >> 16u) & 255u, (bits >> 8u) & 255u, bits & 255u)) / 255.0;
    out.id = ob.info.y;
    out.mirrored = ob.info.x & OB_MIRRORED;
    if (world.curvature.z != 0.0 && (out.surface.x == 1.0) != (world.curvature.z == 1.0)) { out.pos = no_vertex(); }
    return out;
}

// workbench_common.bsl.hh
fn normal_encode(front: bool, n_in: vec3f) -> vec2f {
    let n = normalize(select(-n_in, n_in, front));
    let p = sqrt(n.z * 8.0 + 8.0);
    return clamp(n.xy / p + 0.5, vec2f(0.0), vec2f(1.0));
}
fn pair_encode(a: f32, b: f32) -> f32 { return f32(i32(a * 31.0) | (i32(b * 7.0) << 5u)); }

fn picture_texel(p: vec2u, size: vec2i, at: vec2i) -> vec4f {
    let t = ((at % size) + size) % size;
    let c = unpack4x8unorm(texels[p.x + u32(t.y * size.x + t.x)]);
    return vec4f(select(pow((c.rgb + 0.055) / 1.055, vec3f(2.4)), c.rgb / 12.92, c.rgb < vec3f(0.04045)), c.a);
}
// workbench_image.bsl.hh, repeated and with linear light mixed between texels.
fn surface_color(v: V) -> vec3f {
    if (v.picture.y == 0u) { return v.color; }
    let size = vec2i(i32(v.picture.y & 0xFFFFu), i32(v.picture.y >> 16u));
    let at = fract(v.uv) * vec2f(size) - 0.5;
    let low = vec2i(floor(at));
    let f = at - floor(at);
    let c = mix(mix(picture_texel(v.picture, size, low), picture_texel(v.picture, size, low + vec2i(1, 0)), f.x),
        mix(picture_texel(v.picture, size, low + vec2i(0, 1)), picture_texel(v.picture, size, low + vec2i(1, 1)), f.x), f.y);
    if (c.a < 0.1) { discard; }
    return c.rgb;
}

struct GBuffer { @location(0) material: vec4f, @location(1) normal: vec2f, @location(2) id: u32 }

fn faces_us(v: V, front: bool) -> bool { return front == (v.mirrored == 0u); }
@fragment fn fs_opaque(v: V, @builtin(front_facing) facing: bool) -> GBuffer {
    if (clipped(v.world_pos)) { discard; }
    let front = faces_us(v, facing);
    if (world.options.x != 0.0 && !front) { discard; }
    var out: GBuffer;
    out.normal = normal_encode(front, v.normal);
    out.material = vec4f(surface_color(v), pair_encode(v.surface.y, v.surface.z));
    if (world.mode.x == 1.0) { out.material.a = f32(front); }
    out.id = v.id;
    return out;
}
@fragment fn fs_id(v: V, @builtin(front_facing) facing: bool) -> @location(0) u32 {
    if (clipped(v.world_pos)) { discard; }
    if (world.options.x != 0.0 && !faces_us(v, facing)) { discard; }
    return v.id;
}

// workbench_world_light.bsl.hh
fn fast_rcp(v: vec4f) -> vec4f { return bitcast<vec4f>(vec4i(0x7eef370b) - bitcast<vec4i>(v)); }
fn wrapped_lighting(nl: vec4f, w: vec4f) -> vec4f {
    let w1 = w + 1.0;
    return clamp((nl + w) * fast_rcp(w1 * w1), vec4f(0.0), vec4f(1.0));
}
fn world_lighting(base: vec3f, roughness: f32, metallic: f32, n: vec3f, i: vec3f) -> vec3f {
    let use_specular = world.mode.y != 0.0;
    var diffuse_color = base;
    var specular_color = vec3f(0.0);
    if (use_specular) {
        diffuse_color = mix(base, vec3f(0.0), metallic);
        specular_color = mix(vec3f(0.05), base, metallic);
    }
    var specular_light = world.ambient.rgb;
    var diffuse_light = world.ambient.rgb;
    let wrap = vec4f(world.lights[0].diffuse_wrap.a, world.lights[1].diffuse_wrap.a, world.lights[2].diffuse_wrap.a, world.lights[3].diffuse_wrap.a);
    if (use_specular) {
        let r = -reflect(i, n);
        var angle: vec4f;
        var nl: vec4f;
        var wrapped: vec4f;
        for (var k = 0u; k < 4u; k++) {
            let l = world.lights[k].direction.xyz;
            wrapped[k] = dot(l, r);
            angle[k] = saturate(dot(normalize(l + i), n));
            nl[k] = saturate(dot(l, n));
        }
        let gloss = vec4f(1.0 - roughness) * (1.0 - wrap);
        let shininess = exp2(10.0 * gloss + 1.0);
        var spec = pow(angle, shininess) * nl * (shininess * 0.125 + 1.0);
        let env = wrapped_lighting(wrapped, mix(wrap, vec4f(1.0), vec4f(roughness)));
        spec = mix(spec, env, wrap * wrap);
        for (var k = 0u; k < 4u; k++) { specular_light += spec[k] * world.lights[k].specular.rgb; }
        let nv = saturate(dot(n, i));
        specular_color = mix(specular_color, vec3f(1.0), exp2(-8.35 * nv) * (1.0 - roughness));
    }
    specular_light *= specular_color;
    var dnl: vec4f;
    for (var k = 0u; k < 4u; k++) { dnl[k] = dot(world.lights[k].direction.xyz, n); }
    let diff = wrapped_lighting(dnl, wrap);
    for (var k = 0u; k < 4u; k++) { diffuse_light += diff[k] * world.lights[k].diffuse_wrap.rgb; }
    diffuse_light *= diffuse_color * (1.0 - dot(specular_color, vec3f(0.33333)));
    return diffuse_light + specular_light;
}

// workbench_matcap.bsl.hh
fn matcap_lighting(base: vec3f, n: vec3f, i: vec3f) -> vec3f {
    let a = 1.0 / (1.0 + i.z);
    let b = -i.x * i.y * a;
    var uv = vec2f(dot(vec3f(1.0 - i.x * i.x * a, b, -i.x), n), dot(vec3f(b, 1.0 - i.y * i.y * a, -i.y), n));
    if (world.mode.z != 0.0) { uv.x = -uv.x; }
    uv = uv * 0.496 + 0.5;
    let diffuse = textureSampleLevel(matcap, linear_clamp, uv, 0, 0.0).rgb;
    let specular = textureSampleLevel(matcap, linear_clamp, uv, 1, 0.0).rgb;
    return diffuse * base + specular * world.mode.y;
}

fn incident(uv: vec2f) -> vec3f {
    if (!is_persp()) { return vec3f(0.0, 0.0, 1.0); }
    let p = view.wininv * vec4f(uv * 2.0 - 1.0, 0.0, 1.0);
    return normalize(-p.xyz / p.w);
}

fn shade(base: vec3f, roughness: f32, metallic: f32, n: vec3f, i: vec3f) -> vec3f {
    if (world.mode.x == 1.0) { return matcap_lighting(base, n, i); }
    if (world.mode.x == 0.0) { return world_lighting(base, roughness, metallic, n, i); }
    return base;
}

// McGuire and Bavoil's weighted blended transparency, equation 7.
fn weight(z: f32) -> f32 {
    var d: f32;
    if (is_persp()) { d = -view.winmat[3][2] / (2.0 * z - 1.0 + view.winmat[2][2]); }
    else { d = z * (-2.0 / view.winmat[2][2]); }
    let a = abs(d) / 5.0;
    var b = abs(d) / 200.0;
    b *= b;
    return clamp(10.0 / ((1e-5 + a * a) + b * (b * b)), 1e-2, 3e2);
}
struct Accum { @location(0) accum: vec4f, @location(1) weight: vec4f }
@fragment fn fs_transparent(v: V, @builtin(front_facing) facing: bool) -> Accum {
    if (clipped(v.world_pos)) { discard; }
    if (world.options.x != 0.0 && !faces_us(v, facing)) { discard; }
    let color = shade(surface_color(v), v.surface.y, v.surface.z, normalize(v.normal), incident(px(v.pos) * view.size.zw));
    let alpha = v.surface.x * world.mode.w;
    let w = weight(v.pos.z) * alpha;
    return Accum(vec4f(color * w, alpha), vec4f(w));
}

@vertex fn vs_screen(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return fullscreen(i); }

fn normal_decode(e: vec2f) -> vec3f {
    let f2 = e * 4.0 - 2.0;
    let f = dot(f2, f2);
    return vec3f(f2 * sqrt(1.0 - f / 4.0), 1.0 - f / 2.0);
}
// Texels by coordinates that start at the bottom left, held to the edge.
fn texel(uv: vec2f) -> vec2i {
    let p = vec2i(floor(vec2f(uv.x, 1.0 - uv.y) * view.size.xy));
    return clamp(p, vec2i(0), vec2i(view.size.xy) - 1);
}
fn screen_to_view(uv: vec2f, z: f32) -> vec3f {
    let p = view.wininv * vec4f(vec3f(uv, z) * 2.0 - 1.0, 1.0);
    return p.xyz / p.w;
}

// workbench_cavity.bsl.hh: how closed in (x) and how sticking out (y) a point is.
fn cavity(uv: vec2f, depth: f32, normal: vec3f) -> vec2f {
    if (depth == 0.0) { return vec2f(0.0); }
    let position = screen_to_view(uv, depth);
    let at = vec2i(floor(uv * view.size.xy)) & vec2i(63);
    let noise = textureLoad(jitter_tx, at, 0).rgb;
    let distance = world.cavity_factor.z;
    let w = view.winmat[2][3] * position.z + view.winmat[3][3];
    let offset = vec2f(view.winmat[0][0], view.winmat[1][1]) * distance / w * 0.5;
    let rot_y = vec2f(-noise.y, noise.x);
    var closed = 0.0;
    var edges = 0.0;
    for (var i = u32(world.cavity.x); i < u32(world.cavity.y); i++) {
        let s = cavity_samples[i].xyz;
        let dir2 = vec2f(dot(s.xy, noise.xy), dot(s.xy, rot_y)) * (s.z + noise.z);
        let co = uv + dir2 * offset;
        if (any(abs(co - 0.5) > vec2f(0.5))) { continue; }
        var sd = textureLoad(depth_tx, texel(co), 0);
        let background = sd == 1.0;
        if (background) { sd = depth; }
        var sp = screen_to_view(co, sd);
        if (background) { sp.z -= distance; }
        let dir = sp - position;
        let len = length(dir);
        let f = dot(dir, normal);
        let bias = 0.05 * len + 0.0001;
        let attenuation = 1.0 / (len * (1.0 + len * len * world.cavity.w));
        if (f > -bias) { closed += f * attenuation; }
        if (-f > bias) { edges -= f * attenuation; }
    }
    closed *= world.cavity.z;
    edges *= world.cavity.z;
    return vec2f(clamp(closed * world.cavity_factor.x, 0.0, 1.0), edges * world.cavity_factor.y);
}

fn soft_clamp(c: f32, control: f32) -> f32 {
    if (c < 0.5 / control) { return c * (1.0 - c * control); }
    return 0.25 / control;
}
fn curvature(uv: vec2f) -> f32 {
    let dx = vec2f(view.size.z * view.misc.z, 0.0);
    let dy = vec2f(0.0, view.size.w * view.misc.z);
    let up = textureLoad(id_tx, texel(uv + dy), 0).r;
    let down = textureLoad(id_tx, texel(uv - dy), 0).r;
    let right = textureLoad(id_tx, texel(uv + dx), 0).r;
    let left = textureLoad(id_tx, texel(uv - dx), 0).r;
    if (up != down || right != left || (up == right && right == 0u)) { return 0.0; }
    let d = normal_decode(textureLoad(normal_tx, texel(uv + dy), 0).rg).y - normal_decode(textureLoad(normal_tx, texel(uv - dy), 0).rg).y
        + normal_decode(textureLoad(normal_tx, texel(uv + dx), 0).rg).x - normal_decode(textureLoad(normal_tx, texel(uv - dx), 0).rg).x;
    if (d < 0.0) { return -2.0 * soft_clamp(-d, world.curvature.y); }
    return 2.0 * soft_clamp(d, world.curvature.x);
}

@fragment fn fs_resolve(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let t = vec2i(frag.xy);
    let depth = textureLoad(depth_tx, t, 0);
    if (depth == 1.0) { discard; }
    let uv = px(frag) * view.size.zw;
    var n = normal_decode(textureLoad(normal_tx, t, 0).rg);
    let m = textureLoad(material_tx, t, 0);
    var rough = 0.0;
    var metal = 0.0;
    if (world.mode.x == 1.0) { if (m.a <= 0.0) { n = -n; } }
    else { let d = i32(m.a); rough = f32(d & 31) / 31.0; metal = f32(d >> 5u) / 7.0; }
    var color = shade(m.rgb, rough, metal, n, incident(uv));
    var c = vec2f(0.0);
    var k = 0.0;
    if (world.cavity_factor.w != 0.0) { c = cavity(uv, depth, normal_decode(textureLoad(normal_tx, t, 0).rg)); }
    if (world.curvature.w != 0.0) { k = curvature(uv); }
    color *= clamp((1.0 - c.x) * (1.0 + c.y) * (1.0 + k), 0.0, 4.0);
    return vec4f(color, 1.0);
}

// The dark line between objects.
@fragment fn fs_object_outline(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let uv = px(frag) * view.size.zw;
    let dx = vec2f(view.size.z * view.misc.z, 0.0);
    let dy = vec2f(0.0, view.size.w * view.misc.z);
    let id = textureLoad(id_tx, vec2i(frag.xy), 0).r;
    let around = vec4u(textureLoad(id_tx, texel(uv + dy), 0).r, textureLoad(id_tx, texel(uv - dy), 0).r,
        textureLoad(id_tx, texel(uv + dx), 0).r, textureLoad(id_tx, texel(uv - dx), 0).r);
    return world.outline * (1.0 - dot(vec4f(around == vec4u(id)), vec4f(0.25)));
}

@group(0) @binding(9) var accum_tx: texture_2d<f32>;
@group(0) @binding(10) var weight_tx: texture_2d<f32>;
@fragment fn fs_transparent_resolve(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let a = textureLoad(accum_tx, vec2i(frag.xy), 0);
    let w = textureLoad(weight_tx, vec2i(frag.xy), 0).r;
    return vec4f(a.rgb / clamp(w, 1e-4, 5e4), 1.0 - a.a);
}
