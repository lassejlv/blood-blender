// SPDX-License-Identifier: GPL-3.0-or-later
// The other systems have no AVFoundation.
#include "av.h"

int32_t bvid_av_here(void) { return 0; }
uint64_t bvid_av_problem(uint8_t *out, size_t cap) { (void)out; (void)cap; return 0; }
uint64_t bvid_av_writer(int32_t a, int32_t b, int32_t c, int32_t d, int32_t e, int32_t f, double g, int32_t h, int32_t i, int32_t j, int32_t k, int32_t l, int32_t m, int32_t n, int32_t o) {
    (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)g; (void)h; (void)i; (void)j; (void)k; (void)l; (void)m; (void)n; (void)o;
    return 0;
}
int32_t bvid_av_picture(uint64_t h, const uint8_t *p, size_t n) { (void)h; (void)p; (void)n; return 0; }
int32_t bvid_av_samples(uint64_t h, const float *x, size_t n) { (void)h; (void)x; (void)n; return 0; }
uint64_t bvid_av_finish(uint64_t h) { (void)h; return 0; }
void bvid_av_take(uint64_t h, uint8_t *out, size_t n) { (void)h; (void)out; (void)n; }
void bvid_av_drop(uint64_t h) { (void)h; }
uint64_t bvid_av_open(const uint8_t *b, size_t n, const uint8_t *p, size_t m, int32_t s) { (void)b; (void)n; (void)p; (void)m; (void)s; return 0; }
void bvid_av_describe(uint64_t h, bvid_av_info *out) { (void)h; (void)out; }
int32_t bvid_av_frame(uint64_t h, int64_t n, uint8_t *rgba, size_t size) { (void)h; (void)n; (void)rgba; (void)size; return 0; }
void bvid_av_close(uint64_t h) { (void)h; }
uint64_t bvid_av_sound(const uint8_t *b, size_t n, const uint8_t *p, size_t m, int32_t s, int32_t *c, int32_t *r) { (void)b; (void)n; (void)p; (void)m; (void)s; (void)c; (void)r; return 0; }
uint64_t bvid_av_sound_count(uint64_t h) { (void)h; return 0; }
void bvid_av_sound_take(uint64_t h, float *out, size_t n) { (void)h; (void)out; (void)n; }
