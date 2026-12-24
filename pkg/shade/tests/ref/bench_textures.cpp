/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Times the Cycles kernel's textures with the loops of benches/, for a comparison of ns per call:
 * tests/ref/build_ref.sh bench_textures */
#include "cycles_ref.h"
#include <chrono>

template<typename F> static void bench(const char *name, F f)
{
  double best = 1e30;
  volatile float sink;
  for (int sample = 0; sample < 9; sample++) {
    float sum = 0.0f, x = 0.0f;
    const auto start = std::chrono::steady_clock::now();
    int n = 0;
    double ns = 0.0;
    while (ns < 3e7) {
      for (int i = 0; i < 1000; i++) {
        x += 0.37f;
        if (x > 100.0f) {
          x = 0.0f;
        }
        sum += f(x);
      }
      n += 1000;
      ns = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - start).count();
    }
    sink = sum;
    best = std::min(best, ns / n);
  }
  printf("%-28s %8.2f ns\n", name, best);
}

/* Keeps the compiler from specialising a texture for the values of its settings. */
template<typename T> static T opaque(T v)
{
  asm volatile("" : "+m"(v));
  return v;
}

struct NoiseArgs {
  int dim = 3;
  NodeNoiseType type = NODE_NOISE_FBM;
  float offset = 0.0f, distortion = 0.0f, detail = 2.0f, roughness = 0.5f, lacunarity = 2.0f;
  float gain = 1.0f, scale = 5.0f;
  bool normalize = true, color = false;
};
__attribute__((noinline)) static float3 noise(const NoiseArgs &a, const float x)
{
  float v;
  float3 c;
  const float3 p = make_float3(x, x * 0.7f, x * 1.3f) * a.scale;
#define ARGS \
  a.detail, a.roughness, a.lacunarity, a.offset, a.gain, a.distortion, a.type, a.normalize, \
      a.color, &v, &c
  switch (a.dim) {
    case 1:
      noise_texture_1d(x * a.scale, ARGS);
      break;
    case 2:
      noise_texture_2d(make_float2(p), ARGS);
      break;
    case 3:
      noise_texture_3d(p, ARGS);
      break;
    default:
      noise_texture_4d(make_float4(p, x * a.scale), ARGS);
  }
#undef ARGS
  return a.color ? c : make_float3(v);
}
static void bench_noise(const char *name, NoiseArgs args)
{
  args = opaque(args);
  bench(name, [&](float x) {
    const float3 c = noise(args, x);
    return args.color ? c.x + c.y + c.z : c.x;
  });
}

int main()
{
  bench("perlin_1d", [](float x) { return perlin_1d(x); });
  bench("perlin_2d", [](float x) { return perlin_2d(x, x * 0.7f); });
  bench("perlin_3d", [](float x) { return perlin_3d(x, x * 0.7f, x * 1.3f); });
  bench("perlin_4d", [](float x) { return perlin_4d(x, x * 0.7f, x * 1.3f, x * 0.3f); });
  bench_noise("noise_fbm_1d", {1});
  bench_noise("noise_fbm_2d", {2});
  bench_noise("noise_fbm_3d", {3});
  bench_noise("noise_fbm_4d", {4});
  bench_noise("noise_ridged_3d", {3, NODE_NOISE_RIDGED_MULTIFRACTAL, 1.0f});
  bench_noise("noise_color_3d", {.distortion = 0.5f, .color = true});
}
