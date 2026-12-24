// SPDX-License-Identifier: GPL-3.0-or-later
// The same work as bvh/bvh_bench.blood in C++, one thread, with the callbacks of bvhutils.cc:
// build_oracle.sh bench_bvh.cc -o bench_bvh && ./bench_bvh
#include "BLI_kdopbvh.hh"
#include "BLI_math_geom_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_vector.hh"
#include "MEM_guardedalloc.h"
#include "fix.hh"
#include <cfloat>
#include <chrono>
#include <tbb/global_control.h>
using namespace blender;
template<typename F> void run(const char *name, F f)
{
  double best = 1e9; uint64_t acc = 0;
  for (int i = 0; i < 7; i++) {
    auto a = std::chrono::steady_clock::now(); acc += f();
    best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - a).count());
  }
  printf("%-24s %8.2f ms  (%llu)\n", name, best * 1e3, (unsigned long long)acc);
}
static Vector<float3> cloud(uint64_t seed, int n) { Rng r{seed}; Vector<float3> p; for (int i = 0; i < n; i++) { float3 v; v.x = r.unit(); v.y = r.unit(); v.z = r.unit(); p.append(v); } return p; }
struct Mesh { Vector<float3> co; Vector<int> verts; Vector<int3> tris; };
static void ray_cb(void *u, int index, const BVHTreeRay *ray, BVHTreeRayHit *hit)
{
  const Mesh *m = (const Mesh *)u; const int3 &t = m->tris[index];
  const float *a = m->co[m->verts[t[0]]], *b = m->co[m->verts[t[1]]], *c = m->co[m->verts[t[2]]];
  float dist;
  if (!isect_ray_tri_watertight_v3(ray->origin, ray->isect_precalc, a, b, c, &dist, nullptr)) return;
  if (dist >= 0 && dist < hit->dist) { hit->index = index; hit->dist = dist; madd_v3_v3v3fl(hit->co, ray->origin, ray->direction, dist); normal_tri_v3(hit->no, a, b, c); }
}
static void near_cb(void *u, int index, const float co[3], BVHTreeNearest *n)
{
  const Mesh *m = (const Mesh *)u; const int3 &t = m->tris[index];
  const float *a = m->co[m->verts[t[0]]], *b = m->co[m->verts[t[1]]], *c = m->co[m->verts[t[2]]];
  float p[3]; closest_on_tri_to_point_v3(p, co, a, b, c);
  float d = len_squared_v3v3(co, p);
  if (d < n->dist_sq) { n->index = index; n->dist_sq = d; copy_v3_v3(n->co, p); normal_tri_v3(n->no, a, b, c); }
}
static bool keep_cb(void *, int a, int b, int) { return (a + b) % 2 == 0; }
int main()
{
  tbb::global_control one(tbb::global_control::max_allowed_parallelism, 1);
  const int side = 707;
  Mesh m; Rng r{3}; const float step = 1.0f / side;
  for (int y = 0; y <= side; y++) for (int x = 0; x <= side; x++) { float3 v; v.x = x * step; v.y = y * step; v.z = r.unit() * 0.02f; m.co.append(v); }
  for (int y = 0; y < side; y++) for (int x = 0; x < side; x++) {
    int a = y * (side + 1) + x, row = side + 1;
    for (int v : {a, a + 1, a + row + 1, a, a + row + 1, a + row}) m.verts.append(v);
    int c = m.tris.size() * 3; m.tris.append(int3(c, c + 1, c + 2)); m.tris.append(int3(c + 3, c + 4, c + 5));
  }
  auto corners = [&](int i, float co[3][3]) { for (int k = 0; k < 3; k++) copy_v3_v3(co[k], m.co[m.verts[m.tris[i][k]]]); };
  auto build = [&]() { BVHTree *t = BLI_bvhtree_new(m.tris.size(), 0.0f, 2, 6);
    for (int i = 0; i < m.tris.size(); i++) { float co[3][3]; corners(i, co); BLI_bvhtree_insert(t, i, co[0], 3); }
    BLI_bvhtree_balance(t); return t; };
  run("bvh_build_1m", [&]() { auto *t = build(); BLI_bvhtree_free(t); return 1; });
  BVHTree *t = build();
  auto from = cloud(5, 100000), to = cloud(6, 100000);
  run("bvh_ray_100k", [&]() { uint64_t acc = 0; for (int i = 0; i < 100000; i++) {
    float3 o = from[i]; o.z += 0.1f; float3 d = math::normalize(float3(to[i].x, to[i].y, 0.0f) - o);
    BVHTreeRayHit hit; hit.index = -1; hit.dist = BVH_RAYCAST_DIST_MAX; acc += uint64_t(int64_t(BLI_bvhtree_ray_cast(t, o, d, 0.0f, &hit, ray_cb, &m))); } return acc; });
  run("bvh_nearest_100k", [&]() { uint64_t acc = 0; for (int i = 0; i < 100000; i++) {
    float3 o = from[i]; o.z *= 0.1f; BVHTreeNearest n; n.index = -1; n.dist_sq = FLT_MAX; acc += BLI_bvhtree_find_nearest(t, o, &n, near_cb, &m); } return acc; });
  run("bvh_overlap_self_1m", [&]() { uint n = 0; auto *o = BLI_bvhtree_overlap_self(t, &n, keep_cb, nullptr); if (o) MEM_delete(o); return n; });
  run("bvh_refit_1m", [&]() { for (int i = 0; i < m.tris.size(); i++) { float co[3][3]; corners(i, co); BLI_bvhtree_update_node(t, i, co[0], nullptr, 3); } BLI_bvhtree_update_tree(t); return 1; });
}
