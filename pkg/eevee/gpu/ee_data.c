// SPDX-License-Identifier: GPL-3.0-or-later
//
// EEVEE's shaders and look-up tables, built into the program. In C for `#embed`: Blood has no way to
// put a file into a program.
#include <stddef.h>
#include <stdint.h>
#include <string.h>

static const unsigned char utility[] = {
#embed "../data/utility.bin"
};
static const unsigned char agx[] = {
#embed "../data/agx.bin"
};
#ifdef __APPLE__
static const unsigned char surface[] = {
#embed "../shaders/msl/surface.metal"
};
static const unsigned char light[] = {
#embed "../shaders/msl/light.metal"
};
static const unsigned char probe[] = {
#embed "../shaders/msl/probe.metal"
};
static const unsigned char film[] = {
#embed "../shaders/msl/film.metal"
};
static const unsigned char shadow[] = {
#embed "../shaders/msl/shadow.metal"
};
#else
static const unsigned char common[] = {
#embed "../shaders/common.wgsl"
};
static const unsigned char surface[] = {
#embed "../shaders/nodes.wgsl"
,
#embed "../shaders/surface.wgsl"
};
static const unsigned char light[] = {
#embed "../shaders/light.wgsl"
};
static const unsigned char probe[] = {
#embed "../shaders/probe.wgsl"
};
static const unsigned char film[] = {
#embed "../shaders/film.wgsl"
};
static const unsigned char shadow[] = {
#embed "../shaders/shadow.wgsl"
};
#endif
static const unsigned char surface_calls[] = {
#embed "../shaders/msl/surface.calls"
};
static const unsigned char light_calls[] = {
#embed "../shaders/msl/light.calls"
};
static const unsigned char probe_calls[] = {
#embed "../shaders/msl/probe.calls"
};
static const unsigned char film_calls[] = {
#embed "../shaders/msl/film.calls"
};
static const unsigned char shadow_calls[] = {
#embed "../shaders/msl/shadow.calls"
};

#define FILE_OF(x) { x, sizeof(x) }
// The places are gpu.blood's constants. On macOS the common part is already in each shader.
static const struct { const unsigned char *bytes; size_t len; } files[] = {
    FILE_OF(utility),
#ifdef __APPLE__
    { utility, 0 },
#else
    FILE_OF(common),
#endif
    FILE_OF(surface), FILE_OF(light), FILE_OF(probe), FILE_OF(film),
    FILE_OF(surface_calls), FILE_OF(light_calls), FILE_OF(probe_calls), FILE_OF(film_calls), FILE_OF(agx),
    FILE_OF(shadow), FILE_OF(shadow_calls),
};

// How long a file is; at most `cap` bytes of it are copied.
uint64_t ee_data(uint32_t index, uint8_t *out, size_t cap) {
    if (index >= sizeof(files) / sizeof(files[0])) return 0;
    size_t n = files[index].len;
    if (cap) memcpy(out, files[index].bytes, n < cap ? n : cap);
    return n;
}
