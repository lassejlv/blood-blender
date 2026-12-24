// SPDX-License-Identifier: GPL-3.0-or-later
// build_oracle.sh bvh_projected.cc -o p && ./p pkg/geom/tests/data/bvh_projected.txt
#include "BLI_kdopbvh.hh"
#include "BLI_math_geom_c.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_vector.hh"
#include "fix.hh"
#include <cfloat>
using namespace blender;

struct Data { uint64_t h; int count; };
static void cb(void *u, int index, const DistProjectedAABBPrecalc *, const float (*)[4], int len, BVHTreeNearest *n)
{
  Data *d = (Data *)u; d->h = mix(mix(d->h, index), len); d->count++;
  // Any measure will do: the search follows it.
  float x = float((index * 7919) % 1000);
  if (x < n->dist_sq) { n->dist_sq = x; n->index = index; }
}

int main(int, char **argv)
{
  Fixture w(argv[1], "BLI_bvhtree_find_nearest_projected", "bvh_projected.cc");
  Rng r{21};
  int sizes[] = {1, 5, 60, 500, 3000}, types[] = {2, 4, 8, 4, 2};
  for (int s = 0; s < 5; s++) {
    uint64_t seed = r.next() >> 1; Rng q{seed};
    w.tag("tree"); w.i(sizes[s]); w.i(types[s]); w.i(int64_t(seed));
    BVHTree *t = BLI_bvhtree_new(sizes[s], 0.0f, types[s], 6);
    for (int i = 0; i < sizes[s]; i++) {
      float co[2][3];
      for (auto &c : co) for (float &x : c) x = q.unit();
      for (int k = 0; k < 3; k++) co[1][k] = co[0][k] + (co[1][k] - 0.5f) * 0.1f;
      BLI_bvhtree_insert(t, i, co[0], 2);
    }
    BLI_bvhtree_balance(t);
    for (int k = 0; k < 30; k++) {
      float view[4][4], proj[4][4], mat[4][4];
      unit_m4(view);
      float a = r.range(-3, 3), b = r.range(-3, 3);
      float rot[4][4] = {{cosf(a), sinf(a), 0, 0}, {-sinf(a), cosf(a), 0, 0}, {0, 0, 1, 0}, {-0.5f, -0.5f, 0, 1}};
      float tilt[4][4] = {{1, 0, 0, 0}, {0, cosf(b), sinf(b), 0}, {0, -sinf(b), cosf(b), 0}, {0, 0, k % 3 ? -2.5f : -0.3f, 1}};
      if (k % 5 == 4) unit_m4(rot);
      mul_m4_m4m4(view, tilt, rot);
      if (k % 2) perspective_m4(proj, -0.05f, 0.05f, -0.05f, 0.05f, 0.1f, 100.0f);
      else orthographic_m4(proj, -1, 1, -1, 1, 0.1f, 100.0f);
      mul_m4_m4m4(mat, proj, view);
      float win[2] = {800, 600}, mval[2] = {r.range(100, 700), r.range(100, 500)};
      float clip[3][4];
      int planes = k % 4 == 3 ? 3 : 0;
      for (int i = 0; i < 3; i++) for (int j = 0; j < 4; j++) clip[i][j] = j == 3 ? r.unit() : r.range(-1, 1);
      w.tag("q"); w.vn(&mat[0][0], 16); w.vn(mval, 2); w.i(planes); if (planes) w.vn(&clip[0][0], 12);
      BVHTreeNearest near{}; near.index = -1; near.dist_sq = k % 3 == 1 ? 400.0f : FLT_MAX;
      BLI_bvhtree_find_nearest_projected(t, mat, win, mval, planes ? clip : nullptr, planes, &near, nullptr, nullptr);
      w.i(near.index); w.v(near.dist_sq);
      Data d{MIX, 0}; near.index = -1; near.dist_sq = 100000;
      BLI_bvhtree_find_nearest_projected(t, mat, win, mval, planes ? clip : nullptr, planes, &near, cb, &d);
      w.i(near.index); w.i(d.count); w.i(int64_t(d.h >> 1));
    }
    BLI_bvhtree_free(t);
  }
  w.tag("end");
}
