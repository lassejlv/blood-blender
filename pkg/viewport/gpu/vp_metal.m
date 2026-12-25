// SPDX-License-Identifier: GPL-3.0-or-later
//
// vp_gpu.h over Apple's Objective-C Metal API. All scene and pass decisions stay in Blood.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <string.h>
#include "vp_gpu.h"
#include "vp_shaders.h"
#include "../shaders/msl/shaders.h"

static_assert(VP_SHADER_COUNT == sizeof(msl_shaders) / sizeof(msl_shaders[0]));
enum { SIZES = 16 }; // where the generated shaders expect the table of buffer sizes

@interface VPShader : NSObject {
@public
    id<MTLLibrary> library;
    unsigned count, sizes[VP_SLOTS];
}
@end
@implementation VPShader
@end

@interface VPPipeline : NSObject {
@public
    id<MTLRenderPipelineState> state;
    id<MTLComputePipelineState> compute;
    MTLSize group;
    id<MTLDepthStencilState> depth;
    MTLPrimitiveType primitive;
    MTLCullMode cull;
    float bias, slope;
    uint32_t mask;
    VPShader *shader;
}
@end
@implementation VPPipeline
@end

@interface VPTexture : NSObject {
@public
    id<MTLTexture> texture;
    id<MTLTexture> display;
    id<MTLCommandBuffer> writer;
}
@end
@implementation VPTexture
@end

typedef enum { EMPTY, BUFFER, TEXTURE, SAMPLER, BYTES } SlotKind;
typedef struct { SlotKind kind; id resource; } Slot;

@interface VPGpu : NSObject {
@public
    id<MTLDevice> device;
    id<MTLCommandQueue> queue;
    id<MTLSamplerState> linear, samplers[16];
    id<MTLCommandBuffer> uploads, frame;
    id<MTLBlitCommandEncoder> upload;
    NSMutableArray<id<MTLCommandBuffer>> *pending;
    id<MTLRenderCommandEncoder> pass;
    id<MTLComputeCommandEncoder> compute;
    VPPipeline *pipeline;
    Slot slots[VP_SLOTS];
    uint32_t dirty;
    NSString *error;
}
@end
@implementation VPGpu
@end

#define OBJ(T, h) ((__bridge T)(void *)(uintptr_t)(h))
static VPGpu *at(uint64_t h) { return OBJ(VPGpu *, h); }
static uint64_t keep(id value) { return (uintptr_t)(__bridge_retained void *)value; }
static void drop(uint64_t handle) { (void)(__bridge_transfer id)(void *)(uintptr_t)handle; }

static void note(VPGpu *g, NSString *message) {
    if (!g->error) g->error = message;
}

static uint64_t put(NSString *s, uint8_t *out, size_t cap) {
    if (!s || !cap) return 0;
    const char *text = s.UTF8String;
    size_t n = strlen(text);
    if (n > cap) n = cap;
    memcpy(out, text, n);
    return n;
}

static id<MTLDevice> default_device(void) {
#if defined(__arm64__)
    NSArray<id<MTLDevice>> *devices = MTLCopyAllDevices();
    if (devices.count == 1 && !devices.firstObject.isHeadless && !devices.firstObject.isRemovable)
        return devices.firstObject;
#endif
    return MTLCreateSystemDefaultDevice();
}

uint64_t vp_gpu_open(uint64_t device, uint64_t queue) {
    @autoreleasepool {
        VPGpu *g = [VPGpu new];
        g->device = device ? OBJ(id<MTLDevice>, device) : default_device();
        g->queue = queue ? OBJ(id<MTLCommandQueue>, queue) : [g->device newCommandQueue];
        if (!g->device || g->queue.device != g->device) return 0;
        MTLSamplerDescriptor *sd = [MTLSamplerDescriptor new];
        sd.minFilter = sd.magFilter = MTLSamplerMinMagFilterLinear;
        sd.sAddressMode = sd.tAddressMode = MTLSamplerAddressModeClampToEdge;
        g->linear = [g->device newSamplerStateWithDescriptor:sd];
        g->pending = [NSMutableArray new];
        return g->linear ? keep(g) : 0;
    }
}

static void submit(VPGpu *g, id<MTLCommandBuffer> cmd) {
    [cmd commit];
    [g->pending addObject:cmd];
}

static void reap(VPGpu *g) {
    while (g->pending.count) {
        id<MTLCommandBuffer> cmd = g->pending.firstObject;
        if (cmd.status == MTLCommandBufferStatusError) note(g, cmd.error.localizedDescription ?: @"Metal command failed");
        else if (cmd.status != MTLCommandBufferStatusCompleted) break;
        [g->pending removeObjectAtIndex:0];
    }
}

// Like wgpu queue writes, these precede the recorded frame, even when issued inside a pass.
static id<MTLBlitCommandEncoder> upload(VPGpu *g) {
    if (!g->uploads) {
        g->uploads = [g->queue commandBuffer];
        g->upload = [g->uploads blitCommandEncoder];
        if (!g->upload) note(g, @"Metal upload encoder unavailable");
    }
    return g->upload;
}

static void flush(VPGpu *g) {
    if (!g->uploads) return;
    [g->upload endEncoding];
    g->upload = nil;
    submit(g, g->uploads);
    g->uploads = nil;
}

void vp_gpu_wait(uint64_t h) {
    if (!h) return;
    @autoreleasepool {
        VPGpu *g = at(h);
        flush(g);
        [g->pending.lastObject waitUntilCompleted];
        reap(g);
    }
}

void vp_gpu_close(uint64_t h) {
    vp_pass_end(h);
    vp_compute_end(h);
    vp_gpu_wait(h);
    drop(h);
}

uint64_t vp_gpu_describe(uint64_t h, uint8_t *out, size_t cap) {
    @autoreleasepool { return h ? put(at(h)->device.name, out, cap) : 0; }
}

uint64_t vp_gpu_error(uint64_t h, uint8_t *out, size_t cap) {
    if (!h) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        reap(g);
        uint64_t n = put(g->error, out, cap);
        g->error = nil;
        return n;
    }
}

uint64_t vp_buffer_new(uint64_t h, uint64_t size, uint32_t usage) {
    (void)usage;
    if (!h || size > UINT32_MAX - 3) return 0;
    size = size < 16 ? 16 : (size + 3) & ~3ull;
    return keep([at(h)->device newBufferWithLength:size options:MTLResourceStorageModePrivate]);
}

uint64_t vp_buffer_size(uint64_t buf) { return OBJ(id<MTLBuffer>, buf).length; }

uint32_t vp_buffer_write(uint64_t h, uint64_t buf, uint64_t offset, const uint8_t *bytes, size_t len) {
    id<MTLBuffer> b = OBJ(id<MTLBuffer>, buf);
    if (!h || !b || (offset & 3) || offset > b.length || len > b.length - offset) return 0;
    if (!len) return 1;
    @autoreleasepool {
        VPGpu *g = at(h);
        size_t size = (len + 3) & ~3ull;
        id<MTLBuffer> src = [g->device newBufferWithLength:size options:MTLResourceStorageModeShared];
        if (!src || !upload(g)) return 0;
        memcpy(src.contents, bytes, len);
        [g->upload copyFromBuffer:src sourceOffset:0 toBuffer:b destinationOffset:offset size:size];
        return 1;
    }
}

void vp_buffer_free(uint64_t h, uint64_t buf) { if (h) drop(buf); }

static MTLPixelFormat pixel_format(uint32_t format) {
    switch (format) {
        case VP_FMT_RGBA8:    return MTLPixelFormatRGBA8Unorm;
        case VP_FMT_RGBA16F:  return MTLPixelFormatRGBA16Float;
        case VP_FMT_RG16F:    return MTLPixelFormatRG16Float;
        case VP_FMT_R32U:     return MTLPixelFormatR32Uint;
        case VP_FMT_DEPTH32F: return MTLPixelFormatDepth32Float;
        case VP_FMT_R16F:     return MTLPixelFormatR16Float;
        case VP_FMT_RG8:      return MTLPixelFormatRG8Unorm;
        case VP_FMT_R8:       return MTLPixelFormatR8Unorm;
        case VP_FMT_RGBA32F:  return MTLPixelFormatRGBA32Float;
        case VP_FMT_R32F:     return MTLPixelFormatR32Float;
        case VP_FMT_RGB10A2:  return MTLPixelFormatRGB10A2Unorm;
        case VP_FMT_RG11B10F: return MTLPixelFormatRG11B10Float;
        case VP_FMT_RGBA8_SRGB: return MTLPixelFormatRGBA8Unorm_sRGB;
        case VP_FMT_RG32U:    return MTLPixelFormatRG32Uint;
        default:              return MTLPixelFormatInvalid;
    }
}

static size_t texel_bytes(MTLPixelFormat format) {
    switch (format) {
        case MTLPixelFormatRGBA16Float: case MTLPixelFormatRG32Uint: return 8;
        case MTLPixelFormatRGBA32Float: return 16;
        case MTLPixelFormatR16Float: case MTLPixelFormatRG8Unorm: return 2;
        case MTLPixelFormatR8Unorm: return 1;
        default: return 4;
    }
}

static MTLTextureType texture_type(uint32_t kind) {
    return kind == VP_KIND_ARRAY ? MTLTextureType2DArray : kind == VP_KIND_3D ? MTLTextureType3D
        : kind == VP_KIND_CUBE ? MTLTextureTypeCube : MTLTextureType2D;
}

uint64_t vp_texture_make(uint64_t h, uint32_t kind, uint32_t w, uint32_t ht, uint32_t depth, uint32_t mips, uint32_t format, uint32_t usage) {
    if (!h || !w || !ht || !depth || !mips || kind > VP_KIND_CUBE || !pixel_format(format)) return 0;
    @autoreleasepool {
        MTLTextureDescriptor *td = [MTLTextureDescriptor new];
        td.textureType = texture_type(kind);
        td.pixelFormat = pixel_format(format);
        td.width = w;
        td.height = ht;
        td.depth = kind == VP_KIND_3D ? depth : 1;
        td.arrayLength = kind == VP_KIND_ARRAY ? depth : 1;
        td.mipmapLevelCount = mips;
        td.storageMode = MTLStorageModePrivate;
        td.usage = MTLTextureUsageUnknown;
        if (usage & VP_TEX_TARGET) td.usage |= MTLTextureUsageRenderTarget;
        if (usage & VP_TEX_SAMPLED) td.usage |= MTLTextureUsageShaderRead;
        if (usage & VP_TEX_STORAGE) td.usage |= MTLTextureUsageShaderRead | MTLTextureUsageShaderWrite;
        if (format == VP_FMT_RGBA8) td.usage |= MTLTextureUsagePixelFormatView;
        VPTexture *t = [VPTexture new];
        t->texture = [at(h)->device newTextureWithDescriptor:td];
        return t->texture ? keep(t) : 0;
    }
}

uint64_t vp_texture_new(uint64_t h, uint32_t w, uint32_t ht, uint32_t layers, uint32_t format, uint32_t usage) {
    return vp_texture_make(h, layers ? VP_KIND_ARRAY : VP_KIND_2D, w, ht, layers ? layers : 1, 1, format, usage);
}

uint64_t vp_texture_view(uint64_t h, uint64_t tex, uint32_t kind, uint32_t mip, uint32_t layer) {
    if (!h || !tex || kind > VP_KIND_CUBE) return 0;
    @autoreleasepool {
        id<MTLTexture> of = OBJ(VPTexture *, tex)->texture;
        NSUInteger slices = kind == VP_KIND_ARRAY ? of.arrayLength : kind == VP_KIND_CUBE ? 6 : 1;
        VPTexture *t = [VPTexture new];
        t->texture = [of newTextureViewWithPixelFormat:of.pixelFormat textureType:texture_type(kind)
            levels:NSMakeRange(mip, 1) slices:NSMakeRange(kind == VP_KIND_2D ? layer : 0, slices)];
        return t->texture ? keep(t) : 0;
    }
}

uint32_t vp_texture_write_mip(uint64_t h, uint64_t tex, uint32_t mip, uint32_t layer, const uint8_t *bytes, size_t len) {
    if (!h || !tex) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        VPTexture *t = OBJ(VPTexture *, tex);
        id<MTLTexture> dst = t->texture;
        if (mip >= dst.mipmapLevelCount) return 0;
        bool solid = dst.textureType == MTLTextureType3D;
        size_t w = MAX(dst.width >> mip, 1), ht = MAX(dst.height >> mip, 1);
        size_t row = w * texel_bytes(dst.pixelFormat), pitch = (row + 255) & ~255ull;
        size_t layers = solid ? dst.depth : dst.textureType == MTLTextureTypeCube ? 6 : dst.arrayLength;
        if (layer >= layers || len < row * ht) return 0;
        id<MTLBuffer> src = [g->device newBufferWithLength:pitch * ht options:MTLResourceStorageModeShared];
        if (!src || !upload(g)) return 0;
        for (size_t y = 0; y < ht; y++) memcpy((uint8_t *)src.contents + y * pitch, bytes + y * row, row);
        [g->upload copyFromBuffer:src sourceOffset:0 sourceBytesPerRow:pitch sourceBytesPerImage:pitch * ht
            sourceSize:MTLSizeMake(w, ht, 1) toTexture:dst destinationSlice:solid ? 0 : layer
            destinationLevel:mip destinationOrigin:MTLOriginMake(0, 0, solid ? layer : 0)];
        t->writer = g->uploads;
        return 1;
    }
}

uint32_t vp_texture_write(uint64_t h, uint64_t tex, uint32_t layer, const uint8_t *bytes, size_t len) {
    return vp_texture_write_mip(h, tex, 0, layer, bytes, len);
}

void vp_texture_free(uint64_t h, uint64_t tex) { if (h) drop(tex); }

uint64_t vp_texture_native(uint64_t tex) {
    if (!tex) return 0;
    VPTexture *t = OBJ(VPTexture *, tex);
    // ui can sample the texture from a different queue on the same device.
    if (t->writer && t->writer.status < MTLCommandBufferStatusCommitted) return 0;
    [t->writer waitUntilCompleted];
    if (t->writer.status == MTLCommandBufferStatusError) return 0;
    // fs_display already wrote sRGB bytes. Match ui's external image sampler,
    // which reads linear light and encodes it again when compositing the window.
    if (t->texture.pixelFormat != MTLPixelFormatRGBA8Unorm) return (uintptr_t)(__bridge void *)t->texture;
    if (!t->display) t->display = [t->texture newTextureViewWithPixelFormat:MTLPixelFormatRGBA8Unorm_sRGB];
    return (uintptr_t)(__bridge void *)t->display;
}

uint64_t vp_data(uint32_t index, uint8_t *out, size_t cap) {
    if (index >= VP_DATA_COUNT) return 0;
    size_t n = vp_data_files[index].len;
    if (cap) memcpy(out, vp_data_files[index].bytes, n < cap ? n : cap);
    return n;
}

static uint64_t compile(VPGpu *g, NSString *source, const uint32_t *sizes, size_t count) {
    if (!source || count > VP_SLOTS) return 0;
    VPShader *s = [VPShader new];
    s->count = (unsigned)count;
    for (size_t i = 0; i < count; i++) {
        if (sizes[i] >= VP_SLOTS) return 0;
        s->sizes[i] = sizes[i];
    }
    MTLCompileOptions *options = [MTLCompileOptions new];
    options.languageVersion = MTLLanguageVersion2_3;
    NSError *error = nil;
    s->library = [g->device newLibraryWithSource:source options:options error:&error];
    if (!s->library) { note(g, error.localizedDescription ?: @"Metal shader compilation failed"); return 0; }
    return keep(s);
}

uint64_t vp_shader_new(uint64_t h, uint32_t index) {
    if (!h || index >= VP_SHADER_COUNT) return 0;
    @autoreleasepool {
        return compile(at(h), [NSString stringWithUTF8String:msl_shaders[index].source], msl_shaders[index].slots, msl_shaders[index].count);
    }
}

uint64_t vp_shader_text(uint64_t h, const uint8_t *source, size_t len, const uint32_t *sizes, size_t size_count) {
    if (!h) return 0;
    @autoreleasepool {
        return compile(at(h), [[NSString alloc] initWithBytes:source length:len encoding:NSUTF8StringEncoding], sizes, size_count);
    }
}

uint32_t vp_shader_language(void) { return 1; }

void vp_shader_free(uint64_t h, uint64_t shader) { if (h) drop(shader); }

static MTLCompareFunction compare(uint32_t c) {
    switch (c) {
        case VP_CMP_LESS_EQUAL:    return MTLCompareFunctionLessEqual;
        case VP_CMP_LESS:          return MTLCompareFunctionLess;
        case VP_CMP_EQUAL:         return MTLCompareFunctionEqual;
        case VP_CMP_GREATER:       return MTLCompareFunctionGreater;
        case VP_CMP_GREATER_EQUAL: return MTLCompareFunctionGreaterEqual;
        default:                   return MTLCompareFunctionAlways;
    }
}

static void blend(MTLRenderPipelineColorAttachmentDescriptor *c, uint32_t mode) {
    if (mode == VP_BLEND_NONE) return;
    c.blendingEnabled = YES;
    c.sourceRGBBlendFactor = c.sourceAlphaBlendFactor = MTLBlendFactorOne;
    c.destinationRGBBlendFactor = c.destinationAlphaBlendFactor = MTLBlendFactorOneMinusSourceAlpha;
    switch (mode) {
        case VP_BLEND_ALPHA: c.sourceRGBBlendFactor = MTLBlendFactorSourceAlpha; break;
        case VP_BLEND_ADD: c.destinationRGBBlendFactor = c.destinationAlphaBlendFactor = MTLBlendFactorOne; break;
        case VP_BLEND_OIT:
            c.destinationRGBBlendFactor = MTLBlendFactorOne;
            c.sourceAlphaBlendFactor = MTLBlendFactorZero;
            break;
        case VP_BLEND_MUL:
            c.sourceRGBBlendFactor = MTLBlendFactorDestinationColor;
            c.sourceAlphaBlendFactor = MTLBlendFactorDestinationAlpha;
            c.destinationRGBBlendFactor = c.destinationAlphaBlendFactor = MTLBlendFactorZero;
            break;
    }
}

static NSString *name(const uint8_t *bytes, size_t length) {
    return [[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding];
}

uint64_t vp_pipeline_new(uint64_t h, uint64_t shader, const uint8_t *vs, size_t vs_len, const uint8_t *fs, size_t fs_len, const uint32_t *d, size_t dn) {
    if (!h || !shader || dn < 9 || d[8] > VP_COLORS || dn < 9 + 2 * d[8]) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        VPShader *s = OBJ(VPShader *, shader);
        VPPipeline *p = [VPPipeline new];
        p->shader = s;
        p->mask = d[7];
        p->primitive = d[0] == VP_TOPO_LINES ? MTLPrimitiveTypeLine : d[0] == VP_TOPO_POINTS ? MTLPrimitiveTypePoint : MTLPrimitiveTypeTriangle;
        p->cull = d[1] == 1 ? MTLCullModeBack : d[1] == 2 ? MTLCullModeFront : MTLCullModeNone;
        MTLRenderPipelineDescriptor *pd = [MTLRenderPipelineDescriptor new];
        pd.vertexFunction = [s->library newFunctionWithName:name(vs, vs_len)];
        if (fs_len) pd.fragmentFunction = [s->library newFunctionWithName:name(fs, fs_len)];
        if (!pd.vertexFunction || (fs_len && !pd.fragmentFunction)) { note(g, @"Metal shader entry point not found"); return 0; }
        if (d[2]) {
            pd.depthAttachmentPixelFormat = pixel_format(d[2]);
            MTLDepthStencilDescriptor *ds = [MTLDepthStencilDescriptor new];
            ds.depthWriteEnabled = d[3] != 0;
            ds.depthCompareFunction = compare(d[4]);
            p->depth = [g->device newDepthStencilStateWithDescriptor:ds];
            if (!p->depth) { note(g, @"Metal depth state unavailable"); return 0; }
            p->bias = (int32_t)d[5];
            memcpy(&p->slope, &d[6], 4);
        }
        for (unsigned i = 0; i < d[8]; i++) {
            pd.colorAttachments[i].pixelFormat = pixel_format(d[9 + i * 2]);
            blend(pd.colorAttachments[i], d[10 + i * 2]);
        }
        NSError *error = nil;
        p->state = [g->device newRenderPipelineStateWithDescriptor:pd error:&error];
        if (!p->state) { note(g, error.localizedDescription ?: @"Metal pipeline creation failed"); return 0; }
        return keep(p);
    }
}

uint64_t vp_compute_new(uint64_t h, uint64_t shader, const uint8_t *entry, size_t entry_len, uint32_t binds, uint32_t gx, uint32_t gy, uint32_t gz) {
    if (!h || !shader) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        VPPipeline *p = [VPPipeline new];
        p->shader = OBJ(VPShader *, shader);
        p->mask = binds;
        p->group = MTLSizeMake(gx, gy, gz);
        id<MTLFunction> f = [p->shader->library newFunctionWithName:name(entry, entry_len)];
        if (!f) { note(g, @"Metal compute entry point not found"); return 0; }
        NSError *error = nil;
        p->compute = [g->device newComputePipelineStateWithFunction:f error:&error];
        if (!p->compute) { note(g, error.localizedDescription ?: @"Metal compute pipeline creation failed"); return 0; }
        return keep(p);
    }
}

void vp_pipeline_free(uint64_t h, uint64_t pipeline) { if (h) drop(pipeline); }

uint32_t vp_frame_begin(uint64_t h) {
    if (!h) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        if (g->frame) return 0;
        reap(g);
        g->frame = [g->queue commandBuffer];
        for (unsigned i = 0; i < VP_SLOTS; i++) g->slots[i] = (Slot){ EMPTY, nil };
        return g->frame != nil;
    }
}

uint32_t vp_frame_submit(uint64_t h) {
    if (!h) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        if (!g->frame || g->pass || g->compute) return 0;
        flush(g);
        submit(g, g->frame);
        g->frame = nil;
        return 1;
    }
}

static void attach(MTLRenderPassAttachmentDescriptor *attachment, uint64_t tex, bool load, VPGpu *g) {
    VPTexture *t = OBJ(VPTexture *, tex);
    attachment.texture = t->texture;
    attachment.loadAction = load ? MTLLoadActionLoad : MTLLoadActionClear;
    attachment.storeAction = MTLStoreActionStore;
    t->writer = g->frame;
}

uint32_t vp_pass_begin(uint64_t h, const uint64_t *colors, size_t n, uint64_t depth, const float *clear, size_t clear_len, uint32_t load) {
    if (!h || n > VP_COLORS || clear_len < 4 * n) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        if (!g->frame || g->pass || g->compute) return 0;
        MTLRenderPassDescriptor *rd = [MTLRenderPassDescriptor renderPassDescriptor];
        for (size_t i = 0; i < n; i++) {
            if (!colors[i]) continue;
            attach(rd.colorAttachments[i], colors[i], load >> i & 1, g);
            const float *c = clear + 4 * i;
            rd.colorAttachments[i].clearColor = MTLClearColorMake(c[0], c[1], c[2], c[3]);
        }
        if (depth) {
            attach(rd.depthAttachment, depth, load & 128, g);
            rd.depthAttachment.clearDepth = 1.0;
        }
        g->pass = [g->frame renderCommandEncoderWithDescriptor:rd];
        if (!g->pass) { note(g, @"Metal render encoder unavailable"); return 0; }
        [g->pass setFrontFacingWinding:MTLWindingCounterClockwise];
        g->dirty = UINT32_MAX;
        return 1;
    }
}

void vp_pass_end(uint64_t h) {
    if (!h) return;
    VPGpu *g = at(h);
    [g->pass endEncoding];
    g->pass = nil;
    g->pipeline = nil;
}

uint32_t vp_compute_begin(uint64_t h) {
    if (!h) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        if (!g->frame || g->pass || g->compute) return 0;
        g->compute = [g->frame computeCommandEncoder];
        g->pipeline = nil;
        g->dirty = UINT32_MAX;
        return g->compute != nil;
    }
}

void vp_compute_end(uint64_t h) {
    if (!h) return;
    VPGpu *g = at(h);
    [g->compute endEncoding];
    g->compute = nil;
    g->pipeline = nil;
}

void vp_scissor(uint64_t h, uint32_t x, uint32_t y, uint32_t w, uint32_t ht) {
    if (h) [at(h)->pass setScissorRect:(MTLScissorRect){x, y, w, ht}];
}

void vp_set_pipeline(uint64_t h, uint64_t pipeline) {
    if (!h || !pipeline) return;
    VPGpu *g = at(h);
    VPPipeline *p = OBJ(VPPipeline *, pipeline);
    if (g->pipeline == p || !(g->pass ? (id)p->state : g->compute ? (id)p->compute : nil)) return;
    g->pipeline = p;
    g->dirty |= p->mask;
    if (g->compute) { [g->compute setComputePipelineState:p->compute]; return; }
    [g->pass setRenderPipelineState:p->state];
    [g->pass setCullMode:p->cull];
    if (p->depth) [g->pass setDepthStencilState:p->depth];
    [g->pass setDepthBias:p->bias slopeScale:p->slope clamp:0];
}

static void set_slot(uint64_t h, uint32_t i, SlotKind kind, id resource) {
    if (!h || i >= VP_SLOTS) return;
    VPGpu *g = at(h);
    if (g->slots[i].resource == resource && g->slots[i].kind == kind) return;
    g->slots[i] = (Slot){kind, resource};
    g->dirty |= 1u << i;
}

void vp_set_buffer(uint64_t h, uint32_t slot, uint64_t buf) {
    set_slot(h, slot, BUFFER, OBJ(id<MTLBuffer>, buf));
}

void vp_set_texture(uint64_t h, uint32_t slot, uint64_t tex) {
    set_slot(h, slot, TEXTURE, tex ? OBJ(VPTexture *, tex)->texture : nil);
}

void vp_set_sampler(uint64_t h, uint32_t slot) {
    if (h) set_slot(h, slot, SAMPLER, at(h)->linear);
}

void vp_set_sampler_kind(uint64_t h, uint32_t slot, uint32_t kind) {
    if (!h || kind > 15) return;
    VPGpu *g = at(h);
    if (!g->samplers[kind]) {
        MTLSamplerDescriptor *sd = [MTLSamplerDescriptor new];
        sd.minFilter = sd.magFilter = kind & VP_SMP_NEAREST ? MTLSamplerMinMagFilterNearest : MTLSamplerMinMagFilterLinear;
        sd.mipFilter = MTLSamplerMipFilterLinear;
        if (kind & VP_SMP_ANISO && !(kind & VP_SMP_NEAREST)) sd.maxAnisotropy = 2;
        sd.sAddressMode = sd.tAddressMode = sd.rAddressMode = kind & VP_SMP_REPEAT ? MTLSamplerAddressModeRepeat
            : kind & VP_SMP_MIRROR ? MTLSamplerAddressModeMirrorRepeat : MTLSamplerAddressModeClampToEdge;
        g->samplers[kind] = [g->device newSamplerStateWithDescriptor:sd];
    }
    set_slot(h, slot, SAMPLER, g->samplers[kind]);
}

void vp_set_bytes(uint64_t h, uint32_t slot, const uint8_t *bytes, size_t len) {
    if (!h || slot >= VP_SLOTS || !len) return;
    @autoreleasepool {
        if (len <= 4096) {
            NSMutableData *data = [NSMutableData dataWithLength:(len + 15) & ~15ull];
            memcpy(data.mutableBytes, bytes, len);
            set_slot(h, slot, BYTES, data);
        } else {
            id<MTLBuffer> b = [at(h)->device newBufferWithBytes:bytes length:len options:MTLResourceStorageModeShared];
            set_slot(h, slot, BUFFER, b);
        }
    }
}

static void bind_bytes(VPGpu *g, unsigned i, const void *bytes, size_t len) {
    if (g->compute) { [g->compute setBytes:bytes length:len atIndex:i]; return; }
    [g->pass setVertexBytes:bytes length:len atIndex:i];
    [g->pass setFragmentBytes:bytes length:len atIndex:i];
}

static bool bind_slots(VPGpu *g) {
    if (!g->pipeline) return false;
    uint32_t dirty = g->dirty & g->pipeline->mask;
    if (!dirty) return true;
    for (unsigned i = 0; i < VP_SLOTS; i++) {
        if (!(dirty >> i & 1u)) continue;
        Slot *slot = &g->slots[i];
        id resource = slot->resource;
        if (!resource) { note(g, @"Metal pipeline binding is empty"); return false; }
        switch (slot->kind) {
            case BUFFER:
                if (g->compute) { [g->compute setBuffer:resource offset:0 atIndex:i]; break; }
                [g->pass setVertexBuffer:resource offset:0 atIndex:i];
                [g->pass setFragmentBuffer:resource offset:0 atIndex:i];
                break;
            case TEXTURE:
                if (g->compute) { [g->compute setTexture:resource atIndex:i]; break; }
                [g->pass setVertexTexture:resource atIndex:i];
                [g->pass setFragmentTexture:resource atIndex:i];
                break;
            case SAMPLER:
                if (g->compute) { [g->compute setSamplerState:resource atIndex:i]; break; }
                [g->pass setVertexSamplerState:resource atIndex:i];
                [g->pass setFragmentSamplerState:resource atIndex:i];
                break;
            case BYTES: {
                NSData *data = resource;
                bind_bytes(g, i, data.bytes, data.length);
                break;
            }
            case EMPTY: return false;
        }
    }
    // Naga's runtime array lengths follow declaration order, not binding order.
    VPShader *shader = g->pipeline->shader;
    unsigned count = shader->count;
    if (count) {
        uint32_t sizes[VP_SLOTS] = {0};
        for (unsigned i = 0; i < count; i++) {
            Slot *slot = &g->slots[shader->sizes[i]];
            if (slot->kind == BUFFER) sizes[i] = (uint32_t)[(id<MTLBuffer>)slot->resource length];
        }
        bind_bytes(g, SIZES, sizes, sizeof(uint32_t) * count);
    }
    g->dirty &= ~dirty;
    return true;
}

void vp_draw(uint64_t h, uint32_t vertices, uint32_t instances, uint32_t first_vertex, uint32_t first_instance) {
    if (!h || !vertices || !instances) return;
    VPGpu *g = at(h);
    if (!bind_slots(g)) return;
    [g->pass drawPrimitives:g->pipeline->primitive vertexStart:first_vertex vertexCount:vertices
        instanceCount:instances baseInstance:first_instance];
}

void vp_draw_indexed(uint64_t h, uint64_t index_buf, uint32_t first, uint32_t count, uint32_t instances, uint32_t first_instance) {
    if (!h || !index_buf || !count || !instances) return;
    VPGpu *g = at(h);
    if (!bind_slots(g)) return;
    [g->pass drawIndexedPrimitives:g->pipeline->primitive indexCount:count indexType:MTLIndexTypeUInt32
        indexBuffer:OBJ(id<MTLBuffer>, index_buf) indexBufferOffset:(size_t)first * 4
        instanceCount:instances baseVertex:0 baseInstance:first_instance];
}

void vp_dispatch(uint64_t h, uint32_t x, uint32_t y, uint32_t z) {
    if (!h || !x || !y || !z) return;
    VPGpu *g = at(h);
    if (!g->compute || !bind_slots(g)) return;
    [g->compute dispatchThreadgroups:MTLSizeMake(x, y, z) threadsPerThreadgroup:g->pipeline->group];
}

void vp_copy_texture(uint64_t h, uint64_t from, uint64_t to) {
    if (!h || !from || !to) return;
    @autoreleasepool {
        VPGpu *g = at(h);
        id<MTLTexture> src = OBJ(VPTexture *, from)->texture;
        VPTexture *dst = OBJ(VPTexture *, to);
        if (!g->frame || g->pass || src.width != dst->texture.width || src.height != dst->texture.height) return;
        id<MTLBlitCommandEncoder> enc = [g->frame blitCommandEncoder];
        [enc copyFromTexture:src sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0, 0, 0)
            sourceSize:MTLSizeMake(src.width, src.height, 1) toTexture:dst->texture destinationSlice:0
            destinationLevel:0 destinationOrigin:MTLOriginMake(0, 0, 0)];
        [enc endEncoding];
        dst->writer = g->frame;
    }
}

uint64_t vp_texture_read(uint64_t h, uint64_t tex, uint32_t x, uint32_t y, uint32_t w, uint32_t ht, uint8_t *out, size_t cap) {
    if (!h || !tex || !w || !ht || !out) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        id<MTLTexture> src = OBJ(VPTexture *, tex)->texture;
        if ((size_t)x + w > src.width || (size_t)y + ht > src.height) return 0;
        size_t row = w * texel_bytes(src.pixelFormat), pitch = (row + 255) & ~255ull;
        if (cap < row * ht) return 0;
        id<MTLBuffer> dst = [g->device newBufferWithLength:pitch * ht options:MTLResourceStorageModeShared];
        if (!dst) return 0;
        flush(g);
        id<MTLCommandBuffer> cmd = [g->queue commandBuffer];
        id<MTLBlitCommandEncoder> enc = [cmd blitCommandEncoder];
        if (!enc) return 0;
        [enc copyFromTexture:src sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(x, y, 0)
            sourceSize:MTLSizeMake(w, ht, 1) toBuffer:dst destinationOffset:0
            destinationBytesPerRow:pitch destinationBytesPerImage:pitch * ht];
        [enc endEncoding];
        submit(g, cmd);
        vp_gpu_wait(h);
        if (cmd.status != MTLCommandBufferStatusCompleted) return 0;
        for (size_t i = 0; i < ht; i++) memcpy(out + i * row, (uint8_t *)dst.contents + i * pitch, row);
        return row * ht;
    }
}

uint64_t vp_buffer_read(uint64_t h, uint64_t buf, uint64_t offset, uint8_t *out, size_t cap) {
    id<MTLBuffer> src = OBJ(id<MTLBuffer>, buf);
    size_t n = cap & ~(size_t)3;
    if (!h || !src || !n || (offset & 3) || offset + n > src.length || at(h)->frame) return 0;
    @autoreleasepool {
        VPGpu *g = at(h);
        id<MTLBuffer> dst = [g->device newBufferWithLength:n options:MTLResourceStorageModeShared];
        if (!dst) return 0;
        flush(g);
        id<MTLCommandBuffer> cmd = [g->queue commandBuffer];
        id<MTLBlitCommandEncoder> enc = [cmd blitCommandEncoder];
        if (!enc) return 0;
        [enc copyFromBuffer:src sourceOffset:offset toBuffer:dst destinationOffset:0 size:n];
        [enc endEncoding];
        submit(g, cmd);
        vp_gpu_wait(h);
        if (cmd.status != MTLCommandBufferStatusCompleted) return 0;
        memcpy(out, dst.contents, n);
        return n;
    }
}
