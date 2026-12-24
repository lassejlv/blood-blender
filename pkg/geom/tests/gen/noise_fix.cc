// SPDX-License-Identifier: GPL-3.0-or-later
// Fixtures for noise/: every function of BLI_noise.hh and BLI_noise_c.hh.
//   build_oracle.sh noise_fix.cc -I. -o /tmp/noise_fix && /tmp/noise_fix ../data
#include "BLI_math_matrix_types.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_noise.hh"
#include "BLI_noise_c.hh"
#include "fix.hh"
#include <cfloat>
#include <cmath>

using namespace blender;
static const char *GEN = "noise_fix.cc";

// Positions: mostly near the origin, some on integers, some far out, some that are no numbers.
static float coord(Rng &r, bool wild)
{
  switch (r.below(wild ? 20 : 12)) {
    case 0: return float(r.below(21) - 10);
    case 1: return r.range(-1000.0f, 1000.0f);
    case 2: return r.range(-0.01f, 0.01f);
    case 12: return r.range(-2.0e5f, 2.0e5f);
    case 13: return r.range(-3.0e6f, 3.0e6f);
    case 14: return r.range(-1.0e12f, 1.0e12f);
    case 15: { const float s[] = {0.0f, -0.0f, 100000.0f, -100000.0f, 1000000.0f, -1000000.0f, 99999.99f, 2147483648.0f};
      return s[r.below(8)]; }
    case 16: { const float s[] = {INFINITY, -INFINITY, NAN, 1.0e-42f, -1.0e-42f, FLT_MAX, -FLT_MAX, 16777216.0f};
      return s[r.below(8)]; }
    default: return r.range(-8.0f, 8.0f);
  }
}

template<int N> static VecBase<float, N> point(Rng &r, bool wild)
{
  VecBase<float, N> p;
  for (int i = 0; i < N; i++) p[i] = coord(r, wild);
  return p;
}
static void put(Fixture &f, float x) { f.v(x); }
template<int N> static void put(Fixture &f, const VecBase<float, N> &x) { for (int i = 0; i < N; i++) f.v(x[i]); }

static void hashes(const std::string &dir)
{
  Fixture f((dir + "/noise_hash.txt").c_str(), "The hashes of BLI_noise.hh", GEN);
  Rng r{11};
  f.tag("ints"); f.i(100);
  for (int n = 0; n < 100; n++) {
    uint32_t k[4]; for (uint32_t &x : k) x = n < 8 ? uint32_t(n * 0x24924925u) : uint32_t(r.next());
    for (uint32_t x : k) f.i(x);
    f.i(noise::hash(k[0])); f.i(noise::hash(k[0], k[1])); f.i(noise::hash(k[0], k[1], k[2])); f.i(noise::hash(k[0], k[1], k[2], k[3]));
    f.v(noise::hash_to_float(k[0])); f.v(noise::hash_to_float(k[0], k[1]));
    f.v(noise::hash_to_float(k[0], k[1], k[2])); f.v(noise::hash_to_float(k[0], k[1], k[2], k[3]));
  }
  f.tag("floats"); f.i(200);
  for (int n = 0; n < 200; n++) {
    float4 k = point<4>(r, true); float2 k2(k.x, k.y); float3 k3(k.x, k.y, k.z);
    put(f, k);
    f.i(noise::hash_float(k.x)); f.i(noise::hash_float(k2)); f.i(noise::hash_float(k3)); f.i(noise::hash_float(k));
    f.v(noise::hash_float_to_float(k.x)); f.v(noise::hash_float_to_float(k2)); f.v(noise::hash_float_to_float(k3)); f.v(noise::hash_float_to_float(k));
    put(f, noise::hash_float_to_float2(k2)); put(f, noise::hash_float_to_float2(k3)); put(f, noise::hash_float_to_float2(k));
    put(f, noise::hash_float_to_float3(k.x)); put(f, noise::hash_float_to_float3(k2)); put(f, noise::hash_float_to_float3(k3)); put(f, noise::hash_float_to_float3(k));
    put(f, noise::hash_float_to_float4(k));
  }
  f.tag("matrix"); f.i(20);
  for (int n = 0; n < 20; n++) {
    float4x4 m; for (int c = 0; c < 4; c++) { m[c] = point<4>(r, true); put(f, m[c]); }
    f.i(noise::hash_float(m));
  }
}

template<typename T> static void perlin_of(Fixture &f, Rng &r, int dims)
{
  auto pos = [&](bool wild) { if constexpr (std::is_same_v<T, float>) return coord(r, wild); else return point<T::type_length>(r, wild); };
  f.tag("plain"); f.i(dims); f.i(260);
  for (int n = 0; n < 260; n++) { T p = pos(true); put(f, p); f.v(noise::perlin_signed(p)); f.v(noise::perlin(p)); }
  f.tag("fractal"); f.i(dims); f.i(200);
  for (int n = 0; n < 200; n++) {
    T p = pos(n % 8 == 0);
    const float details[] = {0.0f, 1.0f, 2.0f, 15.0f, 0.5f, -0.5f, -1.0f, NAN, INFINITY};
    float detail = n % 5 == 0 ? details[r.below(9)] : r.range(0.0f, 6.0f);
    float rough = n % 7 == 0 ? 0.0f : r.range(0.0f, 1.0f), lac = n % 11 == 0 ? 1.0f : r.range(0.5f, 3.0f);
    float offset = r.range(-1.0f, 1.5f), gain = r.range(0.0f, 4.0f), dist = n % 3 ? 0.0f : r.range(-2.0f, 2.0f);
    int type = r.below(5); bool norm = r.below(2);
    put(f, p); f.v(detail); f.v(rough); f.v(lac); f.v(offset); f.v(gain); f.v(dist); f.i(type); f.i(norm);
    f.v(noise::perlin_fractal_distorted<T>(p, detail, rough, lac, offset, gain, dist, type, norm));
    put(f, noise::perlin_float3_fractal_distorted(p, detail, rough, lac, offset, gain, dist, type, norm));
  }
}

static void perlin(const std::string &dir)
{
  Fixture f((dir + "/noise_perlin.txt").c_str(), "Perlin noise and its fractals in 1 to 4 dimensions", GEN);
  Rng r{12};
  perlin_of<float>(f, r, 1); perlin_of<float2>(f, r, 2); perlin_of<float3>(f, r, 3); perlin_of<float4>(f, r, 4);
  f.tag("fbm"); f.i(60);
  for (int n = 0; n < 60; n++) {
    float3 p = point<3>(r, false); float d = r.range(0.0f, 5.0f), ro = r.unit(), l = r.range(1.0f, 3.0f); bool norm = n & 1;
    put(f, p); f.v(d); f.v(ro); f.v(l); f.i(norm);
    f.v(noise::perlin_fbm<float2>(float2(p.x, p.y), d, ro, l, norm)); f.v(noise::perlin_fbm<float3>(p, d, ro, l, norm));
  }
}

static void put(Fixture &f, const noise::VoronoiOutput &o) { f.v(o.distance); put(f, o.color); put(f, o.position); }

template<typename T> static void voronoi_of(Fixture &f, Rng &r, int dims, int count)
{
  auto pos = [&](bool wild) { if constexpr (std::is_same_v<T, float>) return coord(r, wild); else return point<T::type_length>(r, wild); };
  f.tag("cells"); f.i(dims); f.i(count);
  for (int n = 0; n < count; n++) {
    T p = pos(n % 6 == 0);
    noise::VoronoiParams q{};
    q.scale = n % 9 == 0 ? 0.0f : r.range(0.5f, 5.0f);
    const float details[] = {0.0f, 1.0f, 2.0f, 3.0f, 0.5f, -0.5f, -1.0f, NAN};
    q.detail = n % 4 == 0 ? details[r.below(8)] : r.range(0.0f, 3.0f);
    q.roughness = n % 7 == 0 ? 0.0f : r.range(0.0f, 1.0f); q.lacunarity = r.range(0.5f, 3.0f);
    q.smoothness = n % 13 == 0 ? 0.0f : r.range(0.0f, 0.5f);
    q.randomness = n % 5 == 0 ? float(r.below(2)) : r.unit(); q.max_distance = r.range(0.5f, 2.0f);
    q.normalize = r.below(2); q.metric = n % 4; q.exponent = r.range(0.3f, 4.0f);
    const bool color = n % 3 != 0;
    put(f, p); f.v(q.scale); f.v(q.detail); f.v(q.roughness); f.v(q.lacunarity); f.v(q.smoothness); f.v(q.exponent);
    f.v(q.randomness); f.v(q.max_distance); f.i(q.normalize); f.i(q.metric); f.i(color);
    put(f, noise::voronoi_f1(q, p)); put(f, noise::voronoi_smooth_f1(q, p, color)); put(f, noise::voronoi_f2(q, p));
    f.v(noise::voronoi_distance_to_edge(q, p)); f.v(noise::voronoi_n_sphere_radius(q, p));
    q.feature = n % 3; f.i(q.feature);
    put(f, noise::fractal_voronoi_x_fx<T>(q, p, color)); f.v(noise::fractal_voronoi_distance_to_edge<T>(q, p));
  }
}

static void voronoi(const std::string &dir)
{
  Fixture f((dir + "/noise_voronoi.txt").c_str(), "Voronoi noise in 1 to 4 dimensions with every metric", GEN);
  Rng r{13};
  voronoi_of<float>(f, r, 1, 120); voronoi_of<float2>(f, r, 2, 160); voronoi_of<float3>(f, r, 3, 160); voronoi_of<float4>(f, r, 4, 100);
}

static void gabor(const std::string &dir)
{
  Fixture f((dir + "/noise_gabor.txt").c_str(), "Gabor noise", GEN);
  Rng r{14};
  f.tag("gabor"); f.i(300);
  for (int n = 0; n < 300; n++) {
    float3 p = point<3>(r, n % 10 == 0), o = n % 25 == 0 ? float3(0, 0, r.below(3) - 1) : point<3>(r, false);
    float s = r.range(0.2f, 5.0f), fr = n % 12 == 0 ? r.range(-1.0f, 0.01f) : r.range(0.0f, 6.0f);
    float an = n % 3 == 0 ? float(r.below(3) - 1) : r.range(0.0f, 1.0f), angle = r.range(-7.0f, 7.0f), v[6];
    noise::gabor(float2(p.x, p.y), s, fr, an, angle, v, v + 1, v + 2);
    noise::gabor(p, s, fr, an, o, v + 3, v + 4, v + 5);
    put(f, p); f.v(s); f.v(fr); f.v(an); f.v(angle); put(f, o); f.vn(v, 6);
  }
}

static void legacy(const std::string &dir)
{
  Fixture f((dir + "/noise_legacy.txt").c_str(), "The noise of BLI_noise_c.hh with every basis", GEN);
  Rng r{15};
  const int bases[] = {0, 1, 2, 3, 4, 5, 6, 7, 8, 14};
  f.tag("powf"); f.i(600);
  for (int n = 0; n < 600; n++) {
    const float s[] = {0.0f, -0.0f, 1.0f, -1.0f, 2.0f, -3.0f, 0.5f, -0.5f, INFINITY, -INFINITY, NAN, 1.0e-42f, -1.0e-42f, FLT_MAX, FLT_MIN, 3.0e7f};
    volatile float x = n < 256 ? s[n / 16] : n < 400 ? r.range(0.0f, 5.0f) : std::exp(r.range(-80.0f, 80.0f));
    volatile float y = n < 256 ? s[n % 16] : r.range(-4.0f, 4.0f);
    f.v(x); f.v(y); f.v(powf(x, y));
  }
  f.tag("simple"); f.i(300);
  for (int n = 0; n < 300; n++) {
    float3 p = point<3>(r, n % 3 == 0); float size = n % 20 == 0 ? 0.0f : r.range(0.1f, 3.0f); int nr = r.below(7) - 1;
    put(f, p); f.v(size); f.i(nr);
    f.v(BLI_noise_hnoise(size, p.x, p.y, p.z)); f.v(BLI_noise_hnoisep(size, p.x, p.y, p.z));
    f.v(BLI_noise_turbulence(size, p.x, p.y, p.z, nr)); f.v(BLI_noise_cell(p.x, p.y, p.z));
    float c[3]; BLI_noise_cell_v3(p.x, p.y, p.z, c); f.vn(c, 3);
  }
  f.tag("voronoi"); f.i(350);
  for (int n = 0; n < 350; n++) {
    float3 p = point<3>(r, false); float me = r.range(0.3f, 5.0f), da[4], pa[12] = {0};
    BLI_noise_voronoi(p.x, p.y, p.z, da, pa, me, n % 7);
    put(f, p); f.v(me); f.i(n % 7); f.vn(da, 4); f.vn(pa, 12);
  }
  f.tag("basis"); f.i(600);
  for (int n = 0; n < 600; n++) {
    float3 p = point<3>(r, n % 6 == 0); int b = bases[n % 10], b2 = bases[r.below(10)], oct = r.below(6); bool hard = r.below(2);
    float size = n % 20 == 0 ? 0.0f : r.range(0.1f, 3.0f), h = r.range(0.0f, 2.0f), lac = r.range(0.5f, 3.0f);
    const float os[] = {0.0f, 1.0f, 2.0f, 0.5f, -1.0f, -0.5f, NAN, INFINITY};
    float octaves = n % 7 == 0 ? os[r.below(8)] : r.range(0.0f, 5.0f), offset = r.range(-1.0f, 1.5f), gain = r.range(0.0f, 4.0f);
    put(f, p); f.v(size); f.i(b); f.i(b2); f.i(oct); f.i(hard); f.v(h); f.v(lac); f.v(octaves); f.v(offset); f.v(gain);
    f.v(BLI_noise_generic_noise(size, p.x, p.y, p.z, hard, b)); f.v(BLI_noise_generic_turbulence(size, p.x, p.y, p.z, oct, hard, b));
    f.v(BLI_noise_mg_fbm(p.x, p.y, p.z, h, lac, octaves, b)); f.v(BLI_noise_mg_multi_fractal(p.x, p.y, p.z, h, lac, octaves, b));
    f.v(BLI_noise_mg_hetero_terrain(p.x, p.y, p.z, h, lac, octaves, offset, b));
    f.v(BLI_noise_mg_hybrid_multi_fractal(p.x, p.y, p.z, h, lac, octaves, offset, gain, b));
    f.v(BLI_noise_mg_ridged_multi_fractal(p.x, p.y, p.z, h, lac, octaves, offset, gain, b));
    f.v(BLI_noise_mg_variable_lacunarity(p.x, p.y, p.z, offset, b, b2));
  }
}

int main(int argc, char **argv)
{
  std::string dir = argc > 1 ? argv[1] : ".";
  hashes(dir); perlin(dir); voronoi(dir); gabor(dir); legacy(dir);
}
