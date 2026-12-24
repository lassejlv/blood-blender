// SPDX-License-Identifier: GPL-3.0-or-later
//
// In front of every shader file. Clip space is OpenGL's, as in Blender, until `clip()` turns it into
// WebGPU's; pixel coordinates in `px()` start at the bottom left, as in Blender's shaders.
//
// Bindings mean the same everywhere: 0 the view, 1 numbers of the pass, 2 the objects,
// 3 to 7 geometry, 8 to 11 textures, 12 the sampler.

struct View {
    winmat: mat4x4f,
    viewmat: mat4x4f,
    viewinv: mat4x4f,
    wininv: mat4x4f,
    size: vec4f,  // width, height and one over each
    misc: vec4f,  // pixel_fac, ndc_offset_factor, pixel size of the interface, 1 in perspective
    clipd: vec4f, // near, far, smooth wires, user clipping enabled
    theme: array<vec4f, 40>,
    planes: array<vec4f, 6>,
}
@group(0) @binding(0) var<uniform> view: View;

// Places in View.theme, as in theme.blood. Colours are linear.
const WIRE = 0u;            const WIRE_EDIT = 1u;       const ACTIVE = 2u;         const SELECT = 3u;
const TRANSFORM = 4u;       const VERT = 5u;            const VERT_SELECT = 6u;    const EDIT_ACTIVE = 7u;
const EDGE_SELECT = 8u;     const EDGE_MODE_SELECT = 9u; const SEAM = 10u;         const SHARP = 11u;
const CREASE = 12u;         const BWEIGHT = 13u;        const FACE = 14u;          const FACE_SELECT = 15u;
const FACE_MODE_SELECT = 16u; const FACE_BACK = 17u;    const FACE_FRONT = 18u;    const NORMAL = 19u;
const VNORMAL = 20u;        const LNORMAL = 21u;        const FACEDOT = 22u;       const DESELECT = 23u;
const OUTLINE = 24u;        const BACKGROUND = 25u;     const BACKGROUND_GRAD = 26u; const EDIT_MIDDLE = 27u;
const GRID = 28u;           const GRID_EMPHASIS = 29u;  const AXIS_X = 30u;        const AXIS_Y = 31u;
const AXIS_Z = 32u;         const LIGHT = 33u;          const CAMERA = 34u;        const EMPTY = 35u;
const SIZES = 36u;          const TEXT = 37u;           const TEXT_HI = 38u;       const CLIP_BORDER = 39u;

struct Object {
    model: mat4x4f,
    normal0: vec4f, normal1: vec4f, normal2: vec4f, // columns of the inverse transpose
    color: vec4f,
    info: vec4u,  // flags, id, first material, materials
    extra: vec4f, // random number
}
const OB_SELECTED = 1u; const OB_ACTIVE = 2u; const OB_TRANSFORM = 4u;
const OB_MIRRORED = 8u; // its matrix turns faces around

fn is_persp() -> bool { return view.misc.w != 0.0; }
fn clipped(world: vec3f) -> bool {
    if (view.clipd.w == 0.0) { return false; }
    for (var i = 0u; i < 6u; i++) {
        if (dot(view.planes[i], vec4f(world, 1.0)) < 0.0) { return true; }
    }
    return false;
}
fn clip(p: vec4f) -> vec4f { return vec4f(p.xy, (p.z + p.w) * 0.5, p.w); }
fn to_view(ob: mat4x4f, p: vec3f) -> vec3f { return (view.viewmat * (ob * vec4f(p, 1.0))).xyz; }
fn normal_to_world(ob: Object, n: vec3f) -> vec3f { return ob.normal0.xyz * n.x + ob.normal1.xyz * n.y + ob.normal2.xyz * n.z; }
fn world_to_view_dir(n: vec3f) -> vec3f { return (view.viewmat * vec4f(n, 0.0)).xyz; }
fn px(frag: vec4f) -> vec2f { return vec2f(frag.x, view.size.y - frag.y); }
fn screen_of(p: vec4f) -> vec2f { return (p.xy / p.w * 0.5 + 0.5) * view.size.xy; }
fn no_vertex() -> vec4f { return vec4f(0.0, 0.0, -2.0, 1.0); }

// 10 bits a component, as Blender packs normals for the GPU.
fn unpack_normal(v: u32) -> vec3f {
    let i = vec3i(i32(v << 22u) >> 22u, i32(v << 12u) >> 22u, i32(v << 2u) >> 22u);
    return max(vec3f(i) / 511.0, vec3f(-1.0));
}

// overlay_line_packing.bsl.hh: a line's direction and distance from the pixel, for the
// antialiasing pass.
fn pack_line(frag: vec2f, start: vec2f, pos: vec2f) -> vec4f {
    var edge = start - pos;
    let len = length(edge);
    if (len <= 0.0) { return vec4f(0.0, 0.5, 0.0, 1.0); }
    edge /= len;
    var perp = vec2f(-edge.y, edge.x);
    if (perp.y < 0.0) { perp = -perp; }
    return vec4f(perp.x * 0.5 + 0.5, dot(perp, frag - start) * 0.4 + 0.5, 0.0, 1.0);
}
const LINE_NO_AA = vec4f(0.0, 1.0, 0.0, 1.0);
// Leaves what a blended target holds.
const LINE_NONE = vec4f(0.0);
const LINE_SMOOTH_START = 0.5 - 0.5641895835477563 * 1.05;
const LINE_SMOOTH_END = 0.5 + 0.5641895835477563 * 1.05;

fn fullscreen(i: u32) -> vec4f { return vec4f(f32((i & 1u) << 2u) - 1.0, f32((i & 2u) << 1u) - 1.0, 0.0, 1.0); }
