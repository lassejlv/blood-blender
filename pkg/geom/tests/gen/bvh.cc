// SPDX-License-Identifier: GPL-3.0-or-later
// build_oracle.sh bvh.cc -o bvh && ./bvh pkg/geom/tests/data/bvh.txt
#include "BLI_kdopbvh.hh"
#include "BLI_math_vector.hh"
#include "BLI_vector.hh"
#include "MEM_guardedalloc.h"
#include "fix.hh"
#include <cfloat>
using namespace blender;

struct Elem { float3 p[3]; };
struct Data { Span<Elem> e; uint64_t h; int count; float3 co; };

static Vector<Elem> soup(Rng &r, int kind, int n, float size)
{
  Vector<Elem> out;
  for (int i = 0; i < n; i++) {
    float3 c; c.x = r.unit(); c.y = r.unit(); c.z = r.unit();
    if (kind == 1) { c.x = r.below(4); c.y = r.below(4); c.z = r.below(4); }
    if (kind == 2) c = float3(0.5f);
    Elem e;
    for (int k = 0; k < 3; k++) {
      float3 d; d.x = r.range(-size, size); d.y = r.range(-size, size); d.z = r.range(-size, size);
      e.p[k] = kind == 1 ? c + float3(float(k & 1), float(k >> 1), 0.0f) : c + d;
    }
    out.append(e);
  }
  return out;
}

// Elements are measured by their first point: enough to make the search choose.
static void near_cb(void *u, int index, const float co[3], BVHTreeNearest *n)
{
  Data *d = (Data *)u; d->h = mix(d->h, index); d->count++;
  float dist = math::distance_squared(float3(co), d->e[index / 2].p[0]);
  if (dist < n->dist_sq) { n->dist_sq = dist; n->index = index; }
}
// Blender leaves the projection of the point unset in BLI_bvhtree_find_nearest_first, so the order
// of its search is not defined. This never accepts an element and adds them up in any order.
static void any_order_cb(void *u, int index, const float *, BVHTreeNearest *)
{
  Data *d = (Data *)u; d->h += mix(MIX, index); d->count++;
}
static void ray_cb(void *u, int index, const BVHTreeRay *ray, BVHTreeRayHit *hit)
{
  Data *d = (Data *)u; d->h = mix(d->h, index); d->count++;
  float dist = math::distance(float3(ray->origin), d->e[index / 2].p[0]);
  if (dist < hit->dist) { hit->dist = dist; hit->index = index; }
}
static void range_cb(void *u, int index, const float *, float dist_sq)
{
  Data *d = (Data *)u; uint32_t b; memcpy(&b, &dist_sq, 4); d->h = mix(mix(d->h, index), b); d->count++;
}
static bool some_cb(void *, int a, int b, int) { return (a + b) % 3 != 0; }

static void pairs(Fixture &w, const char *tag, BVHTreeOverlap *o, uint n)
{
  uint64_t h = MIX; for (uint i = 0; i < n; i++) h = mix(mix(h, o[i].indexA), o[i].indexB);
  w.tag(tag); w.i(n); w.i(int64_t(h >> 1)); if (o) MEM_delete(o);
}

static BVHTree *build(Span<Elem> e, float eps, int type, int axis)
{
  BVHTree *t = BLI_bvhtree_new(e.size(), eps, type, axis);
  for (int i = 0; i < e.size(); i++) BLI_bvhtree_insert(t, i * 2, e[i].p[0], 3);
  BLI_bvhtree_balance(t);
  return t;
}

static void queries(Fixture &w, Rng &q, const BVHTree *t, Data &d, int kind, int n)
{
  auto done = [&](int index) { w.i(index); w.i(d.count); w.i(int64_t(d.h >> 1)); d.h = MIX; d.count = 0; };
  for (int k = 0; k < 12; k++) {
    float3 co; co.x = q.range(-0.3f, 1.3f); co.y = q.range(-0.3f, 1.3f); co.z = q.range(-0.3f, 1.3f);
    if (kind == 1 && k % 2) co = float3(float(q.below(5)), float(q.below(3)), 1.0f);
    float3 dir; dir.x = q.range(-1, 1); dir.y = q.range(-1, 1); dir.z = q.range(-1, 1);
    if (k % 4 == 1) dir = float3(0, 0, q.below(2) ? 1.0f : -1.0f);
    dir = math::normalize(dir);
    w.tag("q"); w.vn(&co.x, 3); w.vn(&dir.x, 3);
    BVHTreeNearest near{}; near.index = -1; near.dist_sq = k % 3 == 2 ? 0.01f : FLT_MAX;
    BLI_bvhtree_find_nearest(t, co, &near, nullptr, nullptr); w.i(near.index); w.v(near.dist_sq); if (near.index != -1) w.vn(near.co, 3);
    near.index = -1; near.dist_sq = k % 3 == 2 ? 0.05f : FLT_MAX;
    done(BLI_bvhtree_find_nearest(t, co, &near, near_cb, &d)); w.v(near.dist_sq);
    near.index = -1; near.dist_sq = FLT_MAX;
    done(BLI_bvhtree_find_nearest_ex(t, co, &near, near_cb, &d, BVH_NEAREST_OPTIMAL_ORDER));
    done(BLI_bvhtree_find_nearest_first(t, co, 0.02f, any_order_cb, &d));
    BVHTreeRayHit hit{}; hit.index = -1; hit.dist = k % 3 == 1 ? 0.7f : BVH_RAYCAST_DIST_MAX;
    BLI_bvhtree_ray_cast(t, co, dir, 0.0f, &hit, nullptr, nullptr); w.i(hit.index); if (hit.index != -1) { w.v(hit.dist); w.vn(hit.co, 3); }
    for (float radius : {0.0f, 0.05f}) {
      hit.index = -1; hit.dist = BVH_RAYCAST_DIST_MAX;
      done(BLI_bvhtree_ray_cast(t, co, dir, radius, &hit, ray_cb, &d));
      BLI_bvhtree_ray_cast_all(t, co, dir, radius, 5.0f, ray_cb, &d); done(0);
    }
    done(BLI_bvhtree_range_query(t, co, 0.3f, range_cb, &d));
    float plane[4] = {dir.x, dir.y, dir.z, -math::dot(dir, co)};
    uint num = 0; int *cut = BLI_bvhtree_intersect_plane(t, plane, &num);
    for (uint i = 0; i < num; i++) d.h = mix(d.h, cut[i]);
    if (cut) MEM_delete(cut);
    done(num);
  }
}

int main(int, char **argv)
{
  Fixture w(argv[1], "BVHTree: every search, with the order in which it meets the elements", "bvh.cc");
  Rng r{11};
  struct { int kind, n, type, axis; float eps; } cases[] = {
      {0, 1, 2, 6, 0}, {0, 2, 2, 6, 0}, {0, 3, 4, 6, 0}, {0, 7, 8, 8, 0}, {0, 100, 2, 6, 0}, {0, 333, 4, 6, 0.01f},
      {1, 200, 4, 6, 0}, {2, 50, 2, 6, 0}, {0, 400, 4, 26, 0}, {0, 400, 8, 14, 0.02f}, {1, 300, 8, 8, 0}, {0, 700, 32, 6, 0},
      {0, 1500, 2, 6, 0}, {1, 2000, 4, 6, 0}, {0, 3000, 5, 26, 0}, {0, 100000, 2, 6, 0}};
  for (auto c : cases) {
    uint64_t seed = r.next() >> 1; Rng q{seed};
    float size = c.n > 10000 ? 0.004f : 0.06f;
    Vector<Elem> e = soup(q, c.kind, c.n, size), f = soup(q, c.kind, c.n / 2 + 1, size);
    BVHTree *t = build(e, c.eps, c.type, c.axis), *u = build(f, 0.0f, 4, c.axis == 8 ? 8 : 6);
    w.tag("tree"); w.i(c.kind); w.i(c.n); w.i(c.type); w.i(c.axis); w.v(c.eps); w.v(size); w.i(int64_t(seed));
    float a[3], b[3]; BLI_bvhtree_get_bounding_box(t, a, b); w.vn(a, 3); w.vn(b, 3);
    Data d{e, MIX, 0};
    queries(w, q, t, d, c.kind, c.n);
    uint n = 0; BVHTreeOverlap *o;
    n = 0; o = BLI_bvhtree_overlap(t, u, &n, nullptr, nullptr); pairs(w, "two", o, n);
    n = 0; o = BLI_bvhtree_overlap(t, u, &n, some_cb, nullptr); pairs(w, "some", o, n);
    n = 0; o = BLI_bvhtree_overlap(t, t, &n, some_cb, nullptr); pairs(w, "twice", o, n);
    n = 0; o = BLI_bvhtree_overlap_self(t, &n, some_cb, nullptr); pairs(w, "self", o, n);
    n = 0; o = BLI_bvhtree_overlap_ex(t, u, &n, some_cb, nullptr, 2, BVH_OVERLAP_RETURN_PAIRS); pairs(w, "limited", o, n);
    // Move the elements, half of them along a path.
    Vector<Elem> g = soup(q, 0, c.n, size), g2 = soup(q, 0, c.n, size);
    for (int i = 0; i < c.n; i++) BLI_bvhtree_update_node(t, i, g[i].p[0], i % 2 ? &g2[i].p[0].x : nullptr, 3);
    BLI_bvhtree_update_tree(t);
    Data m{g, MIX, 0};
    queries(w, q, t, m, 0, c.n);
    BLI_bvhtree_free(t); BLI_bvhtree_free(u);
  }
  for (int i = 0; i < 40; i++) {
    float bv[6], a[3], b[3], pos[3];
    for (int k = 0; k < 3; k++) { bv[2 * k] = r.range(-1, 0.5f); bv[2 * k + 1] = bv[2 * k] + r.unit(); a[k] = r.range(-2, 2); b[k] = i % 5 ? r.range(-0.3f, 0.3f) : a[k] + (k == 0); }
    float dist = BLI_bvhtree_bb_raycast(bv, a, b, pos);
    w.tag("bb"); w.vn(bv, 6); w.vn(a, 3); w.vn(b, 3); w.v(dist); w.vn(pos, 3);
  }
  w.tag("end");
}
