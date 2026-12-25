// SPDX-License-Identifier: GPL-3.0-or-later
// Movies through macOS itself, for Macs without FFmpeg. av.m is AVFoundation; none.c says no on the
// other systems. A handle is 0 when something failed, and bvid_av_problem says why.
#pragma once
#include <stddef.h>
#include <stdint.h>

typedef struct {
    int64_t width, height, frames, fps_num, fps_den, streams, has_sound, turned;
    double start;
} bvid_av_info;

int32_t bvid_av_here(void);
uint64_t bvid_av_problem(uint8_t *out, size_t cap);

// container: 0 MPEG-4, 1 QuickTime. codec: 0 none, 1 H.264, 2 H.265, 3 to 7 ProRes from Proxy to 4444.
// quality from 0 to 1, or below 0 for the bit rate. deep: pictures have 16 bits a channel.
// sound: 0 none, 1 AAC, 2 PCM.
uint64_t bvid_av_writer(int32_t w, int32_t h, int32_t fps_num, int32_t fps_den, int32_t container, int32_t codec, double quality, int32_t bitrate,
                        int32_t gop, int32_t b_frames, int32_t deep, int32_t sound, int32_t channels, int32_t rate, int32_t sound_bitrate);
// Rows from the lowest up: straight RGBA of 8 bits, or of 16.
int32_t bvid_av_picture(uint64_t h, const uint8_t *pixels, size_t size);
int32_t bvid_av_samples(uint64_t h, const float *x, size_t count);
// Ends the movie and returns its size in bytes, 0 when it failed.
uint64_t bvid_av_finish(uint64_t h);
void bvid_av_take(uint64_t h, uint8_t *out, size_t size);
void bvid_av_drop(uint64_t h);

uint64_t bvid_av_open(const uint8_t *bytes, size_t size, const uint8_t *path, size_t path_len, int32_t stream);
void bvid_av_describe(uint64_t h, bvid_av_info *out);
int32_t bvid_av_frame(uint64_t h, int64_t n, uint8_t *rgba, size_t size);
void bvid_av_close(uint64_t h);

// Decodes a sound into floats, one for each channel and then the next ones.
uint64_t bvid_av_sound(const uint8_t *bytes, size_t size, const uint8_t *path, size_t path_len, int32_t stream, int32_t *channels, int32_t *rate);
uint64_t bvid_av_sound_count(uint64_t h);
void bvid_av_sound_take(uint64_t h, float *out, size_t count);
