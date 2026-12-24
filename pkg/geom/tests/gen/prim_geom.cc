// SPDX-License-Identifier: GPL-3.0-or-later
// Fixtures for pkg/geom/prim from the functions of math_geom.cc themselves.
//   bash build_oracle.sh prim_geom.cc -o ~/oracle/prim_geom && ~/oracle/prim_geom ../data
#include "prim_common.hh"

#define F [](Gen & g, Out & o)
#define TRI V3 a = g.v3(), b = g.v3(), c = g.v3();

static void hit(Out &o, bool ok, float lambda, const float *uv) { o.i(ok); if (ok) { o.f(lambda); o.v2(uv); } }
static void opt(Out &o, bool ok, float x) { o.i(ok); if (ok) o.f(x); }
static void opt3(Out &o, bool ok, const float *x) { o.i(ok); if (ok) o.v3(x); }

static void box(Gen &g, V3 &lo, V3 &hi)
{
  V3 a = g.v3(), b = g.v3();
  for (int i = 0; i < 3; i++) { lo[i] = min_ff(a[i], b[i]); hi[i] = max_ff(a[i], b[i]); }
}

static void ray(Suite &s)
{
  s.exact("isect_ray_tri_watertight_v3", F { TRI V3 p = g.v3(), d = g.v3(); float l, uv[2];
    bool ok = isect_ray_tri_watertight_v3_simple(p, d, a, b, c, &l, uv); hit(o, ok, l, uv); });
  // A ray at a point of the triangle, or of its edge: hits nearly always.
  s.exact("isect_ray_tri_watertight_v3_at", F { TRI V3 p = g.v3(); float u = g.unit(), v = g.below(3) ? g.unit() * (1.0f - u) : 0.0f; V3 d;
    for (int i = 0; i < 3; i++) d[i] = (a[i] + (b[i] - a[i]) * u + (c[i] - a[i]) * v) - p[i];
    float l, uv[2]; bool ok = isect_ray_tri_watertight_v3_simple(p, d, a, b, c, &l, uv); hit(o, ok, l, uv); });
  s.exact("isect_ray_tri_watertight_v3_precalc", F { V3 d = g.v3(); IsectRayPrecalc p; isect_ray_tri_watertight_v3_precalc(&p, d);
    o.i(p.kx); o.i(p.ky); o.i(p.kz); o.f(p.sx); o.f(p.sy); o.f(p.sz); });
  s.exact("isect_ray_tri_v3", F { TRI V3 p = g.v3(), d = g.v3(); float l, uv[2]; bool ok = isect_ray_tri_v3(p, d, a, b, c, &l, uv); hit(o, ok, l, uv); });
  s.exact("isect_ray_tri_epsilon_v3", F { TRI V3 p = g.v3(), d = g.v3(); float e = g.range(0.0f, 0.1f), l, uv[2];
    bool ok = isect_ray_tri_epsilon_v3(p, d, a, b, c, &l, uv, e); hit(o, ok, l, uv); });
  s.exact("isect_line_segment_tri_v3", F { TRI V3 p = g.v3(), d = g.v3(); float l, uv[2]; bool ok = isect_line_segment_tri_v3(p, d, a, b, c, &l, uv); hit(o, ok, l, uv); });
  s.exact("isect_line_tri_v3", F { TRI V3 p = g.v3(), d = g.v3(); float l, uv[2]; bool ok = isect_line_tri_v3(p, d, a, b, c, &l, uv); hit(o, ok, l, uv); });
  s.exact("isect_line_segment_tri_epsilon_v3", F { TRI V3 p = g.v3(), d = g.v3(); float e = g.range(0.0f, 0.1f), l, uv[2];
    bool ok = isect_line_segment_tri_epsilon_v3(p, d, a, b, c, &l, uv, e); hit(o, ok, l, uv); });
  s.exact("isect_axial_line_segment_tri_v3", F { TRI V3 p = g.v3(); int axis = g.below(3); V3 q = p; q[axis] = g.f(); float l;
    bool ok = isect_axial_line_segment_tri_v3(axis, p, q, a, b, c, &l); opt(o, ok, l); });
  s.exact("isect_ray_plane_v3", F { V3 p = g.v3(), d = g.v3(); V4 pl = g.v4(); bool clip = g.below(2); float l;
    bool ok = isect_ray_plane_v3(p, d, pl, &l, clip); opt(o, ok, l); });
  s.exact("isect_ray_line_v3", F { V3 p = g.v3(), d = g.v3(), a = g.v3(), b = g.v3(); float l; bool ok = isect_ray_line_v3(p, d, a, b, &l); opt(o, ok, l); });
  s.exact("closest_on_tri_to_point_v3", F { TRI V3 p = g.v3(), r, w; closest_on_tri_to_point_v3(r, w, p, a, b, c); o.v3(r); o.v3(w); });
  s.exact("isect_tri_tri_v3_ex", F { V3 t[3], u[3]; for (V3 &x : t) x = g.v3(); for (V3 &x : u) x = g.v3(); V3 a, b; int n;
    bool ok = isect_tri_tri_v3_ex((float (*)[3])t, (float (*)[3])u, a, b, &n); o.i(ok); if (ok) { o.v3(a); o.v3(b); o.i(n); } });
}

static void planes(Suite &s)
{
  s.exact("plane_point_side_v3", F { V4 p = g.v4(); V3 a = g.v3(); o.f(plane_point_side_v3(p, a)); });
  s.exact("plane_from_point_normal_v3", F { V3 a = g.v3(), n = g.v3(); V4 p; plane_from_point_normal_v3(p, a, n); o.v4(p); });
  s.exact("plane_to_point_vector_v3", F { V4 p = g.v4(); V3 a, n; plane_to_point_vector_v3(p, a, n); o.v3(a); o.v3(n);
    plane_to_point_vector_v3_normalized(p, a, n); o.v3(a); o.v3(n); });
  s.exact("axis_dominant_v3", F { V3 v = g.v3(); int a, b; axis_dominant_v3(&a, &b, v); o.i(a); o.i(b); float m = axis_dominant_v3_max(&a, &b, v);
    o.i(a); o.i(b); o.f(m); o.i(axis_dominant_v3_single(v)); o.i(axis_dominant_v3_ortho_single(v)); o.i(max_axis_v3(v)); o.i(min_axis_v3(v)); });
  s.exact("isect_plane_plane_plane_v3", F { V4 a = g.v4(), b = g.v4(), c = g.v4(); V3 r; bool ok = isect_plane_plane_plane_v3(a, b, c, r); opt3(o, ok, r); });
  s.exact("isect_plane_plane_v3", F { V4 a = g.v4(), b = g.v4(); V3 r, n; bool ok = isect_plane_plane_v3(a, b, r, n); opt3(o, ok, r); if (ok) o.v3(n); });
  s.exact("isect_line_plane_v3", F { V3 a = g.v3(), b = g.v3(), c = g.v3(), n = g.v3(), r; bool ok = isect_line_plane_v3(r, a, b, c, n); opt3(o, ok, r); });
  s.exact("isect_point_planes_v3", F { int n = g.below(4); V4 p[4]; for (int i = 0; i < n; i++) p[i] = g.v4(); V3 a = g.v3();
    o.i(isect_point_planes_v3((float (*)[4])p, n, a)); o.i(isect_point_planes_v3_negated((float (*)[4])p, n, a)); });
  s.exact("isect_planes_v3", F { int n = g.below(8); V4 p[8]; for (int i = 0; i < n; i++) { V3 no = g.n3(); p[i] = {no.x, no.y, no.z, g.f()}; }
    bool ok = isect_planes_v3_fn((float (*)[4])p, n, 1e-4f, 1e-5f, [](const float co[3], int i, int j, int k, void *u) {
      Out &o = *(Out *)u; o.v3(co); o.i(i); o.i(j); o.i(k); }, &o); o.i(ok); });
}

static void boxes(Suite &s)
{
  s.exact("aabb_get_near_far_from_plane", F { V3 n = g.v3(), a = g.v3(), b = g.v3(), p, q; aabb_get_near_far_from_plane(n, a, b, p, q); o.v3(p); o.v3(q); });
  s.exact("isect_aabb_planes_v3", F { int n = g.below(4); V4 p[4]; for (int i = 0; i < n; i++) p[i] = g.v4(); V3 a, b; box(g, a, b);
    o.i(isect_aabb_planes_v3((float (*)[4])p, n, a, b)); });
  s.exact("isect_aabb_aabb_v3", F { V3 a, b, c, d; box(g, a, b); box(g, c, d); o.i(isect_aabb_aabb_v3(a, b, c, d)); });
  s.exact("isect_ray_aabb_v3", F { V3 p = g.v3(), d = g.v3(), a, b; box(g, a, b); IsectRayAABB_Precalc pre; isect_ray_aabb_v3_precalc(&pre, p, d);
    float t; bool ok = isect_ray_aabb_v3(&pre, a, b, &t); opt(o, ok, t); });
  s.exact("isect_ray_aabb_v3_simple", F { V3 p = g.v3(), d = g.v3(), a, b; box(g, a, b); float t, u;
    bool ok = isect_ray_aabb_v3_simple(p, d, a, b, &t, &u);
    // C leaves the sign of fmax(0, -0) open, so -0 is written as 0.
    opt(o, ok, t + 0.0f); if (ok) o.f(u + 0.0f); });
  s.exact("dist_squared_ray_to_seg_v3", F { V3 p = g.v3(), d = g.n3(), a = g.v3(), b = g.v3(), r; float l; o.f(dist_squared_ray_to_seg_v3(p, d, a, b, r, &l)); o.v3(r); o.f(l); });
  s.tame("dist_squared_ray_to_aabb_v3", F { V3 p = g.v3(), d = g.n3(), a, b, r; box(g, a, b); float l; o.f(dist_squared_ray_to_aabb_v3_simple(p, d, a, b, r, &l)); o.v3(r); o.f(l); });
  s.tame("dist_squared_to_projected_aabb", F { M4 m = g.proj(); V2 win = {640.0f, 480.0f}; V2 mval; mval.x = g.range(0.0f, 640.0f); mval.y = g.range(0.0f, 480.0f);
    V3 a, b; box(g, a, b); DistProjectedAABBPrecalc pre; dist_squared_to_projected_aabb_precalc(&pre, m.m, win, mval);
    o.v3(pre.ray_origin); o.v3(pre.ray_direction); o.v3(pre.ray_inv_dir); bool c[3] = {true, true, true}; o.f(dist_squared_to_projected_aabb(&pre, a, b, c)); for (bool x : c) o.i(x);
    o.f(dist_squared_to_projected_aabb_simple(m.m, win, mval, a, b)); });
  s.exact("planes_from_projmat", F { M4 m = g.m4(); V4 p[6]; planes_from_projmat(m.m, p[0], p[1], p[2], p[3], p[4], p[5]); for (V4 &x : p) o.v4(x); });
}

int main(int argc, char **argv)
{
  std::string dir = argc > 1 ? argv[1] : "../data";
  { Suite s((dir + "/prim_ray.txt").c_str(), "Rays, planes, boxes and triangle pairs", 1000); ray(s); planes(s); boxes(s); }
}
