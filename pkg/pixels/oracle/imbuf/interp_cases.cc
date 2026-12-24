/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Runs blenlib/intern/math_interp.cc and BLI_math_interp.hh over random positions. */
#include "BLI_math_interp.hh"

#include "common.hh"

using namespace blender;
using namespace blender::math;

static float position(Rng &r, int size)
{
  static const float special[] = {-1e-9f, -0.0f, 1e10f, -1e10f, 3e9f, -3e9f, INFINITY, -INFINITY, NAN, 1e20f};
  switch (r.below(8)) {
    case 0: return float(r.below(3 * size + 8) - size - 4);
    case 1: return float(r.below(3 * size + 8) - size - 4) + 0.5f;
    case 2: return r.range(-2.5f, 2.5f);
    case 3: return float(size) + r.range(-2.5f, 2.5f);
    case 4: return special[r.below(10)];
    default: return r.range(-2.0f * size, 3.0f * size);
  }
}

static const struct { int w, h; } sizes[] = {{1, 1}, {2, 2}, {3, 5}, {1, 7}, {16, 9}};
static const InterpWrapMode modes[] = {InterpWrapMode::Extend, InterpWrapMode::Repeat, InterpWrapMode::Border};
constexpr int COUNT = 4000;

template<typename F> static void sweep_fl(const std::string &name, F f)
{
  for (int c = 1; c <= 4; c++) {
    Hash hash;
    Rng r(100 + c);
    for (auto [w, h] : sizes) {
      std::vector<float> img = random_floats(r, size_t(w) * h * c, -1.0f, 4.0f);
      for (int i = 0; i < COUNT; i++) {
        float u = position(r, w), v = position(r, h);
        float out[4] = {0, 0, 0, 0};
        f(img.data(), out, w, h, c, u, v);
        hash.floats(out, 4);
      }
    }
    put_hash(name + "_" + std::to_string(c), hash);
  }
}

template<typename F> static void sweep_byte(const std::string &name, F f)
{
  Hash hash;
  Rng r(77);
  for (auto [w, h] : sizes) {
    std::vector<uint8_t> img = random_bytes(r, size_t(w) * h * 4);
    for (int i = 0; i < COUNT; i++) {
      float u = position(r, w), v = position(r, h);
      uchar4 out = f(img.data(), w, h, u, v);
      hash.bytes(&out.x, 4);
    }
  }
  put_hash(name, hash);
}

struct Texture { const float *data; int w, h; };
static void read_pixel(void *userdata, int x, int y, float result[4])
{
  const Texture &t = *static_cast<Texture *>(userdata);
  x = std::min(std::max(x, 0), t.w - 1);
  y = std::min(std::max(y, 0), t.h - 1);
  memcpy(result, t.data + (size_t(y) * t.w + x) * 4, 16);
}

static void ewa()
{
  Rng r(5);
  Hash ellipse;
  for (int i = 0; i < 20000; i++) {
    float A = r.range(0, 4), B = r.range(-4, 4), C = r.range(0, 4), F = r.range(-0.1f, 4), a, b, th, ecc;
    if (r.below(10) == 0) F = 1e-6f;
    if (r.below(10) == 0) B = 0;
    if (r.below(10) == 0) C = A;
    BLI_ewa_imp2radangle(A, B, C, F, &a, &b, &th, &ecc);
    float v[4] = {a, b, th, ecc};
    ellipse.floats(v, 4);
  }
  put_hash("ewa_ellipse", ellipse);

  const int w = 48, h = 31;
  std::vector<float> img = random_floats(r, w * h * 4, 0, 1);
  Texture t{img.data(), w, h};
  std::vector<float> want;
  for (int i = 0; i < 1024; i++) {
    float uv[2] = {r.range(-0.2f, 1.2f), r.range(-0.2f, 1.2f)};
    float s = r.below(4) == 0 ? 0.6f : r.below(2) ? 0.1f : 0.01f;
    float du[2] = {r.range(-s, s), r.range(-s, s)}, dv[2] = {r.range(-s, s), r.range(-s, s)};
    if (r.below(16) == 0) dv[0] = dv[1] = 0;
    int flags = r.below(8);
    float out[4];
    BLI_ewa_filter(w, h, flags & 1, flags & 2, uv, du, dv, read_pixel, &t, out, flags & 4);
    want.insert(want.end(), out, out + 4);
  }
  put_floats("ewa", 32, 32, 4, want.data());
}

void interp_cases()
{
  for (int i = 0; i < 9; i++) {
    InterpWrapMode mu = modes[i / 3], mv = modes[i % 3];
    std::string s = std::to_string(i);
    sweep_fl("nearest_wrapmode" + s, [&](const float *p, float *o, int w, int h, int c, float u, float v) {
      interpolate_nearest_wrapmode_fl(p, o, w, h, c, u, v, mu, mv);
    });
    sweep_fl("bilinear_wrapmode" + s, [&](const float *p, float *o, int w, int h, int c, float u, float v) {
      interpolate_bilinear_wrapmode_fl(p, o, w, h, c, u, v, mu, mv);
    });
    sweep_fl("bspline_wrapmode" + s, [&](const float *p, float *o, int w, int h, int c, float u, float v) {
      interpolate_cubic_bspline_wrapmode_fl(p, o, w, h, c, u, v, mu, mv);
    });
  }
#define FL(NAME, FN) \
  sweep_fl(NAME, [](const float *p, float *o, int w, int h, int c, float u, float v) { FN(p, o, w, h, c, u, v); })
  FL("nearest", interpolate_nearest_fl);
  FL("nearest_border", interpolate_nearest_border_fl);
  FL("nearest_wrap", interpolate_nearest_wrap_fl);
  FL("bilinear", interpolate_bilinear_fl);
  FL("bilinear_border", interpolate_bilinear_border_fl);
  FL("bspline", interpolate_cubic_bspline_fl);
  FL("mitchell", interpolate_cubic_mitchell_fl);
#define BY(NAME, FN) \
  sweep_byte(NAME, [](const uchar *p, int w, int h, float u, float v) { return FN(p, w, h, u, v); })
  BY("nearest_byte", interpolate_nearest_byte);
  BY("nearest_border_byte", interpolate_nearest_border_byte);
  BY("nearest_wrap_byte", interpolate_nearest_wrap_byte);
  BY("bilinear_byte", interpolate_bilinear_byte);
  BY("bilinear_border_byte", interpolate_bilinear_border_byte);
  BY("bilinear_wrap_byte", interpolate_bilinear_wrap_byte);
  BY("bspline_byte", interpolate_cubic_bspline_byte);
  BY("mitchell_byte", interpolate_cubic_mitchell_byte);
  ewa();
}

/* The loops of pkg/pixels/interp_bench.blood. */
struct Bench {
  std::vector<float> f, out;
  std::vector<uchar> b, outb;
};

template<typename F> static void time_fl(const char *name, Bench &d, F fn)
{
  bench_run(name, [&]() {
    for (int y = 0; y < 512; y++) {
      float v = float(y) * 0.47f - 0.5f;
      for (int x = 0; x < 512; x++) {
        float4 p = fn(d.f.data(), 256, 256, float(x) * 0.47f - 0.5f, v);
        memcpy(&d.out[(y * 512 + x) * 4], &p, 16);
      }
    }
  });
}

template<typename F> static void time_byte(const char *name, Bench &d, F fn)
{
  bench_run(name, [&]() {
    for (int y = 0; y < 512; y++) {
      float v = float(y) * 0.47f - 0.5f;
      for (int x = 0; x < 512; x++) {
        uchar4 p = fn(d.b.data(), 256, 256, float(x) * 0.47f - 0.5f, v);
        memcpy(&d.outb[(y * 512 + x) * 4], &p, 4);
      }
    }
  });
}

void interp_benches()
{
  Bench d;
  for (int i = 0; i < 256 * 256 * 4; i++) {
    d.f.push_back(float((i * 7919ull) % 1009) / 1009.0f);
    d.b.push_back(uchar((i * 7919ull) % 251));
  }
  d.out.resize(512 * 512 * 4);
  d.outb.resize(512 * 512 * 4);
#define FL4(FN) [](const float *p, int w, int h, float u, float v) { return FN(p, w, h, u, v); }
#define BY4(FN) [](const uchar *p, int w, int h, float u, float v) { return FN(p, w, h, u, v); }
  time_fl("bilinear_fl", d, FL4(interpolate_bilinear_fl));
  time_fl("bilinear_wrap_fl", d, FL4(interpolate_bilinear_wrap_fl));
  time_fl("cubic_bspline_fl", d, FL4(interpolate_cubic_bspline_fl));
  time_byte("bilinear_byte", d, BY4(interpolate_bilinear_byte));
  time_byte("cubic_mitchell_byte", d, BY4(interpolate_cubic_mitchell_byte));
}
