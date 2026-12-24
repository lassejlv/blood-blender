// SPDX-License-Identifier: GPL-3.0-or-later
// Times the noise of the Blender 5.3.1 source, one thread: nanoseconds a point, the best of 15 runs
// over the 4096 points that noise/noise_bench.blood uses.
//   build_oracle.sh noise_bench.cc -I. -o /tmp/noise_bench && /tmp/noise_bench [NAME]
#include "BLI_math_vector_types.hh"
#include "BLI_noise.hh"
#include "BLI_noise_c.hh"
#include <chrono>
#include <cstdio>
#include <cstring>
#include <vector>
using namespace blender;

static const int N = 4096;
static const char *only = "";
template<typename F> static void run(const char *name, F f)
{
  if (!strstr(name, only)) return;
  static std::vector<float> out(N * 8);
  double best = 1e30;
  for (int k = 0; k < 15; k++) {
    auto a = std::chrono::steady_clock::now();
    int reps = 0; double t = 0;
    do { for (int i = 0; i < N; i++) f(i, &out[i * 8]); reps++; asm volatile("" : : "r"(out.data()) : "memory");
      t = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - a).count(); } while (t < 4e6);
    best = std::min(best, t / (double(reps) * N));
  }
  printf("%-24s %9.2f\n", name, best);
}

int main(int argc, char **argv)
{
  if (argc > 1) only = argv[1];
  std::vector<float4> p(N);
  for (int i = 0; i < N; i++) { float t = float(i); p[i] = float4(t * 0.0371f - 40.0f, t * 0.0173f - 20.0f, t * 0.0097f, t * 0.0053f - 3.0f); }
  auto p1 = [&](int i) { return p[i].x; }; auto p2 = [&](int i) { return float2(p[i].x, p[i].y); }; auto p3 = [&](int i) { return float3(p[i].x, p[i].y, p[i].z); };
  run("white_3d", [&](int i, float *o) { *o = noise::hash_float_to_float(p3(i)); });
  run("perlin_1d", [&](int i, float *o) { *o = noise::perlin_signed(p1(i)); });
  run("perlin_2d", [&](int i, float *o) { *o = noise::perlin_signed(p2(i)); });
  run("perlin_3d", [&](int i, float *o) { *o = noise::perlin_signed(p3(i)); });
  run("perlin_4d", [&](int i, float *o) { *o = noise::perlin_signed(p[i]); });
  run("fbm_3d", [&](int i, float *o) { *o = noise::perlin_fractal_distorted<float3>(p3(i), 4.5f, 0.5f, 2.0f, 0, 1, 0.3f, 1, true); });
  run("fbm_float3_3d", [&](int i, float *o) { *(float3 *)o = noise::perlin_float3_fractal_distorted(p3(i), 4.5f, 0.5f, 2.0f, 0, 1, 0.3f, 1, true); });
  noise::VoronoiParams q{}; q.scale = 1; q.roughness = 0.5f; q.lacunarity = 2; q.smoothness = 0.5f; q.exponent = 0.5f; q.randomness = 1; q.max_distance = 1;
  auto out = [](float *o, const noise::VoronoiOutput &v) { memcpy(o, &v, sizeof(v)); };
  run("voronoi_f1_1d", [&](int i, float *o) { out(o, noise::voronoi_f1(q, p1(i))); });
  run("voronoi_f1_2d", [&](int i, float *o) { out(o, noise::voronoi_f1(q, p2(i))); });
  run("voronoi_f1_3d", [&](int i, float *o) { out(o, noise::voronoi_f1(q, p3(i))); });
  run("voronoi_f1_4d", [&](int i, float *o) { out(o, noise::voronoi_f1(q, p[i])); });
  run("voronoi_f2_3d", [&](int i, float *o) { out(o, noise::voronoi_f2(q, p3(i))); });
  run("voronoi_smooth_3d", [&](int i, float *o) { out(o, noise::voronoi_smooth_f1(q, p3(i), true)); });
  run("voronoi_edge_3d", [&](int i, float *o) { *o = noise::voronoi_distance_to_edge(q, p3(i)); });
  run("voronoi_radius_3d", [&](int i, float *o) { *o = noise::voronoi_n_sphere_radius(q, p3(i)); });
  noise::VoronoiParams m = q; m.metric = 3;
  run("voronoi_minkowski_3d", [&](int i, float *o) { out(o, noise::voronoi_f1(m, p3(i))); });
  noise::VoronoiParams f = q; f.detail = 2.5f; f.normalize = true;
  run("voronoi_fractal_3d", [&](int i, float *o) { out(o, noise::fractal_voronoi_x_fx<float3>(f, p3(i), true)); });
  run("gabor_2d", [&](int i, float *o) { noise::gabor(p2(i), 1.0f, 2.0f, 0.3f, 0.7f, o, o + 1, o + 2); });
  run("gabor_3d", [&](int i, float *o) { noise::gabor(p3(i), 1.0f, 2.0f, 0.3f, float3(1, 1, 0.5f), o, o + 1, o + 2); });
  run("hnoise", [&](int i, float *o) { *o = BLI_noise_hnoise(1.3f, p[i].x, p[i].y, p[i].z); });
  run("generic_perlin_new", [&](int i, float *o) { *o = BLI_noise_generic_noise(1.3f, p[i].x, p[i].y, p[i].z, false, 2); });
  run("generic_perlin_org", [&](int i, float *o) { *o = BLI_noise_generic_noise(1.3f, p[i].x, p[i].y, p[i].z, false, 1); });
  run("generic_voronoi", [&](int i, float *o) { *o = BLI_noise_generic_noise(1.3f, p[i].x, p[i].y, p[i].z, false, 3); });
  run("generic_cell", [&](int i, float *o) { *o = BLI_noise_generic_noise(1.3f, p[i].x, p[i].y, p[i].z, false, 14); });
  run("mg_ridged", [&](int i, float *o) { *o = BLI_noise_mg_ridged_multi_fractal(p[i].x, p[i].y, p[i].z, 1.0f, 2.0f, 5.0f, 1.0f, 2.0f, 0); });
}
