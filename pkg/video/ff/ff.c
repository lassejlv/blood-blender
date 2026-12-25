// SPDX-License-Identifier: GPL-3.0-or-later
// The way to the system's FFmpeg. It is C because the libraries are found with dlopen when they are
// first needed, take pointers to pointers and call back into the program; what is done with them is
// in Blood. Every pointer is a uint64_t on the other side, 0 for none.

#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "fields.h"

typedef uint64_t ref;
#define P(x) ((void *)(uintptr_t)(x))
#define R(x) ((ref)(uintptr_t)(x))
typedef struct { int num, den; } rational;

// Library, required, name, result, parameters.
#define FUNCTIONS(F) \
    F(UTIL, 1, av_frame_alloc, void *, (void)) \
    F(UTIL, 1, av_frame_free, void, (void **)) \
    F(UTIL, 1, av_frame_unref, void, (void *)) \
    F(UTIL, 1, av_frame_move_ref, void, (void *, void *)) \
    F(UTIL, 1, av_frame_get_buffer, int, (void *, int)) \
    F(UTIL, 1, av_frame_make_writable, int, (void *)) \
    F(UTIL, 1, av_cpu_max_align, size_t, (void)) \
    F(UTIL, 1, av_dict_set, int, (void **, const char *, const char *, int)) \
    F(UTIL, 1, av_dict_get, void *, (void *, const char *, const void *, int)) \
    F(UTIL, 1, av_dict_free, void, (void **)) \
    F(UTIL, 1, av_reduce, int, (int *, int *, int64_t, int64_t, int64_t)) \
    F(UTIL, 1, av_d2q, rational, (double, int)) \
    F(UTIL, 1, av_get_pix_fmt, int, (const char *)) \
    F(UTIL, 1, av_get_pix_fmt_name, const char *, (int)) \
    F(UTIL, 1, av_pix_fmt_desc_get, const void *, (int)) \
    F(UTIL, 1, av_get_sample_fmt_name, const char *, (int)) \
    F(UTIL, 1, av_get_bytes_per_sample, int, (int)) \
    F(UTIL, 1, av_sample_fmt_is_planar, int, (int)) \
    F(UTIL, 1, av_strerror, int, (int, char *, size_t)) \
    F(UTIL, 1, av_log_set_callback, void, (void (*)(void *, int, const char *, va_list))) \
    F(UTIL, 1, av_malloc, void *, (size_t)) \
    F(UTIL, 1, av_free, void, (void *)) \
    F(UTIL, 1, av_strdup, char *, (const char *)) \
    F(UTIL, 1, av_opt_set_int, int, (void *, const char *, int64_t, int)) \
    F(UTIL, 0, av_channel_layout_from_mask, int, (void *, uint64_t)) \
    F(UTIL, 0, av_channel_layout_copy, int, (void *, const void *)) \
    F(UTIL, 1, av_display_rotation_get, double, (const int32_t *)) \
    F(CODEC, 1, avcodec_version, unsigned, (void)) \
    F(CODEC, 1, avcodec_find_encoder, const void *, (int)) \
    F(CODEC, 1, avcodec_find_decoder, const void *, (int)) \
    F(CODEC, 1, avcodec_find_encoder_by_name, const void *, (const char *)) \
    F(CODEC, 1, avcodec_find_decoder_by_name, const void *, (const char *)) \
    F(CODEC, 1, avcodec_descriptor_get_by_name, const int *, (const char *)) \
    F(CODEC, 1, avcodec_get_name, const char *, (int)) \
    F(CODEC, 1, avcodec_alloc_context3, void *, (const void *)) \
    F(CODEC, 1, avcodec_free_context, void, (void **)) \
    F(CODEC, 1, avcodec_open2, int, (void *, const void *, void **)) \
    F(CODEC, 1, avcodec_parameters_from_context, int, (void *, const void *)) \
    F(CODEC, 1, avcodec_parameters_to_context, int, (void *, const void *)) \
    F(CODEC, 1, avcodec_send_frame, int, (void *, const void *)) \
    F(CODEC, 1, avcodec_receive_packet, int, (void *, void *)) \
    F(CODEC, 1, avcodec_send_packet, int, (void *, const void *)) \
    F(CODEC, 1, avcodec_receive_frame, int, (void *, void *)) \
    F(CODEC, 1, avcodec_flush_buffers, void, (void *)) \
    F(CODEC, 1, avcodec_fill_audio_frame, int, (void *, int, int, const uint8_t *, int, int)) \
    F(CODEC, 0, avcodec_get_supported_config, int, (const void *, const void *, int, unsigned, const void **, int *)) \
    F(CODEC, 1, av_packet_alloc, void *, (void)) \
    F(CODEC, 1, av_packet_free, void, (void **)) \
    F(CODEC, 1, av_packet_unref, void, (void *)) \
    F(CODEC, 1, av_packet_rescale_ts, void, (void *, rational, rational)) \
    F(CODEC, 0, av_packet_side_data_new, void *, (void **, int *, int, size_t, int)) \
    F(CODEC, 0, av_packet_side_data_get, const void *, (const void *, int, int)) \
    F(FORMAT, 1, av_guess_format, const void *, (const char *, const char *, const char *)) \
    F(FORMAT, 1, avformat_alloc_context, void *, (void)) \
    F(FORMAT, 1, avformat_free_context, void, (void *)) \
    F(FORMAT, 1, avformat_new_stream, void *, (void *, const void *)) \
    F(FORMAT, 1, avformat_write_header, int, (void *, void **)) \
    F(FORMAT, 1, av_interleaved_write_frame, int, (void *, void *)) \
    F(FORMAT, 1, av_write_trailer, int, (void *)) \
    F(FORMAT, 1, avformat_open_input, int, (void **, const char *, const void *, void **)) \
    F(FORMAT, 1, avformat_find_stream_info, int, (void *, void **)) \
    F(FORMAT, 1, avformat_close_input, void, (void **)) \
    F(FORMAT, 1, av_read_frame, int, (void *, void *)) \
    F(FORMAT, 1, av_seek_frame, int, (void *, int, int64_t, int)) \
    F(FORMAT, 1, av_guess_frame_rate, rational, (void *, void *, void *)) \
    F(FORMAT, 1, av_index_search_timestamp, int, (void *, int64_t, int)) \
    F(FORMAT, 0, avformat_index_get_entries_count, int, (const void *)) \
    F(FORMAT, 0, avformat_index_get_entry, const void *, (void *, int)) \
    F(FORMAT, 1, avio_alloc_context, void *, (unsigned char *, int, int, void *, int (*)(void *, uint8_t *, int), int (*)(void *, const uint8_t *, int), int64_t (*)(void *, int64_t, int))) \
    F(FORMAT, 1, avio_context_free, void, (void **)) \
    F(FORMAT, 1, avio_seek, int64_t, (void *, int64_t, int)) \
    F(SCALE, 1, sws_alloc_context, void *, (void)) \
    F(SCALE, 1, sws_init_context, int, (void *, void *, void *)) \
    F(SCALE, 1, sws_freeContext, void, (void *)) \
    F(SCALE, 1, sws_getCoefficients, const int *, (int)) \
    F(SCALE, 1, sws_getColorspaceDetails, int, (void *, int **, int *, int **, int *, int *, int *, int *)) \
    F(SCALE, 1, sws_setColorspaceDetails, int, (void *, const int *, int, const int *, int, int, int, int)) \
    F(SCALE, 1, sws_scale, int, (void *, const uint8_t *const *, const int *, int, int, uint8_t *const *, const int *)) \
    F(SCALE, 0, sws_scale_frame, int, (void *, void *, const void *))

#define DECLARE(lib, need, name, result, params) static result(*name) params;
FUNCTIONS(DECLARE)

enum { UTIL, CODEC, FORMAT, SCALE, LIBRARIES };
static const char *const NAMES[LIBRARIES] = {"avutil", "avcodec", "avformat", "swscale"};
// The major versions that belong together, newest first.
static const int SETS[][LIBRARIES] = {{61, 63, 63, 10}, {60, 62, 62, 9}, {59, 61, 61, 8}, {58, 60, 60, 7}, {57, 59, 59, 6}, {56, 58, 58, 5}};

// libavcodec needs libswresample, and does not look for it beside itself. Its major version by libavutil's.
static int resample_version(int util) { return util >= 59 ? util - 54 : util >= 57 ? 4 : 3; }

static pthread_once_t once = PTHREAD_ONCE_INIT;
static int ready;
static unsigned version;
static const bvid_field *fields;
static char problem[512];
static _Thread_local char last_error[1024];

static void on_log(void *who, int level, const char *format, va_list args) {
    (void)who;
    if (level > 16) return; // AV_LOG_ERROR
    int n = vsnprintf(last_error, sizeof last_error, format, args);
    if (n >= (int)sizeof last_error) n = sizeof last_error - 1;
    while (n > 0 && last_error[n - 1] == '\n') last_error[--n] = 0;
}

static void *open_library(const char *folder, const char *name, int major) {
    char path[1024];
#ifdef __APPLE__
    const char *shape = "%s%slib%s.%d.dylib";
#else
    const char *shape = "%s%slib%s.so.%d";
#endif
    snprintf(path, sizeof path, shape, folder, *folder ? "/" : "", name, major);
    return dlopen(path, RTLD_NOW | RTLD_GLOBAL);
}

static int bind(void *libraries[LIBRARIES]) {
#define BIND(lib, need, name, result, params) \
    name = (result(*) params)dlsym(libraries[lib], #name); \
    if (need && !name) { snprintf(problem, sizeof problem, "the FFmpeg on this machine lacks %s", #name); return 0; }
    FUNCTIONS(BIND)
    return 1;
}

static void load(void) {
    const char *chosen = getenv("BLOOD_FFMPEG");
    const char *folders[] = {
        chosen ? chosen : "",
#ifdef __APPLE__
        "/opt/homebrew/lib", "/usr/local/lib", "/opt/local/lib",
#endif
    };
    for (size_t f = 0; f < sizeof folders / sizeof *folders; f++) {
        for (size_t s = 0; s < sizeof SETS / sizeof *SETS; s++) {
            void *libraries[LIBRARIES];
            int found = 0;
            libraries[UTIL] = open_library(folders[f], NAMES[UTIL], SETS[s][UTIL]);
            if (libraries[UTIL]) open_library(folders[f], "swresample", resample_version(SETS[s][UTIL]));
            while (found < LIBRARIES && (libraries[found] = open_library(folders[f], NAMES[found], SETS[s][found]))) found++;
            if (found == LIBRARIES && bind(libraries)) {
                version = avcodec_version();
                fields = bvid_fields[(version >> 16) - BVID_FIRST];
                av_log_set_callback(on_log);
                ready = 1;
                return;
            }
            while (found > 0) dlclose(libraries[--found]);
        }
        if (chosen) break;
    }
    if (!problem[0])
        snprintf(problem, sizeof problem, "FFmpeg is not on this machine%s%s: install its libraries (libavcodec %d to %d, with avformat, avutil and swscale), or set BLOOD_FFMPEG to their folder",
                 chosen ? " in " : "", chosen ? chosen : "", BVID_FIRST, BVID_LAST);
}

// 1 when FFmpeg can be used; bvid_problem says why not.
int32_t bvid_load(void) { pthread_once(&once, load); return ready; }

static uint64_t give(const char *s, uint8_t *out, size_t cap) {
    size_t n = s ? strlen(s) : 0;
    if (n > cap) n = cap;
    if (n) memcpy(out, s, n);
    return n;
}
uint64_t bvid_problem(uint8_t *out, size_t cap) { return give(problem, out, cap); }
// MOV_thread_count: one for each processor, but no more than FFmpeg recommends.
int32_t bvid_threads(void) { long n = sysconf(_SC_NPROCESSORS_ONLN); return n < 1 ? 1 : n > 16 ? 16 : (int32_t)n; }
uint32_t bvid_version(void) { return version; }

// A short-lived copy with a zero behind it. Eight can be in use at a time.
static const char *text(const uint8_t *s, size_t n) {
    static _Thread_local char ring[8][2048];
    static _Thread_local unsigned at;
    char *t = ring[at++ % 8];
    if (n > 2047) n = 2047;
    if (n) memcpy(t, s, n);
    t[n] = 0;
    return t;
}

// ---- Memory ----------------------------------------------------------------------------------

// A codec before FFmpeg 6.1 has no side data, though 60 is its number too.
static int absent(uint32_t field) {
    return !fields[field].size || (version < ((60u << 16) | (29u << 8)) && field >= BVID_SIDE_DATA && field <= BVID_SIDE_DATA + 1);
}

int64_t bvid_get(uint32_t field, ref p) {
    if (!p || absent(field)) return 0;
    const bvid_field f = fields[field];
    const uint8_t *at = (const uint8_t *)P(p) + f.at;
    if (f.size == 8) { int64_t v; memcpy(&v, at, 8); return v; }
    if (f.size == 4) { if (f.sign) { int32_t v; memcpy(&v, at, 4); return v; } uint32_t v; memcpy(&v, at, 4); return v; }
    if (f.size == 2) { uint16_t v; memcpy(&v, at, 2); return v; }
    return *at;
}

void bvid_set(uint32_t field, ref p, int64_t v) {
    if (!p || absent(field)) return;
    memcpy((uint8_t *)P(p) + fields[field].at, &v, fields[field].size);
}

// The pointer that is `at` bytes behind p.
ref bvid_follow(ref p, uint64_t at) { void *v; memcpy(&v, (uint8_t *)P(p) + at, sizeof v); return R(v); }
uint64_t bvid_text(ref s, uint8_t *out, size_t cap) { return give(P(s), out, cap); }
void bvid_read(ref p, uint8_t *out, size_t n) { if (n) memcpy(out, P(p), n); }
void bvid_write(ref p, const uint8_t *in, size_t n) { if (n) memcpy(P(p), in, n); }

// Rows of pixels between a frame and a tight image, whose first row is the lowest.
void bvid_rows_out(ref p, int64_t stride, uint8_t *out, size_t size, uint64_t row, uint64_t rows) {
    for (uint64_t y = 0; y < rows && (y + 1) * row <= size; y++) memcpy(out + y * row, (uint8_t *)P(p) + stride * (int64_t)(rows - 1 - y), row);
}
void bvid_rows_in(ref p, int64_t stride, const uint8_t *in, size_t size, uint64_t row, uint64_t rows) {
    for (uint64_t y = 0; y < rows && (y + 1) * row <= size; y++) memcpy((uint8_t *)P(p) + stride * (int64_t)(rows - 1 - y), in + y * row, row);
}

// ---- Files in memory ---------------------------------------------------------------------------

typedef struct { uint8_t *data; int64_t size, room, at; int writes; void *io; } memory;

static int io_read(void *o, uint8_t *to, int n) {
    memory *m = o;
    if (m->at >= m->size) return -541478725; // AVERROR_EOF
    if (n > m->size - m->at) n = (int)(m->size - m->at);
    memcpy(to, m->data + m->at, (size_t)n);
    m->at += n;
    return n;
}

static int io_write(void *o, const uint8_t *from, int n) {
    memory *m = o;
    if (m->at + n > m->room) {
        int64_t room = m->room * 2 > m->at + n ? m->room * 2 : m->at + n + 65536;
        uint8_t *data = realloc(m->data, (size_t)room);
        if (!data) return -12;
        memset(data + m->room, 0, (size_t)(room - m->room));
        m->data = data;
        m->room = room;
    }
    memcpy(m->data + m->at, from, (size_t)n);
    m->at += n;
    if (m->at > m->size) m->size = m->at;
    return n;
}

static int64_t io_seek(void *o, int64_t at, int from) {
    memory *m = o;
    if (from & 0x10000) return m->size; // AVSEEK_SIZE
    from &= 3;
    if (from == SEEK_CUR) at += m->at; else if (from == SEEK_END) at += m->size;
    if (at < 0) return -22;
    return m->at = at;
}

static ref memory_open(uint8_t *data, int64_t size, int writes) {
    memory *m = calloc(1, sizeof *m);
    unsigned char *buffer = av_malloc(65536);
    m->data = data;
    m->size = size;
    m->writes = writes;
    m->io = avio_alloc_context(buffer, 65536, writes, m, writes ? NULL : io_read, writes ? io_write : NULL, io_seek);
    return R(m);
}
// The bytes stay the caller's, and have to stay where they are until it is closed.
ref bvid_memory_in(const uint8_t *data, size_t size) { return memory_open((uint8_t *)data, (int64_t)size, 0); }
ref bvid_memory_out(void) { return memory_open(NULL, 0, 1); }
ref bvid_memory_io(ref m) { return R(((memory *)P(m))->io); }
uint64_t bvid_memory_size(ref m) { return (uint64_t)((memory *)P(m))->size; }
int64_t bvid_memory_tell(ref m) { return avio_seek(((memory *)P(m))->io, 0, SEEK_CUR); }
void bvid_memory_take(ref m, uint8_t *out, size_t n) { if (n) memcpy(out, ((memory *)P(m))->data, n); }
void bvid_memory_close(ref r) {
    memory *m = P(r);
    if (!m) return;
    void *buffer = P(bvid_follow(R(m->io), 8));
    av_free(buffer);
    avio_context_free(&m->io);
    if (m->writes) free(m->data);
    free(m);
}

// ---- Codecs --------------------------------------------------------------------------------------

uint64_t bvid_error(int32_t code, uint8_t *out, size_t cap) {
    char s[128] = "";
    av_strerror(code, s, sizeof s);
    return give(s, out, cap);
}
uint64_t bvid_last_error(uint8_t *out, size_t cap) { return give(last_error, out, cap); }
void bvid_clear_error(void) { last_error[0] = 0; }
int32_t bvid_codec_id(const uint8_t *s, size_t n) { const int *d = avcodec_descriptor_get_by_name(text(s, n)); return d ? *d : 0; }
uint64_t bvid_codec_name(int32_t id, uint8_t *out, size_t cap) { return give(avcodec_get_name(id), out, cap); }
ref bvid_encoder(int32_t id) { return R(avcodec_find_encoder(id)); }
ref bvid_decoder(int32_t id) { return R(avcodec_find_decoder(id)); }
ref bvid_encoder_named(const uint8_t *s, size_t n) { return R(avcodec_find_encoder_by_name(text(s, n))); }
ref bvid_decoder_named(const uint8_t *s, size_t n) { return R(avcodec_find_decoder_by_name(text(s, n))); }
int32_t bvid_pix_fmt(const uint8_t *s, size_t n) { return av_get_pix_fmt(text(s, n)); }
uint64_t bvid_pix_fmt_name(int32_t f, uint8_t *out, size_t cap) { return give(av_get_pix_fmt_name(f), out, cap); }
ref bvid_pix_fmt_desc(int32_t f) { return R(av_pix_fmt_desc_get(f)); }
uint64_t bvid_sample_fmt_name(int32_t f, uint8_t *out, size_t cap) { return give(av_get_sample_fmt_name(f), out, cap); }

// The values a codec offers: 0 pixel formats, 2 sample rates, 3 sample formats. -1 is any.
int32_t bvid_offers(ref c, ref codec, int32_t what, int32_t *out, size_t cap) {
    const int32_t *list = NULL;
    if (avcodec_get_supported_config) avcodec_get_supported_config(P(c), P(codec), what, 0, (const void **)&list, NULL);
    else list = P(bvid_get(what == 0 ? BVID_PIX_FMTS : what == 2 ? BVID_RATES : BVID_SAMPLE_FMTS, codec));
    if (!list) return -1;
    int32_t n = 0;
    while ((size_t)n < cap && list[n] != (what == 2 ? 0 : -1)) { out[n] = list[n]; n++; }
    return n;
}

ref bvid_context(ref codec) { return R(avcodec_alloc_context3(P(codec))); }
void bvid_context_free(ref c) { void *p = P(c); if (p) avcodec_free_context(&p); }
int32_t bvid_context_open(ref c, ref codec, ref options) {
    void *d = P(options);
    int r = avcodec_open2(P(c), P(codec), d ? &d : NULL);
    if (d) av_dict_free(&d);
    return r;
}
int32_t bvid_layout(ref c, uint64_t mask, int32_t channels) {
    if (av_channel_layout_from_mask) return av_channel_layout_from_mask((uint8_t *)P(c) + fields[BVID_CONTEXT_LAYOUT].at, mask);
    bvid_set(BVID_CONTEXT_LAYOUT + 1, c, channels);
    bvid_set(BVID_CONTEXT_LAYOUT + 2, c, (int64_t)mask);
    return 0;
}
int32_t bvid_to_parameters(ref par, ref c) { return avcodec_parameters_from_context(P(par), P(c)); }
int32_t bvid_from_parameters(ref c, ref par) { return avcodec_parameters_to_context(P(c), P(par)); }
int32_t bvid_send_frame(ref c, ref f) { return avcodec_send_frame(P(c), P(f)); }
int32_t bvid_receive_packet(ref c, ref p) { return avcodec_receive_packet(P(c), P(p)); }
int32_t bvid_send_packet(ref c, ref p) { return avcodec_send_packet(P(c), P(p)); }
int32_t bvid_receive_frame(ref c, ref f) { return avcodec_receive_frame(P(c), P(f)); }
void bvid_flush(ref c) { avcodec_flush_buffers(P(c)); }

// Encodes samples that lie as the codec wants them: one channel after the other when it is planar.
int32_t bvid_send_samples(ref c, const uint8_t *data, size_t size, int32_t samples, int64_t pts) {
    void *f = av_frame_alloc();
    int channels = (int)bvid_get(BVID_CONTEXT_LAYOUT + 1, c);
    int format = (int)bvid_get(BVID_CONTEXT_SAMPLE_FMT, c);
    bvid_set(BVID_FRAME_PTS, R(f), pts);
    bvid_set(BVID_FRAME_SAMPLES, R(f), samples);
    bvid_set(BVID_FRAME_FORMAT, R(f), format);
    if (av_channel_layout_copy) av_channel_layout_copy((uint8_t *)f + fields[BVID_FRAME_LAYOUT].at, (uint8_t *)P(c) + fields[BVID_CONTEXT_LAYOUT].at);
    else {
        bvid_set(BVID_FRAME_LAYOUT + 1, R(f), channels);
        bvid_set(BVID_FRAME_LAYOUT + 2, R(f), bvid_get(BVID_CONTEXT_LAYOUT + 2, c));
    }
    int r = avcodec_fill_audio_frame(f, channels, format, data, (int)size, 1);
    if (r >= 0) r = avcodec_send_frame(P(c), f);
    av_frame_free(&f);
    return r;
}

ref bvid_frame(void) { return R(av_frame_alloc()); }
void bvid_frame_free(ref f) { void *p = P(f); if (p) av_frame_free(&p); }
void bvid_frame_unref(ref f) { av_frame_unref(P(f)); }
void bvid_frame_move(ref to, ref from) { av_frame_move_ref(P(to), P(from)); }
int32_t bvid_frame_writable(ref f) { return av_frame_make_writable(P(f)); }
// Blender asks for 64 bytes at least, see ffmpeg_get_buffer_alignment.
int32_t bvid_frame_buffer(ref f) { size_t a = av_cpu_max_align(); return av_frame_get_buffer(P(f), a < 64 ? 64 : (int)a); }

ref bvid_packet(void) { return R(av_packet_alloc()); }
void bvid_packet_free(ref p) { void *x = P(p); if (x) av_packet_free(&x); }
void bvid_packet_unref(ref p) { av_packet_unref(P(p)); }
void bvid_packet_rescale(ref p, int32_t a, int32_t b, int32_t c, int32_t d) { av_packet_rescale_ts(P(p), (rational){a, b}, (rational){c, d}); }

ref bvid_option(ref options, const uint8_t *k, size_t kn, const uint8_t *v, size_t vn) {
    void *d = P(options);
    av_dict_set(&d, text(k, kn), text(v, vn), 0);
    return R(d);
}
// The next entry of a dictionary: a pointer to its name, then one to its value.
ref bvid_option_next(ref options, ref before) { return R(av_dict_get(P(options), "", P(before), 2)); }

int64_t bvid_reduce(int64_t num, int64_t den) {
    int n = 0, d = 0;
    int exact = av_reduce(&n, &d, num, den, INT32_MAX);
    return exact ? ((int64_t)n << 32) | (uint32_t)d : 0;
}
int64_t bvid_ratio(double x, int32_t max) { rational r = av_d2q(x, max); return ((int64_t)r.num << 32) | (uint32_t)r.den; }

// ---- Containers ------------------------------------------------------------------------------------

ref bvid_guess_format(const uint8_t *s, size_t n) { return R(av_guess_format(NULL, text(s, n), NULL)); }
ref bvid_format(void) { return R(avformat_alloc_context()); }
void bvid_format_free(ref f) { avformat_free_context(P(f)); }
void bvid_format_url(ref f, const uint8_t *s, size_t n) { bvid_set(BVID_FORMAT_URL, f, (int64_t)R(av_strdup(text(s, n)))); }
// Adds text to what the container says about itself.
void bvid_format_note(ref f, const uint8_t *k, size_t kn, const uint8_t *v, size_t vn) {
    bvid_set(BVID_FORMAT_METADATA, f, (int64_t)bvid_option((ref)bvid_get(BVID_FORMAT_METADATA, f), k, kn, v, vn));
}
ref bvid_stream_new(ref f) { return R(avformat_new_stream(P(f), NULL)); }
ref bvid_stream(ref f, uint32_t i) { return bvid_follow((ref)bvid_get(BVID_FORMAT_STREAMS, f), 8 * (uint64_t)i); }
int32_t bvid_write_header(ref f) { return avformat_write_header(P(f), NULL); }
int32_t bvid_write_packet(ref f, ref p) { return av_interleaved_write_frame(P(f), P(p)); }
int32_t bvid_write_trailer(ref f) { return av_write_trailer(P(f)); }

// Opens a container from memory, or from its path when there is none. Returns 0 when it cannot.
ref bvid_open(ref memory_in, const uint8_t *path, size_t n, ref decoder, int32_t *code) {
    void *f = avformat_alloc_context();
    if (decoder) {
        bvid_set(BVID_FORMAT_VIDEO_CODEC - 1, R(f), bvid_get(BVID_CODEC_ID, decoder));
        bvid_set(BVID_FORMAT_VIDEO_CODEC, R(f), (int64_t)decoder);
    }
    if (memory_in) {
        avio_seek(P(bvid_memory_io(memory_in)), 0, SEEK_SET);
        bvid_set(BVID_FORMAT_PB, R(f), (int64_t)bvid_memory_io(memory_in));
    }
    int r = avformat_open_input(&f, text(path, n), NULL, NULL);
    if (r == 0) {
        r = avformat_find_stream_info(f, NULL);
        if (r < 0) avformat_close_input(&f);
    }
    *code = r;
    return r < 0 ? 0 : R(f);
}
void bvid_close(ref f) { void *p = P(f); if (p) avformat_close_input(&p); }
int32_t bvid_read_packet(ref f, ref p) { return av_read_frame(P(f), P(p)); }
int32_t bvid_seek(ref f, int32_t stream, int64_t at) { return av_seek_frame(P(f), stream, at, 1); }
int64_t bvid_frame_rate(ref f, ref stream) { rational r = av_guess_frame_rate(P(f), P(stream), NULL); return ((int64_t)r.num << 32) | (uint32_t)r.den; }
int32_t bvid_index_search(ref stream, int64_t at) { return av_index_search_timestamp(P(stream), at, 1); }
int32_t bvid_index_count(ref stream) { return avformat_index_get_entries_count ? avformat_index_get_entries_count(P(stream)) : 0; }
ref bvid_index_entry(ref stream, int32_t i) { return avformat_index_get_entry ? R(avformat_index_get_entry(P(stream), i)) : 0; }

// How far a stream asks to be turned, as FFmpeg counts it.
double bvid_rotation(ref par) {
    if (!av_packet_side_data_get || absent(BVID_SIDE_DATA)) return 0;
    const void *d = av_packet_side_data_get(P(bvid_get(BVID_SIDE_DATA, par)), (int)bvid_get(BVID_SIDE_DATA + 1, par), 5);
    return d ? av_display_rotation_get(P(bvid_follow(R(d), 0))) : 0;
}
// Room for side data of a stream, or 0 when this FFmpeg has none.
ref bvid_side_data(ref par, int32_t type, uint64_t size) {
    if (!av_packet_side_data_new || absent(BVID_SIDE_DATA)) return 0;
    uint8_t *p = P(par);
    void *d = av_packet_side_data_new((void **)(p + fields[BVID_SIDE_DATA].at), (int *)(p + fields[BVID_SIDE_DATA + 1].at), type, size, 0);
    if (!d) return 0;
    ref data = bvid_follow(R(d), 0);
    memset(P(data), 0, size);
    return data;
}

// ---- Pixels --------------------------------------------------------------------------------------------

// sws_create_context and ffmpeg_sws_get_context of ffmpeg_swscale.cc.
ref bvid_scaler(int32_t w, int32_t h, int32_t from, int32_t from_full, int32_t from_space, int32_t to_w, int32_t to_h, int32_t to, int32_t to_full, int32_t to_space, int32_t flags, int32_t threads) {
    void *c = sws_alloc_context();
    if (!c) return 0;
    av_opt_set_int(c, "srcw", w, 0);
    av_opt_set_int(c, "srch", h, 0);
    av_opt_set_int(c, "src_format", from, 0);
    av_opt_set_int(c, "dstw", to_w, 0);
    av_opt_set_int(c, "dsth", to_h, 0);
    av_opt_set_int(c, "dst_format", to, 0);
    av_opt_set_int(c, "sws_flags", flags, 0);
    if (sws_scale_frame) av_opt_set_int(c, "threads", threads, 0);
    if (sws_init_context(c, NULL, NULL) < 0) { sws_freeContext(c); return 0; }
    int *inverse, *table, from_range, to_range, brightness, contrast, saturation;
    if (sws_getColorspaceDetails(c, &inverse, &from_range, &table, &to_range, &brightness, &contrast, &saturation) >= 0) {
        const int *a = from_space >= 0 ? sws_getCoefficients(from_space) : inverse;
        const int *b = to_space >= 0 ? sws_getCoefficients(to_space) : table;
        sws_setColorspaceDetails(c, a, from_full ? 1 : from_range, b, to_full ? 1 : to_range, brightness, contrast, saturation);
    }
    return R(c);
}
void bvid_scaler_free(ref c) { sws_freeContext(P(c)); }
int32_t bvid_scale(ref c, ref to, ref from) {
    if (sws_scale_frame) return sws_scale_frame(P(c), P(to), P(from));
    uint8_t *f = P(from), *t = P(to);
    return sws_scale(P(c), (void *)(f + fields[BVID_FRAME_DATA].at), (void *)(f + fields[BVID_FRAME_LINESIZE].at), 0, (int)bvid_get(BVID_FRAME_HEIGHT, from),
                     (void *)(t + fields[BVID_FRAME_DATA].at), (void *)(t + fields[BVID_FRAME_LINESIZE].at));
}
