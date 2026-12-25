// SPDX-License-Identifier: GPL-3.0-or-later
//
// vp_gpu.h over wgpu-native v29 (Vulkan). See there for what each function promises.
#define _POSIX_C_SOURCE 200809L
#include "vp_gpu.h"
#include <stdatomic.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

// Without the headers the package still builds and tests that need no GPU still run: opening fails.
#if defined(__has_include)
#  if __has_include(<webgpu/webgpu.h>) && __has_include(<webgpu/wgpu.h>)
#    define VP_HAS_WGPU 1
#  endif
#endif

#ifdef VP_HAS_WGPU
#include <webgpu/webgpu.h>
#include <webgpu/wgpu.h>
#include "vp_shaders.h"

// Names the library in the object file, only when its headers are here, so that a machine without it
// links as well (package.blood lists it as optional).
__asm__(".section .deplibs,\"MS\",%0x6fff4c04,1\n.asciz \"wgpu_native\"\n.previous");

#define GROUPS 512u

typedef struct { WGPUBuffer buf; uint64_t size; } Buffer;
typedef struct { WGPUTexture tex; WGPUTextureView view; uint32_t w, h, layers, format, kind, mip, layer; } Texture; // mip and layer: where a view starts
typedef struct { WGPURenderPipeline pso; WGPUComputePipeline cso; WGPUBindGroupLayout layout; uint32_t mask; uint64_t id; } Pipeline;

typedef enum { SLOT_NONE, SLOT_BUFFER, SLOT_TEXTURE, SLOT_SAMPLER, SLOT_BYTES } SlotKind;
typedef struct { uint64_t kind, res, offset, size; } Slot;
typedef struct { uint64_t pipeline; Slot slots[VP_SLOTS]; WGPUBindGroup group; } Group;

typedef struct {
    WGPUInstance instance;
    WGPUAdapter  adapter;
    WGPUDevice   device;
    WGPUQueue    queue;
    bool         lent;
    WGPUSampler  linear, samplers[16];
    WGPUCommandEncoder    enc;
    WGPURenderPassEncoder pass;
    WGPUComputePassEncoder compute;
    Pipeline    *pipeline;
    Slot         slots[VP_SLOTS];
    bool         dirty;
    uint64_t     next_id;
    Group       *groups;
    uint32_t     group_count;
    // The uniforms of the frame being recorded, sent in one write when it is submitted.
    WGPUBuffer   uni_buf;
    uint64_t     uni_cap, uni_len;
    uint8_t     *uni;
    WGPUBuffer   read_buf;
    uint64_t     read_cap;
    char         name[160];
    char         error[2048];
} Gpu;

static void bind(Gpu *g);
static Gpu *at(uint64_t h) { return (Gpu *)(uintptr_t)h; }
#define PTR(T, h) ((T *)(uintptr_t)(h))
#define HANDLE(p) ((uint64_t)(uintptr_t)(p))

static WGPUStringView text(const char *s) { return (WGPUStringView){ s, s ? strlen(s) : 0 }; }

static void note(Gpu *g, const char *what, WGPUStringView m) {
    if (g->error[0]) return;
    snprintf(g->error, sizeof(g->error), "%s: %.*s", what, m.data ? (int)(m.length == WGPU_STRLEN ? strlen(m.data) : m.length) : 0, m.data ? m.data : "");
}
static void on_error(WGPUDevice const *d, WGPUErrorType type, WGPUStringView m, void *u1, void *u2) {
    (void)d; (void)type; (void)u2;
    note(u1, "wgpu", m);
}

typedef struct { void *got; atomic_bool done; } Wait;
static void on_adapter(WGPURequestAdapterStatus st, WGPUAdapter a, WGPUStringView m, void *u1, void *u2) {
    (void)m; (void)u2;
    Wait *w = u1;
    if (st == WGPURequestAdapterStatus_Success) w->got = a;
    atomic_store(&w->done, true);
}
static void on_device(WGPURequestDeviceStatus st, WGPUDevice d, WGPUStringView m, void *u1, void *u2) {
    Wait *w = u1;
    if (st == WGPURequestDeviceStatus_Success) w->got = d; else note(u2, "no device", m);
    atomic_store(&w->done, true);
}
static void wait_for(Gpu *g, Wait *w) {
    for (int i = 0; i < 10000 && !atomic_load(&w->done); i++) {
        wgpuInstanceProcessEvents(g->instance);
        if (i > 16 && !atomic_load(&w->done)) nanosleep(&(struct timespec){ 0, 1000000 }, NULL);
    }
}

static WGPUTextureFormat format_of(uint32_t f) {
    switch (f) {
        case VP_FMT_RGBA8:    return WGPUTextureFormat_RGBA8Unorm;
        case VP_FMT_RGBA16F:  return WGPUTextureFormat_RGBA16Float;
        case VP_FMT_RG16F:    return WGPUTextureFormat_RG16Float;
        case VP_FMT_R32U:     return WGPUTextureFormat_R32Uint;
        case VP_FMT_DEPTH32F: return WGPUTextureFormat_Depth32Float;
        case VP_FMT_R16F:     return WGPUTextureFormat_R16Float;
        case VP_FMT_RG8:      return WGPUTextureFormat_RG8Unorm;
        case VP_FMT_R8:       return WGPUTextureFormat_R8Unorm;
        case VP_FMT_RGBA32F:  return WGPUTextureFormat_RGBA32Float;
        case VP_FMT_R32F:     return WGPUTextureFormat_R32Float;
        case VP_FMT_RGB10A2:  return WGPUTextureFormat_RGB10A2Unorm;
        case VP_FMT_RG11B10F: return WGPUTextureFormat_RG11B10Ufloat;
        case VP_FMT_RGBA8_SRGB: return WGPUTextureFormat_RGBA8UnormSrgb;
        case VP_FMT_RG32U:    return WGPUTextureFormat_RG32Uint;
        default:              return WGPUTextureFormat_Undefined;
    }
}
static uint32_t texel_bytes(uint32_t f) {
    switch (f) {
        case VP_FMT_RGBA16F: case VP_FMT_RG32U: return 8;
        case VP_FMT_RGBA32F: return 16;
        case VP_FMT_R16F: case VP_FMT_RG8: return 2;
        case VP_FMT_R8: return 1;
        default: return 4;
    }
}

uint64_t vp_gpu_open(uint64_t device, uint64_t queue) {
    Gpu *g = calloc(1, sizeof(Gpu));
    if (!g) return 0;
    g->groups = calloc(GROUPS, sizeof(Group));
    if (device && queue) {
        g->lent = true;
        g->device = (WGPUDevice)(uintptr_t)device;
        g->queue = (WGPUQueue)(uintptr_t)queue;
        wgpuDeviceAddRef(g->device);
        wgpuQueueAddRef(g->queue);
        // wgpu-native cannot name the adapter of a device.
        snprintf(g->name, sizeof(g->name), "the window's GPU");
    } else {
        WGPUInstanceDescriptor id = WGPU_INSTANCE_DESCRIPTOR_INIT;
        g->instance = wgpuCreateInstance(&id);
        if (!g->instance) { vp_gpu_close(HANDLE(g)); return 0; }
        WGPURequestAdapterOptions ao = WGPU_REQUEST_ADAPTER_OPTIONS_INIT;
        ao.backendType = WGPUBackendType_Vulkan;
        ao.powerPreference = WGPUPowerPreference_HighPerformance;
        // Kept on the heap: a driver that answers after the wait gave up must not write to the stack.
        Wait *w = calloc(1, sizeof(Wait));
        WGPURequestAdapterCallbackInfo ac = WGPU_REQUEST_ADAPTER_CALLBACK_INFO_INIT;
        ac.mode = WGPUCallbackMode_AllowSpontaneous;
        ac.callback = on_adapter;
        ac.userdata1 = w;
        wgpuInstanceRequestAdapter(g->instance, &ao, ac);
        wait_for(g, w);
        g->adapter = w->got;
        if (!g->adapter) { vp_gpu_close(HANDLE(g)); return 0; }
        WGPUAdapterInfo info = WGPU_ADAPTER_INFO_INIT;
        if (wgpuAdapterGetInfo(g->adapter, &info) == WGPUStatus_Success) {
            snprintf(g->name, sizeof(g->name), "%.*s%s", (int)info.device.length, info.device.data ? info.device.data : "",
                info.adapterType == WGPUAdapterType_CPU ? " (software)" : "");
            wgpuAdapterInfoFreeMembers(info);
        }
        WGPUDeviceDescriptor dd = WGPU_DEVICE_DESCRIPTOR_INIT;
        WGPULimits limits = WGPU_LIMITS_INIT;
        if (wgpuAdapterGetLimits(g->adapter, &limits) == WGPUStatus_Success) dd.requiredLimits = &limits;
        dd.uncapturedErrorCallbackInfo.callback = on_error;
        dd.uncapturedErrorCallbackInfo.userdata1 = g;
        w = calloc(1, sizeof(Wait));
        WGPURequestDeviceCallbackInfo dc = WGPU_REQUEST_DEVICE_CALLBACK_INFO_INIT;
        dc.mode = WGPUCallbackMode_AllowSpontaneous;
        dc.callback = on_device;
        dc.userdata1 = w;
        dc.userdata2 = g;
        wgpuAdapterRequestDevice(g->adapter, &dd, dc);
        wait_for(g, w);
        g->device = w->got;
        if (!g->device) { vp_gpu_close(HANDLE(g)); return 0; }
        g->queue = wgpuDeviceGetQueue(g->device);
    }
    WGPUSamplerDescriptor sd = WGPU_SAMPLER_DESCRIPTOR_INIT;
    sd.magFilter = sd.minFilter = WGPUFilterMode_Linear;
    g->linear = wgpuDeviceCreateSampler(g->device, &sd);
    return HANDLE(g);
}

static void drop_groups(Gpu *g) {
    for (uint32_t i = 0; i < GROUPS; i++) if (g->groups[i].group) wgpuBindGroupRelease(g->groups[i].group);
    memset(g->groups, 0, GROUPS * sizeof(Group));
    g->group_count = 0;
}

void vp_gpu_close(uint64_t h) {
    Gpu *g = at(h);
    if (!g) return;
    if (g->device) wgpuDevicePoll(g->device, true, NULL);
    if (g->groups) drop_groups(g);
    if (g->uni_buf) wgpuBufferRelease(g->uni_buf);
    if (g->read_buf) wgpuBufferRelease(g->read_buf);
    if (g->linear) wgpuSamplerRelease(g->linear);
    for (int i = 0; i < 16; i++) if (g->samplers[i]) wgpuSamplerRelease(g->samplers[i]);
    if (g->queue) wgpuQueueRelease(g->queue);
    if (g->device) wgpuDeviceRelease(g->device);
    if (g->adapter) wgpuAdapterRelease(g->adapter);
    if (g->instance) wgpuInstanceRelease(g->instance);
    free(g->uni);
    free(g->groups);
    free(g);
}

static uint64_t put(uint8_t *out, size_t cap, const char *s) {
    size_t n = strlen(s);
    if (n > cap) n = cap;
    memcpy(out, s, n);
    return n;
}
uint64_t vp_gpu_describe(uint64_t h, uint8_t *out, size_t cap) { return h ? put(out, cap, at(h)->name) : 0; }
uint64_t vp_gpu_error(uint64_t h, uint8_t *out, size_t cap) {
    if (!h) return 0;
    uint64_t n = put(out, cap, at(h)->error);
    at(h)->error[0] = 0;
    return n;
}

uint64_t vp_buffer_new(uint64_t h, uint64_t size, uint32_t usage) {
    Gpu *g = at(h);
    if (!g) return 0;
    WGPUBufferDescriptor bd = WGPU_BUFFER_DESCRIPTOR_INIT;
    bd.size = size < 16 ? 16 : (size + 3) & ~3uLL;
    bd.usage = WGPUBufferUsage_CopyDst | WGPUBufferUsage_CopySrc;
    if (usage & VP_BUF_STORAGE) bd.usage |= WGPUBufferUsage_Storage;
    if (usage & VP_BUF_INDEX) bd.usage |= WGPUBufferUsage_Index;
    if (usage & VP_BUF_UNIFORM) bd.usage |= WGPUBufferUsage_Uniform;
    Buffer *b = calloc(1, sizeof(Buffer));
    if (!b) return 0;
    b->buf = wgpuDeviceCreateBuffer(g->device, &bd);
    b->size = bd.size;
    if (!b->buf) { free(b); return 0; }
    return HANDLE(b);
}
uint32_t vp_buffer_write(uint64_t h, uint64_t buf, uint64_t offset, const uint8_t *bytes, size_t len) {
    Buffer *b = PTR(Buffer, buf);
    if (!h || !b || (offset & 3) || offset + len > b->size) return 0;
    size_t whole = len & ~(size_t)3;
    if (whole) wgpuQueueWriteBuffer(at(h)->queue, b->buf, offset, bytes, whole);
    if (len != whole) {
        uint8_t last[4] = { 0 };
        memcpy(last, bytes + whole, len - whole);
        wgpuQueueWriteBuffer(at(h)->queue, b->buf, offset + whole, last, 4);
    }
    return 1;
}
uint64_t vp_buffer_size(uint64_t buf) { return buf ? PTR(Buffer, buf)->size : 0; }
void vp_buffer_free(uint64_t h, uint64_t buf) {
    Buffer *b = PTR(Buffer, buf);
    if (!h || !b) return;
    drop_groups(at(h));
    wgpuBufferRelease(b->buf);
    free(b);
}

static uint64_t wrap(WGPUTexture tex, uint32_t kind, uint32_t w, uint32_t ht, uint32_t depth, uint32_t mip, uint32_t mips, uint32_t layer, uint32_t format) {
    Texture *t = calloc(1, sizeof(Texture));
    if (!t || !tex) { free(t); if (tex) wgpuTextureRelease(tex); return 0; }
    *t = (Texture){ .tex = tex, .w = w, .h = ht, .layers = depth, .format = format, .kind = kind };
    WGPUTextureViewDescriptor vd = WGPU_TEXTURE_VIEW_DESCRIPTOR_INIT;
    vd.format = format_of(format);
    vd.dimension = kind == VP_KIND_ARRAY ? WGPUTextureViewDimension_2DArray : kind == VP_KIND_3D ? WGPUTextureViewDimension_3D
        : kind == VP_KIND_CUBE ? WGPUTextureViewDimension_Cube : WGPUTextureViewDimension_2D;
    vd.baseMipLevel = mip;
    vd.mipLevelCount = mips;
    vd.baseArrayLayer = kind == VP_KIND_2D ? layer : 0;
    vd.arrayLayerCount = kind == VP_KIND_ARRAY || kind == VP_KIND_CUBE ? depth : 1;
    t->view = wgpuTextureCreateView(tex, &vd);
    return HANDLE(t);
}
uint64_t vp_texture_make(uint64_t h, uint32_t kind, uint32_t w, uint32_t ht, uint32_t depth, uint32_t mips, uint32_t format, uint32_t usage) {
    Gpu *g = at(h);
    if (!g || !w || !ht || !depth || !mips || kind > VP_KIND_CUBE) return 0;
    WGPUTextureDescriptor td = WGPU_TEXTURE_DESCRIPTOR_INIT;
    td.size = (WGPUExtent3D){ w, ht, depth };
    td.dimension = kind == VP_KIND_3D ? WGPUTextureDimension_3D : WGPUTextureDimension_2D;
    td.mipLevelCount = mips;
    td.format = format_of(format);
    if (usage & VP_TEX_TARGET) td.usage |= WGPUTextureUsage_RenderAttachment;
    if (usage & VP_TEX_SAMPLED) td.usage |= WGPUTextureUsage_TextureBinding;
    if (usage & VP_TEX_COPY) td.usage |= WGPUTextureUsage_CopySrc | WGPUTextureUsage_CopyDst;
    if (usage & VP_TEX_STORAGE) td.usage |= WGPUTextureUsage_StorageBinding;
    return wrap(wgpuDeviceCreateTexture(g->device, &td), kind, w, ht, depth, 0, mips, 0, format);
}
uint64_t vp_texture_new(uint64_t h, uint32_t w, uint32_t ht, uint32_t layers, uint32_t format, uint32_t usage) {
    return vp_texture_make(h, layers ? VP_KIND_ARRAY : VP_KIND_2D, w, ht, layers ? layers : 1, 1, format, usage);
}
uint64_t vp_texture_view(uint64_t h, uint64_t tex, uint32_t kind, uint32_t mip, uint32_t layer) {
    Texture *t = PTR(Texture, tex);
    if (!h || !t) return 0;
    wgpuTextureAddRef(t->tex);
    uint32_t w = t->w >> mip, ht = t->h >> mip;
    uint64_t made = wrap(t->tex, kind, w ? w : 1, ht ? ht : 1, kind == VP_KIND_2D ? 1 : t->layers, mip, 1, layer, t->format);
    if (made) { PTR(Texture, made)->mip = mip; PTR(Texture, made)->layer = kind == VP_KIND_2D ? layer : 0; }
    return made;
}
uint32_t vp_texture_write_mip(uint64_t h, uint64_t tex, uint32_t mip, uint32_t layer, const uint8_t *bytes, size_t len) {
    Texture *t = PTR(Texture, tex);
    if (!h || !t) return 0;
    uint32_t w = t->w >> mip ? t->w >> mip : 1, ht = t->h >> mip ? t->h >> mip : 1, row = w * texel_bytes(t->format);
    if (len < (uint64_t)row * ht) return 0;
    WGPUTexelCopyTextureInfo to = WGPU_TEXEL_COPY_TEXTURE_INFO_INIT;
    to.texture = t->tex;
    to.mipLevel = mip;
    to.origin.z = layer;
    WGPUTexelCopyBufferLayout lay = { 0, row, ht };
    WGPUExtent3D ext = { w, ht, 1 };
    wgpuQueueWriteTexture(at(h)->queue, &to, bytes, (uint64_t)row * ht, &lay, &ext);
    return 1;
}
uint32_t vp_texture_write(uint64_t h, uint64_t tex, uint32_t layer, const uint8_t *bytes, size_t len) { return vp_texture_write_mip(h, tex, 0, layer, bytes, len); }
void vp_texture_free(uint64_t h, uint64_t tex) {
    Texture *t = PTR(Texture, tex);
    if (!h || !t) return;
    drop_groups(at(h));
    if (t->view) wgpuTextureViewRelease(t->view);
    wgpuTextureRelease(t->tex);
    free(t);
}
uint64_t vp_texture_native(uint64_t tex) { return tex ? HANDLE(PTR(Texture, tex)->tex) : 0; }

uint64_t vp_data(uint32_t index, uint8_t *out, size_t cap) {
    if (index >= VP_DATA_COUNT) return 0;
    size_t n = vp_data_files[index].len;
    memcpy(out, vp_data_files[index].bytes, n < cap ? n : cap);
    return n;
}

static uint64_t compile(Gpu *g, WGPUStringView code) {
    WGPUShaderSourceWGSL src = WGPU_SHADER_SOURCE_WGSL_INIT;
    src.code = code;
    WGPUShaderModuleDescriptor md = WGPU_SHADER_MODULE_DESCRIPTOR_INIT;
    md.nextInChain = &src.chain;
    WGPUShaderModule m = wgpuDeviceCreateShaderModule(g->device, &md);
    if (m && g->error[0]) { wgpuShaderModuleRelease(m); return 0; }
    return HANDLE(m);
}
uint64_t vp_shader_new(uint64_t h, uint32_t index) {
    Gpu *g = at(h);
    if (!g || index >= VP_SHADER_COUNT) return 0;
    size_t a = index == 0 ? 0 : strlen(vp_common), b = strlen(vp_shader_files[index]);
    char *all = malloc(a + b + 1);
    if (!all) return 0;
    memcpy(all, vp_common, a);
    memcpy(all + a, vp_shader_files[index], b + 1);
    uint64_t m = compile(g, text(all));
    free(all);
    return m;
}
uint64_t vp_shader_text(uint64_t h, const uint8_t *source, size_t len, const uint32_t *sizes, size_t size_count) {
    (void)sizes; (void)size_count;
    return h ? compile(at(h), (WGPUStringView){ (const char *)source, len }) : 0;
}
uint32_t vp_shader_language(void) { return 0; }
void vp_shader_free(uint64_t h, uint64_t shader) { if (h && shader) wgpuShaderModuleRelease((WGPUShaderModule)(uintptr_t)shader); }

static WGPUCompareFunction compare_of(uint32_t c) {
    switch (c) {
        case VP_CMP_LESS_EQUAL:    return WGPUCompareFunction_LessEqual;
        case VP_CMP_LESS:          return WGPUCompareFunction_Less;
        case VP_CMP_EQUAL:         return WGPUCompareFunction_Equal;
        case VP_CMP_GREATER:       return WGPUCompareFunction_Greater;
        case VP_CMP_GREATER_EQUAL: return WGPUCompareFunction_GreaterEqual;
        default:                   return WGPUCompareFunction_Always;
    }
}

uint64_t vp_pipeline_new(uint64_t h, uint64_t shader, const uint8_t *vs, size_t vs_len, const uint8_t *fs, size_t fs_len, const uint32_t *d, size_t dn) {
    Gpu *g = at(h);
    if (!g || !shader || dn < 9 || d[8] > VP_COLORS || dn < 9 + 2 * (size_t)d[8]) return 0;
    WGPUShaderModule m = (WGPUShaderModule)(uintptr_t)shader;
    WGPURenderPipelineDescriptor pd = WGPU_RENDER_PIPELINE_DESCRIPTOR_INIT;
    pd.vertex.module = m;
    pd.vertex.entryPoint = (WGPUStringView){ (const char *)vs, vs_len };
    pd.primitive.topology = d[0] == VP_TOPO_LINES ? WGPUPrimitiveTopology_LineList : d[0] == VP_TOPO_POINTS ? WGPUPrimitiveTopology_PointList : WGPUPrimitiveTopology_TriangleList;
    pd.primitive.cullMode = d[1] == 1 ? WGPUCullMode_Back : d[1] == 2 ? WGPUCullMode_Front : WGPUCullMode_None;
    WGPUDepthStencilState ds = WGPU_DEPTH_STENCIL_STATE_INIT;
    if (d[2]) {
        ds.format = format_of(d[2]);
        ds.depthWriteEnabled = d[3] ? WGPUOptionalBool_True : WGPUOptionalBool_False;
        ds.depthCompare = compare_of(d[4]);
        ds.depthBias = (int32_t)d[5];
        memcpy(&ds.depthBiasSlopeScale, &d[6], 4);
        pd.depthStencil = &ds;
    }
    WGPUColorTargetState ct[VP_COLORS];
    WGPUBlendState bs[VP_COLORS];
    for (uint32_t i = 0; i < d[8]; i++) {
        ct[i] = (WGPUColorTargetState)WGPU_COLOR_TARGET_STATE_INIT;
        ct[i].format = format_of(d[9 + 2 * i]);
        WGPUBlendComponent over = { WGPUBlendOperation_Add, WGPUBlendFactor_One, WGPUBlendFactor_OneMinusSrcAlpha };
        bs[i].alpha = over;
        switch (d[10 + 2 * i]) {
            case VP_BLEND_ALPHA:  bs[i].color = (WGPUBlendComponent){ WGPUBlendOperation_Add, WGPUBlendFactor_SrcAlpha, WGPUBlendFactor_OneMinusSrcAlpha }; break;
            case VP_BLEND_PREMUL: bs[i].color = over; break;
            case VP_BLEND_ADD:    bs[i].color = bs[i].alpha = (WGPUBlendComponent){ WGPUBlendOperation_Add, WGPUBlendFactor_One, WGPUBlendFactor_One }; break;
            case VP_BLEND_OIT:
                bs[i].color = (WGPUBlendComponent){ WGPUBlendOperation_Add, WGPUBlendFactor_One, WGPUBlendFactor_One };
                bs[i].alpha = (WGPUBlendComponent){ WGPUBlendOperation_Add, WGPUBlendFactor_Zero, WGPUBlendFactor_OneMinusSrcAlpha };
                break;
            case VP_BLEND_MUL:    bs[i].color = bs[i].alpha = (WGPUBlendComponent){ WGPUBlendOperation_Add, WGPUBlendFactor_Dst, WGPUBlendFactor_Zero }; break;
            default: continue;
        }
        ct[i].blend = &bs[i];
    }
    WGPUFragmentState fst = WGPU_FRAGMENT_STATE_INIT;
    if (fs_len) {
        fst.module = m;
        fst.entryPoint = (WGPUStringView){ (const char *)fs, fs_len };
        fst.targetCount = d[8];
        fst.targets = ct;
        pd.fragment = &fst;
    }
    Pipeline *p = calloc(1, sizeof(Pipeline));
    if (!p) return 0;
    p->pso = wgpuDeviceCreateRenderPipeline(g->device, &pd);
    if (!p->pso || g->error[0]) { if (p->pso) wgpuRenderPipelineRelease(p->pso); free(p); return 0; }
    p->mask = d[7];
    p->id = ++g->next_id;
    if (p->mask) p->layout = wgpuRenderPipelineGetBindGroupLayout(p->pso, 0);
    return HANDLE(p);
}
void vp_pipeline_free(uint64_t h, uint64_t pipeline) {
    Pipeline *p = PTR(Pipeline, pipeline);
    if (!h || !p) return;
    drop_groups(at(h));
    if (p->layout) wgpuBindGroupLayoutRelease(p->layout);
    if (p->pso) wgpuRenderPipelineRelease(p->pso);
    if (p->cso) wgpuComputePipelineRelease(p->cso);
    free(p);
}
uint64_t vp_compute_new(uint64_t h, uint64_t shader, const uint8_t *entry, size_t entry_len, uint32_t binds, uint32_t gx, uint32_t gy, uint32_t gz) {
    (void)gx; (void)gy; (void)gz;
    Gpu *g = at(h);
    if (!g || !shader) return 0;
    WGPUComputePipelineDescriptor cd = WGPU_COMPUTE_PIPELINE_DESCRIPTOR_INIT;
    cd.compute.module = (WGPUShaderModule)(uintptr_t)shader;
    cd.compute.entryPoint = (WGPUStringView){ (const char *)entry, entry_len };
    Pipeline *p = calloc(1, sizeof(Pipeline));
    if (!p) return 0;
    p->cso = wgpuDeviceCreateComputePipeline(g->device, &cd);
    if (!p->cso || g->error[0]) { if (p->cso) wgpuComputePipelineRelease(p->cso); free(p); return 0; }
    p->mask = binds;
    p->id = ++g->next_id;
    if (binds) p->layout = wgpuComputePipelineGetBindGroupLayout(p->cso, 0);
    return HANDLE(p);
}
uint32_t vp_compute_begin(uint64_t h) {
    Gpu *g = at(h);
    if (!g || !g->enc || g->pass || g->compute) return 0;
    g->compute = wgpuCommandEncoderBeginComputePass(g->enc, NULL);
    g->pipeline = NULL;
    g->dirty = true;
    return g->compute != NULL;
}
void vp_compute_end(uint64_t h) {
    Gpu *g = at(h);
    if (!g || !g->compute) return;
    wgpuComputePassEncoderEnd(g->compute);
    wgpuComputePassEncoderRelease(g->compute);
    g->compute = NULL;
    g->pipeline = NULL;
}
void vp_dispatch(uint64_t h, uint32_t x, uint32_t y, uint32_t z) {
    Gpu *g = at(h);
    if (!g || !g->compute || !g->pipeline || !x || !y || !z) return;
    bind(g);
    wgpuComputePassEncoderDispatchWorkgroups(g->compute, x, y, z);
}

uint32_t vp_frame_begin(uint64_t h) {
    Gpu *g = at(h);
    if (!g || g->enc) return 0;
    g->enc = wgpuDeviceCreateCommandEncoder(g->device, NULL);
    g->uni_len = 0;
    memset(g->slots, 0, sizeof(g->slots));
    g->pipeline = NULL;
    return g->enc != NULL;
}
uint32_t vp_frame_submit(uint64_t h) {
    Gpu *g = at(h);
    if (!g || !g->enc) return 0;
    // wgpu-native ends the process when a frame with a refused call in it is submitted.
    if (g->error[0]) {
        vp_pass_end(h);
        vp_compute_end(h);
        wgpuCommandEncoderRelease(g->enc);
        g->enc = NULL;
        return 0;
    }
    if (g->uni_len) wgpuQueueWriteBuffer(g->queue, g->uni_buf, 0, g->uni, (g->uni_len + 3) & ~3uLL);
    WGPUCommandBuffer cb = wgpuCommandEncoderFinish(g->enc, NULL);
    wgpuCommandEncoderRelease(g->enc);
    g->enc = NULL;
    if (!cb) return 0;
    wgpuQueueSubmit(g->queue, 1, &cb);
    wgpuCommandBufferRelease(cb);
    // Lets wgpu take back what finished frames held.
    wgpuDevicePoll(g->device, false, NULL);
    return 1;
}
void vp_gpu_wait(uint64_t h) { if (h) wgpuDevicePoll(at(h)->device, true, NULL); }

uint32_t vp_pass_begin(uint64_t h, const uint64_t *colors, size_t n, uint64_t depth, const float *clear, size_t clear_len, uint32_t load) {
    Gpu *g = at(h);
    if (!g || !g->enc || g->pass || g->compute || n > VP_COLORS || clear_len < 4 * n) return 0;
    WGPURenderPassColorAttachment ca[VP_COLORS];
    for (size_t i = 0; i < n; i++) {
        ca[i] = (WGPURenderPassColorAttachment)WGPU_RENDER_PASS_COLOR_ATTACHMENT_INIT;
        if (!colors[i]) continue;
        ca[i].view = PTR(Texture, colors[i])->view;
        ca[i].loadOp = (load >> i & 1u) ? WGPULoadOp_Load : WGPULoadOp_Clear;
        ca[i].storeOp = WGPUStoreOp_Store;
        ca[i].clearValue = (WGPUColor){ clear[4 * i], clear[4 * i + 1], clear[4 * i + 2], clear[4 * i + 3] };
    }
    WGPURenderPassDepthStencilAttachment da = WGPU_RENDER_PASS_DEPTH_STENCIL_ATTACHMENT_INIT;
    WGPURenderPassDescriptor rd = WGPU_RENDER_PASS_DESCRIPTOR_INIT;
    rd.colorAttachmentCount = n;
    rd.colorAttachments = ca;
    if (depth) {
        da.view = PTR(Texture, depth)->view;
        da.depthLoadOp = (load & 128u) ? WGPULoadOp_Load : WGPULoadOp_Clear;
        da.depthStoreOp = WGPUStoreOp_Store;
        da.depthClearValue = 1.0f;
        rd.depthStencilAttachment = &da;
    }
    g->pass = wgpuCommandEncoderBeginRenderPass(g->enc, &rd);
    g->pipeline = NULL;
    g->dirty = true;
    return g->pass != NULL;
}
void vp_pass_end(uint64_t h) {
    Gpu *g = at(h);
    if (!g || !g->pass) return;
    wgpuRenderPassEncoderEnd(g->pass);
    wgpuRenderPassEncoderRelease(g->pass);
    g->pass = NULL;
}
void vp_scissor(uint64_t h, uint32_t x, uint32_t y, uint32_t w, uint32_t ht) { if (h && at(h)->pass) wgpuRenderPassEncoderSetScissorRect(at(h)->pass, x, y, w, ht); }

void vp_set_pipeline(uint64_t h, uint64_t pipeline) {
    Gpu *g = at(h);
    Pipeline *p = PTR(Pipeline, pipeline);
    if (!g || !p || g->pipeline == p || !(g->pass ? (void *)p->pso : g->compute ? (void *)p->cso : NULL)) return;
    g->pipeline = p;
    g->dirty = true;
    if (g->pass) wgpuRenderPassEncoderSetPipeline(g->pass, p->pso);
    else wgpuComputePassEncoderSetPipeline(g->compute, p->cso);
}
static void set_slot(Gpu *g, uint32_t slot, Slot s) {
    if (!g || slot >= VP_SLOTS || memcmp(&g->slots[slot], &s, sizeof(s)) == 0) return;
    g->slots[slot] = s;
    g->dirty = true;
}
void vp_set_buffer(uint64_t h, uint32_t slot, uint64_t buf) { set_slot(at(h), slot, (Slot){ buf ? SLOT_BUFFER : SLOT_NONE, buf, 0, 0 }); }
void vp_set_texture(uint64_t h, uint32_t slot, uint64_t tex) { set_slot(at(h), slot, (Slot){ tex ? SLOT_TEXTURE : SLOT_NONE, tex, 0, 0 }); }
void vp_set_sampler(uint64_t h, uint32_t slot) { set_slot(at(h), slot, (Slot){ SLOT_SAMPLER, 0, 0, 0 }); }
void vp_set_sampler_kind(uint64_t h, uint32_t slot, uint32_t kind) {
    Gpu *g = at(h);
    if (!g || kind > 15) return;
    if (!g->samplers[kind]) {
        WGPUSamplerDescriptor sd = WGPU_SAMPLER_DESCRIPTOR_INIT;
        sd.magFilter = sd.minFilter = kind & VP_SMP_NEAREST ? WGPUFilterMode_Nearest : WGPUFilterMode_Linear;
        sd.mipmapFilter = WGPUMipmapFilterMode_Linear;
        if (kind & VP_SMP_ANISO && !(kind & VP_SMP_NEAREST)) sd.maxAnisotropy = 2;
        sd.addressModeU = sd.addressModeV = sd.addressModeW =
            kind & VP_SMP_REPEAT ? WGPUAddressMode_Repeat : kind & VP_SMP_MIRROR ? WGPUAddressMode_MirrorRepeat : WGPUAddressMode_ClampToEdge;
        g->samplers[kind] = wgpuDeviceCreateSampler(g->device, &sd);
    }
    set_slot(g, slot, (Slot){ SLOT_SAMPLER, HANDLE(g->samplers[kind]), 0, 0 });
}
void vp_set_bytes(uint64_t h, uint32_t slot, const uint8_t *bytes, size_t len) {
    Gpu *g = at(h);
    if (!g) return;
    uint64_t from = (g->uni_len + 255) & ~255uLL, need = from + ((len + 15) & ~(size_t)15);
    if (need > g->uni_cap) {
        // A frame that outgrows the buffer keeps the old one alive through its bind groups, so what was
        // recorded so far has to be written to it now.
        uint64_t cap = g->uni_cap ? g->uni_cap * 2 : 65536;
        while (cap < need) cap *= 2;
        uint8_t *more = realloc(g->uni, cap);
        if (!more) return;
        g->uni = more;
        if (g->uni_buf) {
            if (g->uni_len) wgpuQueueWriteBuffer(g->queue, g->uni_buf, 0, g->uni, (g->uni_len + 3) & ~3uLL);
            drop_groups(g);
            wgpuBufferRelease(g->uni_buf);
        }
        WGPUBufferDescriptor bd = WGPU_BUFFER_DESCRIPTOR_INIT;
        bd.size = cap;
        bd.usage = WGPUBufferUsage_Uniform | WGPUBufferUsage_CopyDst;
        g->uni_buf = wgpuDeviceCreateBuffer(g->device, &bd);
        g->uni_cap = cap;
    }
    memset(g->uni + g->uni_len, 0, need - g->uni_len);
    memcpy(g->uni + from, bytes, len);
    g->uni_len = need;
    set_slot(g, slot, (Slot){ SLOT_BYTES, 0, from, need - from });
}

// The bind group for the pipeline and what is in the slots it uses, kept from draw to draw and frame
// to frame.
static void bind(Gpu *g) {
    if (!g->dirty || !g->pipeline) return;
    g->dirty = false;
    Pipeline *p = g->pipeline;
    if (!p->mask) return;
    Group key = { .pipeline = p->id };
    uint64_t hash = p->id * 0x9E3779B97F4A7C15uLL;
    for (uint32_t i = 0; i < VP_SLOTS; i++) {
        if (!(p->mask >> i & 1u)) continue;
        key.slots[i] = g->slots[i];
        hash = (hash ^ g->slots[i].res ^ g->slots[i].offset << 20 ^ g->slots[i].kind) * 0x9E3779B97F4A7C15uLL;
        hash ^= hash >> 29;
    }
    Group *e = NULL;
    for (uint32_t k = 0; k < GROUPS; k++) {
        e = &g->groups[(hash + k) % GROUPS];
        if (!e->group || (e->pipeline == key.pipeline && memcmp(e->slots, key.slots, sizeof(key.slots)) == 0)) break;
    }
    if (!e->group) {
        if (g->group_count * 4 > GROUPS * 3) { drop_groups(g); e = &g->groups[hash % GROUPS]; }
        WGPUBindGroupEntry be[VP_SLOTS];
        size_t n = 0;
        for (uint32_t i = 0; i < VP_SLOTS; i++) {
            if (!(p->mask >> i & 1u)) continue;
            Slot s = g->slots[i];
            be[n] = (WGPUBindGroupEntry)WGPU_BIND_GROUP_ENTRY_INIT;
            be[n].binding = i;
            switch (s.kind) {
                case SLOT_BUFFER:  be[n].buffer = PTR(Buffer, s.res)->buf; be[n].size = PTR(Buffer, s.res)->size; break;
                case SLOT_TEXTURE: be[n].textureView = PTR(Texture, s.res)->view; break;
                case SLOT_SAMPLER: be[n].sampler = s.res ? (WGPUSampler)(uintptr_t)s.res : g->linear; break;
                case SLOT_BYTES:   be[n].buffer = g->uni_buf; be[n].offset = s.offset; be[n].size = s.size; break;
                default: { char m[80]; snprintf(m, sizeof(m), "slot %u is empty for pipeline %llu", i, (unsigned long long)p->id); note(g, "bind", text(m)); return; }
            }
            n++;
        }
        WGPUBindGroupDescriptor bd = WGPU_BIND_GROUP_DESCRIPTOR_INIT;
        bd.layout = p->layout;
        bd.entryCount = n;
        bd.entries = be;
        key.group = wgpuDeviceCreateBindGroup(g->device, &bd);
        *e = key;
        g->group_count++;
    }
    if (g->pass) wgpuRenderPassEncoderSetBindGroup(g->pass, 0, e->group, 0, NULL);
    else wgpuComputePassEncoderSetBindGroup(g->compute, 0, e->group, 0, NULL);
}
void vp_draw(uint64_t h, uint32_t vertices, uint32_t instances, uint32_t first_vertex, uint32_t first_instance) {
    Gpu *g = at(h);
    if (!g || !g->pass || !g->pipeline || !vertices || !instances) return;
    bind(g);
    wgpuRenderPassEncoderDraw(g->pass, vertices, instances, first_vertex, first_instance);
}
void vp_draw_indexed(uint64_t h, uint64_t index_buf, uint32_t first, uint32_t count, uint32_t instances, uint32_t first_instance) {
    Gpu *g = at(h);
    Buffer *b = PTR(Buffer, index_buf);
    if (!g || !g->pass || !g->pipeline || !b || !count || !instances) return;
    bind(g);
    wgpuRenderPassEncoderSetIndexBuffer(g->pass, b->buf, WGPUIndexFormat_Uint32, 0, b->size);
    wgpuRenderPassEncoderDrawIndexed(g->pass, count, instances, first, 0, first_instance);
}
void vp_copy_texture(uint64_t h, uint64_t from, uint64_t to) {
    Gpu *g = at(h);
    Texture *a = PTR(Texture, from), *b = PTR(Texture, to);
    if (!g || !g->enc || g->pass || !a || !b || a->w != b->w || a->h != b->h) return;
    WGPUTexelCopyTextureInfo x = WGPU_TEXEL_COPY_TEXTURE_INFO_INIT, y = WGPU_TEXEL_COPY_TEXTURE_INFO_INIT;
    x.texture = a->tex;
    y.texture = b->tex;
    WGPUExtent3D ext = { a->w, a->h, 1 };
    wgpuCommandEncoderCopyTextureToTexture(g->enc, &x, &y, &ext);
}

static void on_map(WGPUMapAsyncStatus st, WGPUStringView m, void *u1, void *u2) {
    (void)m; (void)u2;
    *(atomic_int *)u1 = st == WGPUMapAsyncStatus_Success ? 1 : 2;
}
static bool read_room(Gpu *g, uint64_t all) {
    if (g->read_cap >= all) return true;
    if (g->read_buf) wgpuBufferRelease(g->read_buf);
    WGPUBufferDescriptor bd = WGPU_BUFFER_DESCRIPTOR_INIT;
    bd.size = all;
    bd.usage = WGPUBufferUsage_MapRead | WGPUBufferUsage_CopyDst;
    g->read_buf = wgpuDeviceCreateBuffer(g->device, &bd);
    g->read_cap = g->read_buf ? all : 0;
    return g->read_buf != NULL;
}
// Sends `enc`, waits, and copies `rows` rows of `row` bytes, `pitch` apart, out of the read buffer.
static uint64_t fetch(Gpu *g, WGPUCommandEncoder enc, uint64_t row, uint64_t pitch, uint32_t rows, uint8_t *out) {
    WGPUCommandBuffer cb = wgpuCommandEncoderFinish(enc, NULL);
    wgpuCommandEncoderRelease(enc);
    if (!cb) return 0;
    wgpuQueueSubmit(g->queue, 1, &cb);
    wgpuCommandBufferRelease(cb);
    atomic_int state = 0;
    WGPUBufferMapCallbackInfo mi = WGPU_BUFFER_MAP_CALLBACK_INFO_INIT;
    mi.mode = WGPUCallbackMode_AllowSpontaneous;
    mi.callback = on_map;
    mi.userdata1 = &state;
    wgpuBufferMapAsync(g->read_buf, WGPUMapMode_Read, 0, pitch * rows, mi);
    // Waiting for the device runs the callback before it returns.
    wgpuDevicePoll(g->device, true, NULL);
    if (atomic_load(&state) != 1) return 0;
    const uint8_t *px = wgpuBufferGetConstMappedRange(g->read_buf, 0, pitch * rows);
    if (px) for (uint32_t r = 0; r < rows; r++) memcpy(out + r * row, px + r * pitch, row);
    wgpuBufferUnmap(g->read_buf);
    return px ? row * rows : 0;
}
uint64_t vp_texture_read(uint64_t h, uint64_t tex, uint32_t x, uint32_t y, uint32_t w, uint32_t ht, uint8_t *out, size_t cap) {
    Gpu *g = at(h);
    Texture *t = PTR(Texture, tex);
    if (!g || !t || g->enc || !w || !ht || x + w > t->w || y + ht > t->h) return 0;
    uint64_t row = (uint64_t)w * texel_bytes(t->format), pitch = (row + 255) & ~255uLL;
    if (cap < row * ht || !read_room(g, pitch * ht)) return 0;
    WGPUCommandEncoder enc = wgpuDeviceCreateCommandEncoder(g->device, NULL);
    WGPUTexelCopyTextureInfo from = WGPU_TEXEL_COPY_TEXTURE_INFO_INIT;
    from.texture = t->tex;
    from.mipLevel = t->mip;
    from.origin = (WGPUOrigin3D){ x, y, t->layer };
    if (t->format == VP_FMT_DEPTH32F) from.aspect = WGPUTextureAspect_DepthOnly;
    WGPUTexelCopyBufferInfo to = WGPU_TEXEL_COPY_BUFFER_INFO_INIT;
    to.buffer = g->read_buf;
    to.layout.bytesPerRow = (uint32_t)pitch;
    to.layout.rowsPerImage = ht;
    WGPUExtent3D ext = { w, ht, 1 };
    wgpuCommandEncoderCopyTextureToBuffer(enc, &from, &to, &ext);
    return fetch(g, enc, row, pitch, ht, out);
}
uint64_t vp_buffer_read(uint64_t h, uint64_t buf, uint64_t offset, uint8_t *out, size_t cap) {
    Gpu *g = at(h);
    Buffer *b = PTR(Buffer, buf);
    uint64_t n = cap & ~(uint64_t)3;
    if (!g || !b || g->enc || !n || (offset & 3) || offset + n > b->size || !read_room(g, n)) return 0;
    WGPUCommandEncoder enc = wgpuDeviceCreateCommandEncoder(g->device, NULL);
    wgpuCommandEncoderCopyBufferToBuffer(enc, b->buf, offset, g->read_buf, 0, n);
    return fetch(g, enc, n, n, 1, out);
}

#else
uint64_t vp_gpu_open(uint64_t a, uint64_t b) { (void)a; (void)b; return 0; }
void     vp_gpu_close(uint64_t g) { (void)g; }
uint64_t vp_gpu_describe(uint64_t g, uint8_t *o, size_t c) { (void)g; (void)o; (void)c; return 0; }
uint64_t vp_gpu_error(uint64_t g, uint8_t *o, size_t c) { (void)g; (void)o; (void)c; return 0; }
uint64_t vp_buffer_new(uint64_t g, uint64_t s, uint32_t u) { (void)g; (void)s; (void)u; return 0; }
uint32_t vp_buffer_write(uint64_t g, uint64_t b, uint64_t o, const uint8_t *p, size_t n) { (void)g; (void)b; (void)o; (void)p; (void)n; return 0; }
uint64_t vp_buffer_size(uint64_t b) { (void)b; return 0; }
void     vp_buffer_free(uint64_t g, uint64_t b) { (void)g; (void)b; }
uint64_t vp_texture_new(uint64_t g, uint32_t w, uint32_t h, uint32_t l, uint32_t f, uint32_t u) { (void)g; (void)w; (void)h; (void)l; (void)f; (void)u; return 0; }
uint32_t vp_texture_write(uint64_t g, uint64_t t, uint32_t l, const uint8_t *p, size_t n) { (void)g; (void)t; (void)l; (void)p; (void)n; return 0; }
void     vp_texture_free(uint64_t g, uint64_t t) { (void)g; (void)t; }
uint64_t vp_texture_native(uint64_t t) { (void)t; return 0; }
uint64_t vp_data(uint32_t i, uint8_t *o, size_t c) { (void)i; (void)o; (void)c; return 0; }
uint64_t vp_shader_new(uint64_t g, uint32_t i) { (void)g; (void)i; return 0; }
void     vp_shader_free(uint64_t g, uint64_t s) { (void)g; (void)s; }
uint64_t vp_pipeline_new(uint64_t g, uint64_t s, const uint8_t *v, size_t vn, const uint8_t *f, size_t fn, const uint32_t *d, size_t dn) { (void)g; (void)s; (void)v; (void)vn; (void)f; (void)fn; (void)d; (void)dn; return 0; }
void     vp_pipeline_free(uint64_t g, uint64_t p) { (void)g; (void)p; }
uint32_t vp_frame_begin(uint64_t g) { (void)g; return 0; }
uint32_t vp_frame_submit(uint64_t g) { (void)g; return 0; }
void     vp_gpu_wait(uint64_t g) { (void)g; }
uint32_t vp_pass_begin(uint64_t g, const uint64_t *c, size_t n, uint64_t d, const float *cl, size_t cn, uint32_t l) { (void)g; (void)c; (void)n; (void)d; (void)cl; (void)cn; (void)l; return 0; }
void     vp_pass_end(uint64_t g) { (void)g; }
void     vp_scissor(uint64_t g, uint32_t x, uint32_t y, uint32_t w, uint32_t h) { (void)g; (void)x; (void)y; (void)w; (void)h; }
void     vp_set_pipeline(uint64_t g, uint64_t p) { (void)g; (void)p; }
void     vp_set_buffer(uint64_t g, uint32_t s, uint64_t b) { (void)g; (void)s; (void)b; }
void     vp_set_texture(uint64_t g, uint32_t s, uint64_t t) { (void)g; (void)s; (void)t; }
void     vp_set_sampler(uint64_t g, uint32_t s) { (void)g; (void)s; }
void     vp_set_bytes(uint64_t g, uint32_t s, const uint8_t *b, size_t n) { (void)g; (void)s; (void)b; (void)n; }
void     vp_draw(uint64_t g, uint32_t v, uint32_t i, uint32_t fv, uint32_t fi) { (void)g; (void)v; (void)i; (void)fv; (void)fi; }
void     vp_draw_indexed(uint64_t g, uint64_t b, uint32_t f, uint32_t c, uint32_t i, uint32_t fi) { (void)g; (void)b; (void)f; (void)c; (void)i; (void)fi; }
void     vp_copy_texture(uint64_t g, uint64_t a, uint64_t b) { (void)g; (void)a; (void)b; }
uint64_t vp_texture_read(uint64_t g, uint64_t t, uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint8_t *o, size_t c) { (void)g; (void)t; (void)x; (void)y; (void)w; (void)h; (void)o; (void)c; return 0; }
uint64_t vp_buffer_read(uint64_t g, uint64_t b, uint64_t o, uint8_t *p, size_t c) { (void)g; (void)b; (void)o; (void)p; (void)c; return 0; }
uint64_t vp_texture_make(uint64_t g, uint32_t k, uint32_t w, uint32_t h, uint32_t d, uint32_t m, uint32_t f, uint32_t u) { (void)g; (void)k; (void)w; (void)h; (void)d; (void)m; (void)f; (void)u; return 0; }
uint64_t vp_texture_view(uint64_t g, uint64_t t, uint32_t k, uint32_t m, uint32_t l) { (void)g; (void)t; (void)k; (void)m; (void)l; return 0; }
uint32_t vp_texture_write_mip(uint64_t g, uint64_t t, uint32_t m, uint32_t l, const uint8_t *p, size_t n) { (void)g; (void)t; (void)m; (void)l; (void)p; (void)n; return 0; }
uint64_t vp_shader_text(uint64_t g, const uint8_t *s, size_t n, const uint32_t *z, size_t c) { (void)g; (void)s; (void)n; (void)z; (void)c; return 0; }
uint32_t vp_shader_language(void) { return 0; }
uint64_t vp_compute_new(uint64_t g, uint64_t s, const uint8_t *e, size_t n, uint32_t b, uint32_t x, uint32_t y, uint32_t z) { (void)g; (void)s; (void)e; (void)n; (void)b; (void)x; (void)y; (void)z; return 0; }
uint32_t vp_compute_begin(uint64_t g) { (void)g; return 0; }
void     vp_compute_end(uint64_t g) { (void)g; }
void     vp_dispatch(uint64_t g, uint32_t x, uint32_t y, uint32_t z) { (void)g; (void)x; (void)y; (void)z; }
void     vp_set_sampler_kind(uint64_t g, uint32_t s, uint32_t k) { (void)g; (void)s; (void)k; }
#endif
