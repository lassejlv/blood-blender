// SPDX-License-Identifier: GPL-3.0-or-later
// The benches of pkg/geom/prim/prim_bench.blood on Blender's functions, one thread, best of 200.
//   bash build_oracle.sh prim_bench.cc -o ~/oracle/prim_bench && ~/oracle/prim_bench
#include <chrono>
#include <vector>

#include "prim_common.hh"

constexpr int N = 4096;
static std::vector<V3> points(int n, uint64_t seed)
{
  Rng r{seed}; std::vector<V3> v(n);
  for (V3 &p : v) for (int k = 0; k < 3; k++) p[k] = -1.0f + 2.0f * r.unit();
  return v;
}
template<typename T> static void time(const char *name, T fn)
{
  double best = 1e30; volatile float sink = 0;
  for (int i = 0; i < 200; i++) {
    auto t = std::chrono::steady_clock::now(); float acc = 0; for (int k = 0; k < 10; k++) acc += fn(); sink = sink + acc;
    best = std::min(best, std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t).count() / (10.0 * N));
  }
  printf("%-28s %7.2f ns a call\n", name, best);
}
static V3 off(const V3 &c, float f) { return {c.x + f, c.y + f, c.z + f}; }

int main()
{
  auto v = points(N + 8, 1), d = points(16, 2);
  time("prim_ray_tri_watertight", [&] { float acc = 0, l, uv[2];
    for (int r = 0; r < 16; r++) { IsectRayPrecalc pre; isect_ray_tri_watertight_v3_precalc(&pre, d[r]);
      for (int i = 0; i < N / 16; i++) { int k = r * (N / 16) + i; if (isect_ray_tri_watertight_v3(d[15 - r], &pre, v[k], v[k + 1], v[k + 2], &l, uv)) acc += l; } } return acc; });
  time("prim_ray_tri_epsilon", [&] { float acc = 0, l, uv[2];
    for (int k = 0; k < N; k++) if (isect_ray_tri_epsilon_v3(v[k + 3], v[k + 4], v[k], v[k + 1], v[k + 2], &l, uv, 1e-6f)) acc += l; return acc; });
  time("prim_closest_on_tri", [&] { float acc = 0; V3 r; for (int k = 0; k < N; k++) { closest_on_tri_to_point_v3(r, v[k + 3], v[k], v[k + 1], v[k + 2]); acc += r.x; } return acc; });
  time("prim_tri_tri", [&] { float acc = 0; V3 a, b; for (int k = 0; k < N; k++) if (isect_tri_tri_v3(v[k], v[k + 1], v[k + 2], v[k + 3], v[k + 4], v[k + 5], a, b)) acc += a.x + b.x; return acc; });
  time("prim_ray_aabb", [&] { float acc = 0, t;
    for (int r = 0; r < 16; r++) { IsectRayAABB_Precalc pre; isect_ray_aabb_v3_precalc(&pre, d[15 - r], d[r]);
      for (int i = 0; i < N / 16; i++) { V3 &c = v[r * (N / 16) + i]; if (isect_ray_aabb_v3(&pre, off(c, -0.2f), off(c, 0.2f), &t)) acc += t; } } return acc; });
  time("prim_dist_ray_aabb", [&] { float acc = 0, t; V3 p;
    for (int r = 0; r < 16; r++) { V3 n = d[r]; normalize_v3(n); DistRayAABB_Precalc pre = dist_squared_ray_to_aabb_v3_precalc(d[15 - r], n);
      for (int i = 0; i < N / 16; i++) { V3 &c = v[r * (N / 16) + i]; acc += dist_squared_ray_to_aabb_v3(&pre, off(c, -0.2f), off(c, 0.2f), p, &t); } } return acc; });
  float mat[4][4] = {{1.5f, 0.1f, 0.2f, 0.2f}, {-0.1f, 2.0f, 0.1f, 0.1f}, {0.2f, 0.1f, -1.0f, -1.0f}, {0.0f, 0.0f, 3.8f, 4.0f}};
  float win[2] = {640, 480}, mval[2] = {300, 200}; DistProjectedAABBPrecalc pre; dist_squared_to_projected_aabb_precalc(&pre, mat, win, mval);
  time("prim_projected_aabb", [&] { float acc = 0; bool c3[3]; for (int k = 0; k < N; k++) acc += dist_squared_to_projected_aabb(&pre, off(v[k], -0.2f), off(v[k], 0.2f), c3); return acc; });
  time("prim_sweeping_sphere", [&] { float acc = 0, l; V3 r; for (int k = 0; k < N; k++) if (isect_sweeping_sphere_tri_v3(v[k + 3], v[k + 4], 0.1f, v[k], v[k + 1], v[k + 2], &l, r)) acc += l; return acc; });
  time("prim_line_line", [&] { float acc = 0; V3 a, b; for (int k = 0; k < N; k++) { isect_line_line_v3(v[k], v[k + 1], v[k + 2], v[k + 3], a, b); acc += a.x; } return acc; });
  time("prim_dist_segment", [&] { float acc = 0; for (int k = 0; k < N; k++) acc += dist_squared_to_line_segment_v3(v[k], v[k + 1], v[k + 2]); return acc; });
  time("prim_normal_poly", [&] { float acc = 0; V3 n; for (int k = 0; k < N; k++) { normal_poly_v3(n, (float (*)[3])&v[k], 8); acc += n.x; } return acc; });
  time("prim_weights_poly", [&] { float acc = 0, w[8], co[3] = {0, 0, 0}; for (int k = 0; k < N; k++) { interp_weights_poly_v3(w, (float (*)[3])&v[k], 8, co); acc += w[0]; } return acc; });
  std::vector<V2> f(N); for (int k = 0; k < N; k++) f[k] = {v[k].x, v[k].y};
  time("prim_point_in_poly", [&] { float acc = 0; for (int k = 0; k < N; k++) acc += isect_point_poly_v2(f[k], (float (*)[2])f.data(), 64); return acc; });
  std::vector<V3> w(1000); for (int k = 0; k < 1000; k++) w[k] = {v[k].x + 0.1f * v[k].y, v[k].y, v[k].z};
  time("prim_vcloud_1000 / 4096", [&] { V3 a, b; float r[3][3], c[3][3]; vcloud_estimate_transform_v3(1000, (float (*)[3])w.data(), nullptr, (float (*)[3])v.data(), nullptr, a, b, r, c); return r[0][0]; });
}
