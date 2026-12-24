/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Times the Cycles kernel's textures with the loops of benches/, for a comparison of ns per call:
 * tests/ref/build_ref.sh bench_textures */
#include "cycles_ref.h"
#include <chrono>

/* Only the names that contain the argument of the program run. */
static const char *filter = "";

template<typename F> static void bench(const char *name, F f)
{
  if (!strstr(name, filter)) {
    return;
  }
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

/* Runs a whole node: the point is in slots 0 to 2 of the stack, x in slot 3 again as w, and the
 * outputs go to the slots from 10 on. */
constexpr SVMStackOffset W = 3, OUT = 10;

static SVMInputFloat in(const float v)
{
  return {__float_as_uint(v)};
}
static SVMInputFloat3 in(const float x, const float y, const float z)
{
  return {in(x), in(y), in(z)};
}
template<typename Node, typename F>
static void bench_node(const char *name, Node node, const int outputs, F f)
{
  node = opaque(node);
  bench(name, [&](float x) {
    float stack[32];
    stack[0] = x;
    stack[1] = x * 0.7f;
    stack[2] = x * 1.3f;
    stack[W] = x;
    f(stack, node);
    float sum = 0.0f;
    for (int i = 0; i < outputs; i++) {
      sum += stack[OUT + i];
    }
    return sum;
  });
}

struct Voronoi {
  uint dimensions = 3;
  NodeVoronoiFeature feature = NODE_VORONOI_F1;
  NodeVoronoiDistanceMetric metric = NODE_VORONOI_EUCLIDEAN;
  float detail = 0.0f;
  bool normalize = false;
};
static void bench_voronoi(const char *name, const Voronoi v)
{
  SVMNodeTexVoronoi n = {};
  n.dimensions = v.dimensions;
  n.feature = v.feature;
  n.metric = v.metric;
  n.w = {SVM_INPUT_STACK_OFFSET_MASK | W};
  n.scale = in(5.0f);
  n.detail = in(v.detail);
  n.roughness = in(0.5f);
  n.lacunarity = in(2.0f);
  n.smoothness = in(1.0f);
  n.exponent = in(0.5f);
  n.randomness = in(1.0f);
  n.normalize = v.normalize;
  n.coord = 0;
  n.distance_offset = OUT;
  n.color_offset = OUT + 1;
  n.position_offset = OUT + 4;
  n.w_out_offset = OUT + 7;
  n.radius_offset = OUT + 8;
  bench_node(name, n, 9, [](float *stack, const SVMNodeTexVoronoi &node) {
    svm_node_tex_voronoi<~uint64_t(0)>(stack, node);
  });
}

int main(int argc, char **argv)
{
  if (argc > 1) {
    filter = argv[1];
  }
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
  bench_voronoi("voronoi_f1_1d", {1});
  bench_voronoi("voronoi_f1_2d", {2});
  bench_voronoi("voronoi_f1_3d", {3});
  bench_voronoi("voronoi_f1_4d", {4});
  bench_voronoi("voronoi_f2_3d", {3, NODE_VORONOI_F2});
  bench_voronoi("voronoi_smooth_2d", {2, NODE_VORONOI_SMOOTH_F1});
  bench_voronoi("voronoi_smooth_3d", {3, NODE_VORONOI_SMOOTH_F1});
  bench_voronoi("voronoi_smooth_4d", {4, NODE_VORONOI_SMOOTH_F1});
  bench_voronoi("voronoi_edge_2d", {2, NODE_VORONOI_DISTANCE_TO_EDGE});
  bench_voronoi("voronoi_edge_3d", {3, NODE_VORONOI_DISTANCE_TO_EDGE});
  bench_voronoi("voronoi_radius_3d", {3, NODE_VORONOI_N_SPHERE_RADIUS});
  bench_voronoi("voronoi_chebychev_3d", {3, NODE_VORONOI_F1, NODE_VORONOI_CHEBYCHEV});
  bench_voronoi("voronoi_minkowski_3d", {3, NODE_VORONOI_F1, NODE_VORONOI_MINKOWSKI});
  bench_voronoi("voronoi_fractal_3d", {.detail = 2.5f, .normalize = true});
}
