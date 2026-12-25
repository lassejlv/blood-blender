// SPDX-License-Identifier: GPL-3.0-or-later
//
// A material into the G-buffer. `nodetree` is written anew for each material by codegen.blood, in
// WGSL or in Metal's language; everything else here is the same for all. From source/blender:
// draw/engines/eevee/shaders (eevee_surf_deferred, eevee_nodetree_lib, eevee_nodetree_closures_lib)
// and gpu/shaders/material (gpu_shader_material_*.bsl.hh).
//
// A node is a function: its inputs, then its outputs as pointers, then what codegen adds.

@group(0) @binding(1) var<storage, read> params: array<vec4f>; // the values of this material's sockets
@group(0) @binding(2) var<storage, read> objects: array<Object>;
@group(0) @binding(3) var<storage, read> positions: array<f32>;
@group(0) @binding(4) var<storage, read> corners: array<vec4u>; // vertex, normal, material, face
@group(0) @binding(5) var<storage, read> layers: array<vec4f>;  // UV maps and colours, by corner
@group(0) @binding(8) var<uniform> places: vec4f; // where the layers of this material start, or -1
// Samplers come first, since Metal has only 16.
@group(0) @binding(14) var image_a: texture_2d<f32>;
@group(0) @binding(15) var image_b: texture_2d<f32>;
@group(0) @binding(17) var image_c: texture_2d<f32>;
@group(0) @binding(18) var image_d: texture_2d<f32>;
@group(0) @binding(19) var image_e: texture_2d<f32>;
@group(0) @binding(20) var image_f: texture_2d<f32>;
@group(0) @binding(21) var image_g: texture_2d<f32>;
@group(0) @binding(9) var smp_repeat: sampler;
@group(0) @binding(10) var smp_mirror: sampler;
@group(0) @binding(11) var smp_near: sampler;
@group(0) @binding(12) var smp_near_repeat: sampler;
@group(0) @binding(13) var smp_near_mirror: sampler;

struct Bin { kind: u32, color: vec3f, n: vec3f, data: vec3f, rand: f32, chosen: f32, total: f32 }

// What the nodes read and write of the point they shade.
struct Shading {
    p: vec3f,
    n: vec3f,       // may be bent by bump
    ni: vec3f,
    ng: vec3f,
    v: vec3f,       // to the camera
    front: bool,
    object: u32,
    material: u32,
    ray: i32,       // as in `u.ray`
    orco: vec3f,    // generated coordinates
    layer_a: vec4f, // of the mesh, as many as the material asks for
    layer_b: vec4f,
    layer_c: vec4f,
    layer_d: vec4f,
    emission: vec3f,
    transmittance: vec3f,
    holdout: f32,
    odd: bool,      // which of the two bins of reflections is next
    bins: array<Bin, 3>,
}
var<private> sd: Shading;

// Which closures the whole tree has, from codegen, for choosing a bin: `to_gbuffer_bin_count`.
struct Closures { bins: u32, coat: bool, translucent: bool }

// --- Closures.

fn select_closure(k: u32, kind: u32, color: vec3f, n: vec3f, data: vec3f) {
    let weight = sum3(color);
    if (weight < 1e-5) { return; }
    let total = sd.bins[k].total + weight;
    let x = weight / total;
    let r = sd.bins[k].rand;
    sd.bins[k].total = total;
    if (r < x) {
        sd.bins[k].kind = kind;
        sd.bins[k].color = color;
        sd.bins[k].n = n;
        sd.bins[k].data = data;
        sd.bins[k].chosen = weight;
        sd.bins[k].rand = r / x;
    } else { sd.bins[k].rand = (r - x) / (1.0 - x); }
}
fn tree() -> Closures {
    let t = params[0];
    return Closures(u32(t.x), t.y != 0.0, t.z != 0.0);
}
fn add_diffuse(color: vec3f, n: vec3f) {
    let t = tree();
    select_closure(select(0u, 1u, !t.coat && t.translucent && t.bins > 1u), CL_DIFFUSE, color, n, vec3f(0.0));
}
fn add_reflection(color: vec3f, n: vec3f, roughness: f32) {
    let t = tree();
    var k = t.bins - 1u;
    if (t.coat && t.bins > 1u) {
        if (!sd.odd) { k = t.bins - 2u; }
        sd.odd = !sd.odd;
    }
    select_closure(k, CL_REFLECTION, color, n, vec3f(roughness, 0.0, 0.0));
}
// What goes through the surface is always in the first bin.
fn add_subsurface(color: vec3f, n: vec3f, radius: vec3f) { select_closure(0u, CL_SUBSURFACE, color, n, radius); }
fn add_translucent(color: vec3f, n: vec3f) { select_closure(0u, CL_TRANSLUCENT, color, n, vec3f(0.0)); }
fn add_refraction(color: vec3f, n: vec3f, roughness: f32, ior: f32) { select_closure(0u, CL_REFRACTION, color, n, vec3f(roughness, ior, 0.0)); }
fn add_thin(color: vec3f, n: vec3f, roughness: f32) { select_closure(0u, CL_THIN, color, n, vec3f(roughness, 0.0, 0.0)); }

// --- How much a surface reflects and lets through, from the look-up tables.

fn f0_from_ior(eta: f32) -> f32 { return (eta - 1.0) / (eta + 1.0); }
fn lut_brdf(c: f32, r: f32) -> vec3f { return util_lut(vec2f(r, sqrt(saturate(1.0 - c))), 3).xyz; }
fn multi_scatter(f0: vec3f, f90: vec3f, l: vec3f) -> vec3f {
    return (f0 * l.x + f90 * l.y) / (1.0 - (1.0 - (l.x + l.y)) * (f0 + (f90 - f0) / 21.0));
}
fn brdf(f0: vec3f, f90: vec3f, c: f32, r: f32, multi: f32) -> vec3f {
    let l = lut_brdf(c, r);
    if (multi != 0.0) { return multi_scatter(f0, f90, l); }
    return f0 * l.x + f90 * l.y;
}
fn brdf_f82(f0: vec3f, f82: vec3f, c: f32, r: f32, multi: f32) -> vec3f {
    let f = 6.0 / 7.0;
    let f5 = (f * f) * (f * f) * f;
    let b = mix(f0, vec3f(1.0), f5) * (7.0 / (f5 * f)) * (1.0 - f82);
    return brdf(f0, vec3f(1.0), c, r, multi) - b * lut_brdf(c, r).z;
}
struct Both { r: vec3f, t: vec3f }
fn bsdf(f0: vec3f, f90_in: vec3f, tint: vec3f, c: f32, r: f32, ior: f32, multi: bool) -> Both {
    if (ior == 1.0) { return Both(vec3f(0.0), tint); }
    let k = f0_from_ior(ior);
    var f90 = f90_in;
    var l: vec3f;
    if (ior > 1.0) {
        if (all(f90 == vec3f(1.0))) { f90 = vec3f(saturate(2.33 / 0.33 * k)); }
        l = vec3f(lut_brdf(c, r).xy, util_bsdf(vec2f(sqrt(k), sqrt(1.0 - c)), r).w);
    } else {
        let edge = sqrt(1.0 - ior * ior);
        var y = c - edge;
        y /= select(edge, 1.0 - edge, y > 0.0);
        l = util_bsdf(saturate(vec2f(ior * ior, y * 0.5 + 0.5)), saturate(r)).xyz;
    }
    var out = Both(f0 * l.x + f90 * l.y, (1.0 - f0) * l.z * tint);
    if (multi) {
        let real = k * k;
        let lost = 1.0 - (real * l.x + l.y + (1.0 - real) * l.z);
        let avg = select(tint, f0 + (f90 - f0) / 21.0, all(tint == vec3f(0.0)));
        let scale = 1.0 / (1.0 - lost * avg);
        out.r *= scale;
        out.t *= scale;
    }
    return out;
}
fn slab_at_angle(color: vec3f, c: f32, ior: f32) -> vec3f { return pow(color, vec3f(ior / sqrt_fast(ior * ior - (1.0 - c * c)))); }
fn thin_roughness(r: f32, ior: f32) -> f32 { return saturate(r * sqrt(3.4 * (ior - 1.0) * sq(ior - 0.5) / (ior * ior * ior))); }
fn fuzz_albedo(nv: f32, r: f32) -> f32 {
    let den = 35.6694 * r * r - 24.4269 * r * nv - 0.1405 * nv * nv + 6.1211 * r + 0.28105 * nv - 0.1405;
    let num = 58.5299 * r * r - 85.0941 * r * nv + 9.8955 * nv * nv + 1.9250 * r + 74.2268 * nv - 0.2246;
    return saturate(den / num);
}
fn ior_from_f0(f0: f32) -> f32 { let f = sqrt(clamp(f0, 0.0, 0.99)); return (-f - 1.0) / (f - 1.0); }
fn modulate_ior(weight: f32, ior: f32) -> f32 {
    if (weight == 1.0) { return ior; }
    let m = ior_from_f0(weight * sq(f0_from_ior(ior)));
    return select(m, 1.0 / m, ior < 1.0);
}
fn less(weight: vec3f, taken: vec3f) -> vec3f { return weight * max(1.0 - max3(taken), 0.0); }

// --- Shader nodes. `weight` is how much of the surface each one covers.

fn node_background(color: vec3f, strength: f32, weight: f32) { sd.emission += color * (strength * weight); }
fn node_emission(color: vec3f, strength: f32, weight: f32) { sd.emission += max(color, vec3f(0.0)) * (max(strength, 0.0) * weight); }
fn node_diffuse(color: vec3f, n: vec3f, weight: f32) { add_diffuse(color * weight, safe_normalize(n)); }
fn node_soft_diffuse(color: vec3f, n: vec3f, weight: f32) { add_diffuse(max(color, vec3f(0.0)) * weight, safe_normalize(n)); } // Sheen, Toon
fn node_glossy(color_in: vec3f, roughness: f32, n_in: vec3f, weight: f32, multi: f32) {
    let color = max(color_in, vec3f(0.0));
    let r = saturate(roughness);
    let n = safe_normalize(n_in);
    add_reflection(weight * brdf(color, color, dot(n, sd.v), r, multi), n, r);
}
fn node_glass(color_in: vec3f, roughness: f32, ior_in: f32, n_in: vec3f, weight: f32, multi: f32) {
    let color = max(color_in, vec3f(0.0));
    let r = saturate(roughness);
    let ior = max(ior_in, 1e-5);
    let n = safe_normalize(n_in);
    let b = bsdf(vec3f(sq(f0_from_ior(ior))), vec3f(1.0), vec3f(1.0), dot(n, sd.v), r, ior, multi != 0.0);
    add_reflection(color * (b.r.x * weight), n, r);
    add_refraction(color * (b.t.x * weight), n, r, ior);
}
fn node_refraction(color: vec3f, roughness: f32, ior: f32, n: vec3f, weight: f32) {
    add_refraction(max(color, vec3f(0.0)) * weight, safe_normalize(n), saturate(roughness), max(ior, 1e-5));
}
fn node_transparent(color: vec3f, weight: f32) { sd.transmittance += max(color, vec3f(0.0)) * weight; }
fn node_holdout(weight: f32) { sd.holdout += weight; }
fn node_translucent(color: vec3f, n: vec3f, weight: f32) { add_translucent(max(color, vec3f(0.0)) * weight, safe_normalize(n)); }
fn node_subsurface(color: vec3f, scale: f32, radius: vec3f, n: vec3f, weight: f32, walk: f32) {
    add_subsurface(max(color, vec3f(0.0)) * weight, safe_normalize(n), max(radius * scale * walk, vec3f(0.0)));
}
fn conductor(c: f32, eta: vec3f, k: vec3f) -> vec3f {
    let cc = vec3f(c * c);
    let f = eta * eta + k * k;
    let two = 2.0 * eta * c;
    let t = f * cc;
    return ((t - two + 1.0) / (t + two + 1.0) + (f - two + cc) / (f + two + cc)) * 0.5;
}
fn node_metallic(base: vec3f, edge: vec3f, ior: vec3f, extinction: vec3f, roughness: f32, n_in: vec3f, weight: f32, multi: f32, physical: f32) {
    var f0 = base;
    var f82 = edge;
    if (physical != 0.0) {
        f0 = conductor(1.0, ior, extinction);
        f82 = conductor(1.0 / 7.0, ior, extinction);
    }
    let r = saturate(roughness);
    let n = safe_normalize(n_in);
    add_reflection(brdf_f82(saturate(f0), saturate(f82), dot(n, sd.v), r, multi) * weight, n, r);
}
fn node_eevee_specular(diffuse: vec3f, specular: vec3f, roughness: f32, emissive: vec3f, transparency: f32, n_in: vec3f,
    coat_in: f32, coat_roughness: f32, cn_in: vec3f, weight: f32, use_coat: f32) {
    let n = safe_normalize(n_in);
    let cn = safe_normalize(cn_in);
    let r = saturate(roughness);
    let cr = saturate(coat_roughness);
    let alpha = (1.0 - transparency) * weight;
    add_diffuse(max(diffuse, vec3f(0.0)) * alpha, n);
    add_reflection(brdf(max(specular, vec3f(0.0)), vec3f(1.0), dot(n, sd.v), r, 0.0) * alpha, n, r);
    if (use_coat != 0.0) { add_reflection(brdf(vec3f(0.04), vec3f(1.0), dot(cn, sd.v), cr, 0.0) * (alpha * saturate(coat_in) * 0.25), cn, cr); }
    sd.emission += max(emissive, vec3f(0.0)) * weight;
    sd.transmittance += vec3f(transparency * weight);
}

fn node_principled(base_in: vec3f, metallic_in: f32, roughness_in: f32, ior_in: f32, alpha_in: f32, thin: f32, n_in: vec3f,
    ss_weight_in: f32, ss_radius: vec3f, ss_scale: f32, ss_anisotropy: f32, spec_level: f32, spec_tint_in: vec3f, transmission_in: f32,
    coat_weight_in: f32, coat_roughness_in: f32, coat_ior_in: f32, coat_tint_in: vec3f, coat_n: vec3f,
    sheen_weight_in: f32, sheen_roughness: f32, sheen_tint: vec3f, emission: vec3f, emission_strength: f32,
    weight_in: f32, multi_in: f32, walk: f32) {
    let base = max(base_in, vec3f(0.0));
    let tint = min(base, vec3f(1.0));
    let metallic = saturate(metallic_in);
    let alpha = saturate(alpha_in);
    let r = saturate(roughness_in);
    let ior = max(ior_in, 1e-5);
    let spec_tint = max(spec_tint_in, vec3f(0.0));
    let spec_weight = max(spec_level * 2.0, 0.0);
    let ss_weight = saturate(ss_weight_in);
    let transmission = saturate(transmission_in);
    let coat = saturate(coat_weight_in);
    let coat_ior = max(coat_ior_in, 1.0);
    let coat_r = saturate(coat_roughness_in);
    let sheen = max(sheen_weight_in, 0.0);
    let is_thin = thin != 0.0;
    let multi = is_thin || multi_in != 0.0;
    let multi_f = select(0.0, 1.0, multi);
    let n = normalize_or(n_in, sd.n);
    let cn = normalize_or(coat_n, sd.n);
    let v = sd.v;
    let nv = dot(n, v);

    sd.transmittance += (1.0 - alpha) * weight_in;
    var weight = vec3f(weight_in * alpha);
    var diffuse = vec3f(0.0);
    if (sheen != 0.0) {
        var fuzz_nv = nv;
        if (coat > 0.0) { fuzz_nv = dot(safe_normalize(mix(n, cn, coat)), v); }
        let fuzz = sheen * max(sheen_tint, vec3f(0.0)) * fuzz_albedo(saturate(fuzz_nv), saturate(sheen_roughness));
        diffuse = weight * fuzz;
        weight = less(weight, fuzz);
    }
    if (coat != 0.0) {
        let cnv = dot(cn, v);
        let reflectance = bsdf(vec3f(sq(f0_from_ior(coat_ior))), vec3f(1.0), vec3f(1.0), cnv, coat_r, coat_ior, false).r.x;
        add_reflection(weight * coat * reflectance, cn, coat_r);
        var ct = max(coat_tint_in, vec3f(0.0));
        if (!all(ct == vec3f(1.0))) { ct = slab_at_angle(ct, cnv, coat_ior); }
        weight *= saturate(1.0 - (1.0 - ct * (1.0 - reflectance)) * coat);
    }
    sd.emission += emission * emission_strength * weight;
    var reflection = vec3f(0.0);
    if (metallic != 0.0) {
        reflection = weight * metallic * brdf_f82(tint, saturate(spec_tint), nv, r, multi_f);
        weight *= max(1.0 - metallic, 0.0);
    }
    if (transmission != 0.0) {
        var b = bsdf(sq(f0_from_ior(ior)) * spec_tint, vec3f(1.0), select(sqrt(tint), vec3f(1.0), is_thin), nv, r, ior, multi);
        if (is_thin) {
            let c = slab_at_angle(tint, nv, ior);
            b.t = safe_div3(c * sq3(b.t), 1.0 - sq3(b.r * c));
            b.r *= 1.0 + b.t * c;
        }
        let through = weight * transmission;
        reflection += through * b.r;
        if (is_thin) { add_thin(b.t * through, n, thin_roughness(r, ior)); } else { add_refraction(b.t * through, n, r, ior); }
        weight *= max(1.0 - transmission, 0.0);
    }
    let eta = modulate_ior(spec_weight, ior);
    let gloss = bsdf(saturate(sq(f0_from_ior(eta)) * spec_tint), vec3f(1.0), vec3f(0.0), nv, r, eta, multi).r;
    add_reflection(reflection + weight * gloss, n, r);
    weight = less(weight, gloss);
    if (ss_weight != 0.0) {
        if (is_thin) {
            let g = clamp(ss_anisotropy, -1.0, 1.0);
            diffuse += tint * weight * ss_weight * saturate(0.5 * (1.0 - g));
            add_translucent(tint * ss_weight * saturate(0.5 * (1.0 + g)) * weight, n);
        } else { add_subsurface(ss_weight * weight * tint, n, max(ss_radius * ss_scale * walk, vec3f(0.0))); }
        weight *= max(1.0 - ss_weight, 0.0);
    }
    add_diffuse(diffuse + weight * base, n);
}

// --- Geometry and colour.

fn fresnel_cos(c_in: f32, eta: f32) -> f32 {
    let c = abs(c_in);
    var g = eta * eta - 1.0 + c * c;
    if (g <= 0.0) { return 1.0; }
    g = sqrt(g);
    let a = (g - c) / (g + c);
    let b = (c * (g + c) - 1.0) / (c * (g - c) + 1.0);
    return 0.5 * a * a * (1.0 + b * b);
}
fn node_fresnel(ior: f32, n: vec3f, out: ptr<function, f32>) {
    let eta = max(ior, 0.00001);
    *out = fresnel_cos(dot(sd.v, normalize(n)), select(1.0 / eta, eta, sd.front));
}
fn node_layer_weight(blend: f32, n_in: vec3f, fresnel: ptr<function, f32>, facing: ptr<function, f32>) {
    let n = normalize(n_in);
    let eta = max(1.0 - blend, 0.00001);
    *fresnel = fresnel_cos(dot(sd.v, n), select(eta, 1.0 / eta, sd.front));
    var f = abs(dot(sd.v, n));
    if (blend != 0.5) {
        let b = clamp(blend, 0.0, 0.99999);
        f = pow(f, select(0.5 / (1.0 - b), 2.0 * b, b < 0.5));
    }
    *facing = 1.0 - f;
}
fn node_geometry(p: ptr<function, vec3f>, n: ptr<function, vec3f>, tangent: ptr<function, vec3f>, true_normal: ptr<function, vec3f>,
    incoming: ptr<function, vec3f>, parametric: ptr<function, vec3f>, backfacing: ptr<function, f32>, pointiness: ptr<function, f32>, island: ptr<function, f32>) {
    *p = sd.p;
    *n = sd.n;
    *tangent = vec3f(0.0);
    *true_normal = sd.ng;
    *incoming = sd.v;
    *parametric = vec3f(0.0);
    *backfacing = select(1.0, 0.0, sd.front);
    *pointiness = 0.5;
    *island = 0.0;
}
fn node_object_info(location: ptr<function, vec3f>, color: ptr<function, vec3f>, alpha: ptr<function, f32>, index: ptr<function, f32>,
    material: ptr<function, f32>, random: ptr<function, f32>) {
    let ob = objects[sd.object];
    *location = ob.model[3].xyz;
    *color = ob.color.rgb;
    *alpha = ob.color.a;
    *index = f32(ob.info.w);
    *material = f32(sd.material);
    *random = ob.extra.x;
}
// --- Bump and normal maps: gpu_shader_material_bump, _normal_map and _tangent.

// A value as it is a part of a pixel to the right (1) or above (2). Rows go down here.
fn beside_wide(v: vec3f, way: i32, width: f32) -> vec3f {
    let x = dpdx(v);
    let y = -dpdy(v);
    return v + select(y, x, way == 1) * width;
}
fn beside_one(v: f32, way: i32, width: f32) -> f32 {
    let x = dpdx(v);
    let y = -dpdy(v);
    return v + select(y, x, way == 1) * width;
}
fn node_same(v: vec3f, out: ptr<function, vec3f>) { *out = v; }
fn node_bump(strength: f32, distance_in: f32, width: f32, n_in: vec3f, height: f32, right: f32, above: f32, invert: f32, out: ptr<function, vec3f>) {
    let n = normalize(n_in);
    let distance = distance_in * select(-invert, invert, sd.front);
    let x = dpdx(sd.p);
    let y = -dpdy(sd.p);
    let rx = cross(y, n);
    let ry = cross(n, x);
    let det = dot(x, rx);
    let slope = (right - height) * rx + (above - height) * ry;
    *out = normalize(mix(n, normalize(width * abs(det) * n - distance * sign(det) * slope), max(strength, 0.0)));
}
fn to_world_normal(v: vec3f) -> vec3f {
    let ob = objects[sd.object];
    return ob.normal0.xyz * v.x + ob.normal1.xyz * v.y + ob.normal2.xyz * v.z;
}
fn node_normal_map(t_in: vec4f, flip: f32, strength: f32, color: vec3f, out: ptr<function, vec3f>) {
    if (all(t_in.xyz == vec3f(0.0))) { *out = sd.ni; return; }
    let ob = objects[sd.object];
    let side = select(-1.0, 1.0, sd.front);
    // As long as it was between the corners.
    let t = normalize(to_world_normal(t_in.xyz)) * length(t_in.xyz) * side;
    var b = t_in.w * side * cross(sd.ni, t);
    if (dot(cross(ob.model[0].xyz, ob.model[1].xyz), ob.model[2].xyz) < 0.0) { b = -b; }
    var c = 2.0 * color - 1.0;
    c = vec3f(c.x * strength, c.y * flip * strength, mix(1.0, c.z, saturate(strength)));
    *out = normalize(c.x * t + c.y * b + c.z * sd.ni);
}
// space: 1 object, 2 world, 3 and 4 the same as Blender's old renderer baked them.
fn node_normal_map_other(space: i32, flip: f32, strength: f32, color: vec3f, out: ptr<function, vec3f>) {
    var c = 2.0 * color - 1.0;
    if (space > 2) { c = vec3f(2.0, -2.0, -2.0) * color - 1.0; }
    c.y *= flip;
    if (space == 1 || space == 3) { c = to_world_normal(c); }
    *out = normalize(mix(sd.n, c, max(0.0, strength)));
}
fn node_tangent_map(t: vec4f, out: ptr<function, vec3f>) { *out = normalize(to_world_normal(t.xyz)); }
fn node_tangent(axis: i32, out: ptr<function, vec3f>) {
    let o = sd.orco;
    var t = vec3f(-0.5 * o.y + 0.25, 0.5 * o.x - 0.25, 0.0);
    if (axis == 0) { t = vec3f(0.0, -0.5 * o.z + 0.25, 0.5 * o.y - 0.25); }
    else if (axis == 1) { t = vec3f(-0.5 * o.z + 0.25, 0.0, 0.5 * o.x - 0.25); }
    t = (objects[sd.object].model * vec4f(t, 0.0)).xyz;
    *out = cross(sd.n, normalize(cross(t, sd.n)));
}
fn node_vertex_color(c: vec4f, color: ptr<function, vec3f>, alpha: ptr<function, f32>) { *color = c.rgb; *alpha = c.a; }

fn to_gray(c: vec3f) -> f32 { return dot(c, vec3f(0.2126390059, 0.7151686788, 0.0721923154)); }
fn to_average(v: vec3f) -> f32 { return sum3(v) / 3.0; }

// --- Images: gpu_shader_material_tex_image and _tex_environment.

// `texture_lod_bias` of the film: samples move within the pixel, so each may be sharper.
const LOD_SCALE = 1.0 / 1.5;
fn image_cubic(tex: texture_2d<f32>, s: sampler, co: vec2f) -> vec4f {
    let size = vec2f(textureDimensions(tex));
    let at = co * size;
    let c = floor(at - 0.5) + 0.5;
    let f = at - c;
    let f2 = f * f;
    let f3 = f2 * f;
    let w3 = f3 / 6.0;
    let w0 = -w3 + f2 * 0.5 - f * 0.5 + 1.0 / 6.0;
    let w1 = f3 * 0.5 - f2 + 2.0 / 3.0;
    let w2 = 1.0 - w0 - w1 - w3;
    let sa = w0 + w1;
    let sb = w2 + w3;
    let a = (c - 1.0 + w1 / sa) / size;
    let b = (c + 1.0 + w3 / sb) / size;
    return textureSampleLevel(tex, s, a, 0.0) * sa.x * sa.y + textureSampleLevel(tex, s, vec2f(b.x, a.y), 0.0) * sb.x * sa.y
        + textureSampleLevel(tex, s, vec2f(a.x, b.y), 0.0) * sa.x * sb.y + textureSampleLevel(tex, s, b, 0.0) * sb.x * sb.y;
}
// filter: 0 closest, 1 linear, 2 cubic. A cut image has nothing around it.
fn image_at(tex: texture_2d<f32>, s: sampler, co: vec2f, dx: vec2f, dy: vec2f, kind: i32, cut: i32) -> vec4f {
    var c: vec4f;
    if (kind == 2) { c = image_cubic(tex, s, co); }
    else if (kind == 1) { c = textureSampleGrad(tex, s, co, dx, dy); }
    else { c = textureSampleLevel(tex, s, co, 0.0); }
    if (cut != 0) {
        if (kind == 0) { return select(vec4f(0.0), c, all(co >= vec2f(0.0)) && all(co < vec2f(1.0))); }
        let edge = saturate((0.5 - abs(co - 0.5)) * vec2f(textureDimensions(tex)) + 0.5);
        c *= edge.x * edge.y;
    }
    return c;
}
fn around(x: f32, y: f32) -> f32 { return (1.0 - atan2(x, y) / PI) * 0.5; }
fn node_image(co: vec3f, tex: texture_2d<f32>, s: sampler, shape: i32, kind: i32, cut: i32, blend: f32, uses_alpha: i32, info: f32, color: ptr<function, vec3f>, alpha: ptr<function, f32>) {
    let dx = dpdx(co);
    let dy = dpdy(co);
    var c: vec4f;
    if (shape == 1) {
        let ob = objects[sd.object];
        let n = normalize_or(vec3f(dot(ob.model[0].xyz, sd.n), dot(ob.model[1].xyz, sd.n), dot(ob.model[2].xyz, sd.n)), vec3f(0.0));
        let fx = select(co.y, 1.0 - co.y, n.x < 0.0);
        let fy = select(co.x, 1.0 - co.x, n.y > 0.0);
        let fz = select(co.y, 1.0 - co.y, n.z > 0.0);
        let a = abs(n) / sum3(abs(n));
        let limit = 0.5 + 0.5 * blend;
        var w = saturate((a / (a.xyx + a.yzz) - 0.5 * (1.0 - blend)) / max(1e-8, blend));
        if (a.z < (1.0 - limit) * (a.y + a.x)) { w.z = 0.0; w.y = 1.0 - w.x; }
        else if (a.x < (1.0 - limit) * (a.y + a.z)) { w.x = 0.0; w.z = 1.0 - w.y; }
        else if (a.y < (1.0 - limit) * (a.x + a.z)) { w.y = 0.0; w.x = 1.0 - w.z; }
        else { w = ((2.0 - limit) * a + (limit - 1.0)) / max(1e-8, blend); }
        c = image_at(tex, s, vec2f(fx, co.z), dx.yz, dy.yz, kind, cut) * w.x + image_at(tex, s, vec2f(fy, co.z), dx.xz, dy.xz, kind, cut) * w.y
            + image_at(tex, s, vec2f(fz, co.x), dx.yx, dy.yx, kind, cut) * w.z;
    } else if (shape == 0) { c = image_at(tex, s, co.xy, dx.xy * LOD_SCALE, dy.xy * LOD_SCALE, kind, cut); }
    else {
        // No mipmaps: their size jumps where the picture closes.
        let q = co * 2.0 - 1.0;
        var uv = vec2f(0.0);
        if (shape == 2) {
            let l = length(q);
            if (l > 0.0) { uv = vec2f(select(around(q.x, q.y), 0.0, q.x == 0.0 && q.y == 0.0), 1.0 - acos(clamp(q.z / l, -1.0, 1.0)) / PI); }
        } else {
            let l = length(q.xy);
            uv.y = (q.z + 1.0) * 0.5;
            if (l > 0.0) { uv.x = around(q.x / l, q.y / l); } else { uv.y = 0.0; }
        }
        c = image_at(tex, s, uv, vec2f(0.0), vec2f(0.0), kind, cut);
    }
    *alpha = c.a;
    if (info < 0.5) { if (uses_alpha == 0) { c = vec4f(c.rgb * c.a, c.a); } }
    else if (info < 1.5) { if (uses_alpha != 0 && c.a != 0.0) { c = vec4f(c.rgb / c.a, c.a); } }
    *color = c.rgb;
}
fn node_no_image(color: ptr<function, vec3f>, alpha: ptr<function, f32>) { *color = vec3f(0.0); *alpha = 1.0; }
fn node_no_environment(color: ptr<function, vec3f>) { *color = vec3f(1.0, 0.0, 1.0); }
fn node_environment(co: vec3f, tex: texture_2d<f32>, s: sampler, shape: i32, kind: i32, uses_alpha: i32, info: f32, color: ptr<function, vec3f>) {
    var d = normalize_or(co, vec3f(0.0));
    var uv = vec2f(0.0);
    var dx = vec2f(0.0);
    var dy = vec2f(0.0);
    if (shape == 0) {
        if (d.x != 0.0 && d.y != 0.0) { uv = vec2f(-atan2(d.y, d.x) / (2.0 * PI) + 0.5, atan2(d.z, length(d.xy)) / PI + 0.5); }
        let half_texel = 0.5 / f32(textureDimensions(tex).y);
        if (kind != 2) { uv.y = clamp(uv.y, half_texel, 1.0 - half_texel); }
    } else {
        d.y -= 1.0;
        d /= max(1e-8, 2.0 * sqrt(max(-0.5 * d.y, 0.0)));
        uv = 0.5 * d.xz + 0.5;
        dx = dpdx(uv) * LOD_SCALE;
        dy = dpdy(uv) * LOD_SCALE;
    }
    let c = image_at(tex, s, uv, dx, dy, kind, 0);
    *color = select(c.rgb, c.rgb * c.a, info < 0.5);
}
fn node_uv_map(co: vec3f, uv: ptr<function, vec3f>) { *uv = co; }
fn node_attribute(v: vec4f, color: ptr<function, vec3f>, vector: ptr<function, vec3f>, fac: ptr<function, f32>, alpha: ptr<function, f32>) {
    *color = v.xyz;
    *vector = v.xyz;
    *fac = sum3(v.xyz) / 3.0;
    *alpha = v.w;
}

// Every material has the same bindings, whatever it reads.
fn touch_images() {
    let o = vec2f(0.0);
    _ = textureSampleLevel(image_a, smp_repeat, o, 0.0); _ = textureSampleLevel(image_b, smp_mirror, o, 0.0);
    _ = textureSampleLevel(image_c, smp_near, o, 0.0); _ = textureSampleLevel(image_d, smp_near_repeat, o, 0.0);
    _ = textureSampleLevel(image_e, smp_near_mirror, o, 0.0); _ = textureSampleLevel(image_f, smp_repeat, o, 0.0);
    _ = textureSampleLevel(image_g, smp_repeat, o, 0.0);
}
// NODETREE
fn nodetree() { touch_images(); _ = params[0]; _ = objects[0].color; _ = textureSampleLevel(util_tx, smp, vec2f(0.0), 0, 0.0); _ = u.size; sd.emission = vec3f(0.8); }

// --- Vertices and pixels.

struct V {
    @builtin(position) pos: vec4f,
    @location(0) world: vec3f,
    @location(1) normal: vec3f,
    @location(2) @interpolate(flat) ids: vec2u,
    @location(3) local: vec3f,
    @location(4) layer_a: vec4f,
    @location(5) layer_b: vec4f,
    @location(6) layer_c: vec4f,
    @location(7) layer_d: vec4f,
}
fn unpack_normal(v: u32) -> vec3f {
    return max(vec3f(vec3i(i32(v << 22u) >> 22u, i32(v << 12u) >> 22u, i32(v << 2u) >> 22u)) / 511.0, vec3f(-1.0));
}
fn layer(place: f32, corner: u32) -> vec4f {
    if (place < 0.0) { return vec4f(0.0); }
    return layers[u32(place) + corner];
}
@vertex fn vs(@builtin(vertex_index) i: u32, @builtin(instance_index) o: u32) -> V {
    let c = corners[i];
    let model = objects[o].model;
    let n = unpack_normal(c.y);
    var out: V;
    out.local = vec3f(positions[3u * c.x], positions[3u * c.x + 1u], positions[3u * c.x + 2u]);
    out.world = (model * vec4f(out.local, 1.0)).xyz;
    out.pos = to_clip(u.winmat * (u.viewmat * vec4f(out.world, 1.0)));
    out.normal = objects[o].normal0.xyz * n.x + objects[o].normal1.xyz * n.y + objects[o].normal2.xyz * n.z;
    out.layer_a = layer(places.x, i);
    out.layer_b = layer(places.y, i);
    out.layer_c = layer(places.z, i);
    out.layer_d = layer(places.w, i);
    out.ids = vec2u(o, min(c.z, objects[o].info.z - 1u) + objects[o].info.y);
    return out;
}

struct GBuffer {
    @location(0) emit: vec4f,
    @location(1) bin0: vec4f,
    @location(2) bin1: vec4f,
    @location(3) bin2: vec4f,
    @location(4) normals: vec4f,
    @location(5) extra: vec4f,
    @location(6) kinds: u32,
}
fn start(p: vec3f, n: vec3f, front: bool, noise: vec4f) {
    // The same bindings whatever the material uses.
    touch_images();
    _ = params[0];
    _ = objects[0].extra;
    _ = textureSampleLevel(util_tx, smp, vec2f(0.0), 0, 0.0);
    sd.p = p;
    sd.v = incident(p);
    sd.front = front;
    sd.ray = i32(u.ray.x);
    sd.ni = n;
    sd.n = n;
    let r = fract(noise.x + u.rng.x);
    for (var k = 0u; k < 3u; k++) { sd.bins[k].rand = r; }
    sd.odd = true;
}
fn pcg_one(x: u32) -> u32 {
    let state = x * 747796405u + 2891336453u;
    let word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
fn pcg_of(v: vec3f) -> f32 {
    let a = bitcast<vec3u>(v);
    return f32(pcg_one(pcg_one(pcg_one(a.x) + a.y) + a.z)) / 4294967296.0;
}
// How see-through a point must be to be left out of this sample: noise that sticks to the world and is
// finer than a pixel (eevee_transparency.bsl.hh), so that things behind each other choose on their own.
fn alpha_threshold(p: vec3f, slope: f32) -> f32 {
    let scale = log2(1.0 / (0.1 * slope));
    let k = fract(scale);
    let x = mix(pcg_of(floor(exp2(floor(scale)) * p)), pcg_of(floor(exp2(ceil(scale)) * p)), k);
    let a = min(k, 1.0 - k);
    let b = 1.0 - a;
    var t = (x - 0.5 * a) / b;
    if (x >= b) { t = 1.0 - sq(1.0 - x) / (2.0 * a * b); }
    else if (x < a) { t = x * x / (2.0 * a * b); }
    return clamp(fract(t + u.rng.y), 1e-6, 1.0);
}
@fragment fn fs(v: V, @builtin(front_facing) facing: bool) -> GBuffer {
    let mirrored = (objects[v.ids.x].info.x & 8u) != 0u;
    let front = facing != mirrored;
    let noise = blue_noise(v.pos.xy);
    var n = normalize(v.normal);
    if (!front) { n = -n; }
    // Across the pixel, up being the way the picture goes, so that it points out of the front.
    let across = dpdx(v.world);
    let down = dpdy(v.world);
    let ng = normalize(cross(down, across));
    start(v.world, n, front, noise);
    sd.ng = ng;
    sd.object = v.ids.x;
    sd.layer_a = v.layer_a;
    sd.layer_b = v.layer_b;
    sd.layer_c = v.layer_c;
    sd.layer_d = v.layer_d;
    sd.orco = 0.5 + 0.5 * safe_div3(v.local - objects[v.ids.x].space.xyz, objects[v.ids.x].span.xyz);
    nodetree();
    let holdout = saturate(sd.holdout);
    let clear = to_average(sd.transmittance);
    if (clear > 0.0) { if (clear > alpha_threshold(sd.p, max(length(across), length(down)))) { discard; } }
    var out: GBuffer;
    out.emit = vec4f(sd.emission, holdout);
    // A pixel that is there stands for all that is not see-through.
    let scale = 1.0 / max(1.0 - saturate(to_average(sd.transmittance)), 1e-5);
    out.emit = vec4f(out.emit.rgb * scale * (1.0 - holdout), holdout);
    var kinds = 0u;
    for (var k = 0u; k < 3u; k++) {
        if (sd.bins[k].kind == CL_NONE) { sd.bins[k].n = sd.n; continue; }
        sd.bins[k].color *= sd.bins[k].total / sd.bins[k].chosen * scale * (1.0 - holdout);
        kinds |= sd.bins[k].kind << (4u * k);
    }
    out.bin0 = vec4f(sd.bins[0].color, sd.bins[0].data.x);
    out.bin1 = vec4f(sd.bins[1].color, sd.bins[1].data.x);
    out.bin2 = vec4f(sd.bins[2].color, sd.bins[2].data.x);
    out.normals = vec4f(normal_pack(sd.bins[0].n), normal_pack(sd.bins[1].n));
    out.extra = vec4f(normal_pack(sd.bins[2].n), sd.bins[0].data.yz);
    if (kinds != 0u) {
        var n0 = sd.bins[0].n;
        if ((kinds & 15u) == 0u) { n0 = select(sd.bins[1].n, sd.bins[2].n, (kinds & 240u) == 0u); }
        kinds |= face_normal_pack(ng, n0);
    }
    out.kinds = kinds;
    return out;
}

// The shadow of a material that is see-through in part: some of its points, others with each sample.
fn pcg_4d(v: vec4f) -> f32 {
    var a = bitcast<vec4u>(v) * 1664525u + 1013904223u;
    a.x += a.y * a.w; a.y += a.z * a.x; a.z += a.x * a.y; a.w += a.y * a.z;
    a ^= a >> vec4u(16u);
    a.x += a.y * a.w;
    return f32(a.x) / 4294967296.0;
}
@fragment fn fs_shadow(v: V, @builtin(front_facing) facing: bool) {
    let front = facing != ((objects[v.ids.x].info.x & 8u) != 0u);
    start(v.world, normalize(select(-v.normal, v.normal, front)), front, blue_noise(v.pos.xy));
    sd.ng = normalize(cross(dpdy(v.world), dpdx(v.world)));
    sd.object = v.ids.x;
    sd.layer_a = v.layer_a;
    sd.layer_b = v.layer_b;
    sd.layer_c = v.layer_c;
    sd.layer_d = v.layer_d;
    sd.orco = 0.5 + 0.5 * safe_div3(v.local - objects[v.ids.x].space.xyz, objects[v.ids.x].span.xyz);
    nodetree();
    if (to_average(sd.transmittance) > pcg_4d(vec4f(sd.p, u.rng.y))) { discard; }
}

// The world seen by the camera: a triangle behind everything.
@vertex fn vs_world(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f { return fullscreen(i); }
fn world_color(dir: vec3f) -> vec4f {
    start(dir, -dir, true, vec4f(0.0));
    sd.v = -dir;
    sd.ng = -dir;
    sd.orco = dir;
    nodetree();
    return vec4f(sd.emission * (1.0 - saturate(sd.holdout)), saturate(sd.holdout));
}
@fragment fn fs_world(@builtin(position) frag: vec4f) -> GBuffer {
    let at = screen_to_world(frag.xy, 1.0);
    let c = world_color(-incident(at));
    var out: GBuffer;
    out.emit = vec4f(clamp_brightness(c.rgb, 65504.0) * u.world.y, 1.0 - (1.0 - c.a) * u.world.y);
    return out;
}
// The world as an octahedral map, before it is blurred.
@fragment fn fs_probe(@builtin(position) frag: vec4f) -> @location(0) vec4f {
    let dir = normalize(oct_to_direction(floor(frag.xy) / (u.world.x - 2.0)));
    return vec4f(clamp_brightness(world_color(dir).rgb, min(u.world.z, 65504.0)), 1.0);
}
