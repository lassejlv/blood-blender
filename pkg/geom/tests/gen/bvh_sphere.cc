// SPDX-License-Identifier: GPL-3.0-or-later
// build_oracle.sh bvh_sphere.cc -o p && ./p pkg/geom/tests/data/bvh_sphere.txt
// The three callbacks are copied from blenkernel/intern/bvhutils.cc of 5.3.1, with a mesh of our own.
#include "BLI_kdopbvh.hh"
#include "BLI_math_geom_c.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_vector.hh"
#include "fix.hh"
#include <cfloat>
using namespace blender;

struct M { Vector<float3> co; Vector<int2> edges; Vector<int> verts; };

static float sphereray_tri(const BVHTreeRay *ray, float radius, const float m_dist, const float v0[3], const float v1[3], const float v2[3])
{
  float idist, p1[3], hit_point[3];
  madd_v3_v3v3fl(p1, ray->origin, ray->direction, m_dist);
  if (isect_sweeping_sphere_tri_v3(ray->origin, p1, radius, v0, v1, v2, &idist, hit_point)) return idist * m_dist;
  return FLT_MAX;
}
static void tris_cb(void *u, int index, const BVHTreeRay *ray, BVHTreeRayHit *hit)
{
  const M *m = (const M *)u;
  const float *a = m->co[m->verts[3 * index]], *b = m->co[m->verts[3 * index + 1]], *c = m->co[m->verts[3 * index + 2]];
  float dist = sphereray_tri(ray, ray->radius, hit->dist, a, b, c);
  if (dist >= 0 && dist < hit->dist) { hit->index = index; hit->dist = dist; madd_v3_v3v3fl(hit->co, ray->origin, ray->direction, dist); normal_tri_v3(hit->no, a, b, c); }
}
static void vert_do(int index, const float v[3], const BVHTreeRay *ray, BVHTreeRayHit *hit)
{
  const float *r1 = ray->origin; float r2[3], i1[3];
  add_v3_v3v3(r2, r1, ray->direction);
  closest_to_line_segment_v3(i1, v, r1, r2);
  if (dot_v3v3v3(r1, i1, r2) >= 0.0f) {
    const float dist = len_v3v3(r1, i1);
    if (dist < hit->dist) { hit->index = index; hit->dist = dist; copy_v3_v3(hit->co, i1); }
  }
}
static void verts_cb(void *u, int index, const BVHTreeRay *ray, BVHTreeRayHit *hit) { vert_do(index, ((const M *)u)->co[index], ray, hit); }
static void edges_cb(void *u, int index, const BVHTreeRay *ray, BVHTreeRayHit *hit)
{
  const M *m = (const M *)u;
  const float radius_sq = ray->radius * ray->radius;
  const float *v1 = m->co[m->edges[index][0]], *v2 = m->co[m->edges[index][1]], *r1 = ray->origin;
  float r2[3], i1[3], i2[3];
  if (equals_v3v3(v1, v2)) { vert_do(index, v1, ray, hit); return; }
  add_v3_v3v3(r2, r1, ray->direction);
  if (isect_line_line_v3(v1, v2, r1, r2, i1, i2)) {
    if (dot_v3v3v3(r1, i2, r2) >= 0.0f) {
      const float dist = len_v3v3(r1, i2);
      if (dist < hit->dist) {
        const float e_fac = line_point_factor_v3(i1, v1, v2);
        if (e_fac < 0.0f) copy_v3_v3(i1, v1); else if (e_fac > 1.0f) copy_v3_v3(i1, v2);
        if (len_squared_v3v3(i1, i2) <= radius_sq) { hit->index = index; hit->dist = dist; copy_v3_v3(hit->co, i2); }
      }
    }
  }
}

int main(int, char **argv)
{
  Fixture w(argv[1], "Spheres cast at the points, edges and triangles of meshes", "bvh_sphere.cc");
  Rng r{31};
  for (int n : {1, 12, 150}) {
    M m;
    float size = n > 100 ? 0.12f : 0.5f;
    for (int i = 0; i < n; i++) {
      float3 c; c.x = r.unit(); c.y = r.unit(); c.z = r.unit();
      for (int k = 0; k < 3; k++) { float3 p; for (int a = 0; a < 3; a++) p[a] = c[a] + r.range(-size, size); m.co.append(p); m.verts.append(3 * i + k); m.edges.append(int2(3 * i + k, i % 7 == 6 ? 3 * i + k : 3 * i + (k + 1) % 3)); }
    }
    w.tag("mesh"); w.i(m.co.size()); for (auto &p : m.co) w.vn(p, 3);
    w.i(m.edges.size()); for (auto &e : m.edges) { w.i(e[0]); w.i(e[1]); }
    w.i(n); for (int v : m.verts) w.i(v);
    BVHTree *vt = BLI_bvhtree_new(m.co.size(), 0, 2, 6), *et = BLI_bvhtree_new(m.edges.size(), 0, 2, 6), *tt = BLI_bvhtree_new(n, 0, 2, 6);
    for (int i : m.co.index_range()) BLI_bvhtree_insert(vt, i, m.co[i], 1);
    for (int i : m.edges.index_range()) { float co[2][3]; copy_v3_v3(co[0], m.co[m.edges[i][0]]); copy_v3_v3(co[1], m.co[m.edges[i][1]]); BLI_bvhtree_insert(et, i, co[0], 2); }
    for (int i = 0; i < n; i++) BLI_bvhtree_insert(tt, i, m.co[3 * i], 3);
    BLI_bvhtree_balance(vt); BLI_bvhtree_balance(et); BLI_bvhtree_balance(tt);
    for (int k = 0; k < 60; k++) {
      float3 o, d; for (int a = 0; a < 3; a++) { o[a] = r.range(-0.5f, 1.5f); d[a] = r.range(0, 1); }
      d = math::normalize(d - o);
      if (k % 6 == 5) d = float3(0, 0, 1);
      float radius = k % 3 == 0 ? 0.2f : 0.03f, dist = k % 4 == 3 ? 0.6f : 5.0f;
      w.tag("q"); w.vn(o, 3); w.vn(d, 3); w.v(radius); w.v(dist);
      auto cast = [&](BVHTree *t, BVHTree_RayCastCallback cb) {
        BVHTreeRayHit hit{}; hit.index = -1; hit.dist = dist;
        BLI_bvhtree_ray_cast(t, o, d, radius, &hit, cb, &m);
        w.i(hit.index); if (hit.index != -1) { w.vn(hit.co, 3); w.vn(hit.no, 3); w.v(hit.dist); }
      };
      cast(vt, verts_cb); cast(et, edges_cb); cast(tt, tris_cb);
    }
    BLI_bvhtree_free(vt); BLI_bvhtree_free(et); BLI_bvhtree_free(tt);
  }
  w.tag("end");
}
