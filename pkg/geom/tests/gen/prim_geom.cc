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

static void poly(Suite &s)
{
  s.exact("normal_tri_v3", F { TRI V3 n; float l = normal_tri_v3(n, a, b, c); o.v3(n); o.f(l); cross_tri_v3(n, a, b, c); o.v3(n); });
  s.exact("normal_quad_v3", F { TRI V3 d = g.v3(), n; float l = normal_quad_v3(n, a, b, c, d); o.v3(n); o.f(l); });
  s.exact("poly_v3", F { int n = 1 + g.below(8); V3 v[8], r; for (int i = 0; i < n; i++) v[i] = g.v3(); auto p = (float (*)[3])v;
    cross_poly_v3(r, p, n); o.v3(r); float l = normal_poly_v3(r, p, n); o.v3(r); o.f(l); o.f(area_poly_v3(p, n)); o.f(area_squared_poly_v3(p, n)); });
  s.exact("poly_v2", F { int n = 1 + g.below(8); V2 v[8]; for (int i = 0; i < n; i++) v[i] = g.v2(); auto p = (float (*)[2])v;
    o.f(cross_poly_v2(p, n)); o.f(area_poly_v2(p, n)); o.f(area_poly_signed_v2(p, n)); o.f(area_squared_poly_v2(p, n)); if (n > 2) o.i(is_poly_convex_v2(p, n)); });
  s.exact("tri_v2", F { V2 a = g.v2(), b = g.v2(), c = g.v2(); o.f(cross_tri_v2(a, b, c)); o.f(area_tri_signed_v2(a, b, c)); o.f(area_tri_v2(a, b, c)); o.f(area_squared_tri_v2(a, b, c)); });
  s.exact("area_v3", F { TRI V3 d = g.v3(); o.f(area_tri_v3(a, b, c)); o.f(area_squared_tri_v3(a, b, c)); o.f(area_tri_signed_v3(a, b, c, d));
    o.f(area_quad_v3(a, b, c, d)); o.f(area_squared_quad_v3(a, b, c, d)); o.f(cotangent_tri_weight_v3(a, b, c)); });
  s.exact("volume", F { TRI V3 d = g.v3(); o.f(volume_tetrahedron_v3(a, b, c, d)); o.f(volume_tetrahedron_signed_v3(a, b, c, d));
    o.f(volume_tri_tetrahedron_signed_v3_6x(a, b, c)); o.f(volume_tri_tetrahedron_signed_v3(a, b, c)); });
  s.exact("quad_shape", F { TRI V3 d = g.v3(); if (g.below(2)) a.z = b.z = c.z = d.z = 0.0f;
    o.i(is_edge_convex_v3(a, b, c, d)); o.i(is_quad_convex_v3(a, b, c, d)); o.i(is_quad_flip_v3(a, b, c, d)); o.i(is_quad_flip_v3_first_third_fast(a, b, c, d));
    V2 p = g.v2(), q = g.v2(), r = g.v2(), t = g.v2(); o.i(is_quad_convex_v2(p, q, r, t)); });
  s.exact("shell", F { V3 a = g.n3(), b = g.n3(); V2 c = g.n2(), d = g.n2(); o.f(shell_v3v3_normalized_to_dist(a, b)); o.f(shell_v2v2_normalized_to_dist(c, d));
    o.f(shell_v3v3_mid_normalized_to_dist(a, b)); o.f(shell_v2v2_mid_normalized_to_dist(c, d)); });
  s.exact("accumulate_vertex_normals", F { int n = 3 + g.below(4); V3 no = g.v3(), co[6], r[6], e[6]; float *pr[6]; const float *pc[6];
    for (int i = 0; i < n; i++) { co[i] = g.v3(); r[i] = g.v3(); pr[i] = r[i]; pc[i] = co[i]; }
    if (n == 3) accumulate_vertex_normals_tri_v3(r[0], r[1], r[2], no, co[0], co[1], co[2]);
    else if (n == 4) accumulate_vertex_normals_v3(r[0], r[1], r[2], r[3], no, co[0], co[1], co[2], co[3]);
    else accumulate_vertex_normals_poly_v3(pr, no, pc, (float (*)[3])e, n);
    for (int i = 0; i < n; i++) o.v3(r[i]); });
  s.exact("tangent_from_uv_v3", F { V2 u = g.v2(), v = g.v2(), w = g.v2(); TRI V3 n = g.v3(), t; tangent_from_uv_v3(u, v, w, a, b, c, n, t); o.v3(t); });
  s.exact("geodesic", F { TRI float d = fabsf(g.f()), e = fabsf(g.f()); o.f(geodesic_distance_propagate_across_triangle(a, b, c, d, e)); });
  s.loose("shell_angle_to_dist", F { o.f(shell_angle_to_dist(g.range(-0.2f, 1.5f))); });
  s.loose("cubic_tangent_factor_circle_v3", F { V3 a = g.n3(), b = g.n3(); if (g.below(8) == 0) b = a; o.f(cubic_tangent_factor_circle_v3(a, b)); });
}

static void dist(Suite &s)
{
  s.exact("closest_to_line_v2", F { V2 p = g.v2(), a = g.v2(), b = g.v2(), r; float l = closest_to_line_v2(r, p, a, b); o.v2(r); o.f(l); l = closest_to_line_segment_v2(r, p, a, b); o.v2(r); o.f(l); });
  s.exact("closest_to_line_v2_db", F { D2 p = g.d2(), a = g.d2(), b = g.d2(), r; double l = closest_to_line_v2_db(r, p, a, b); o.d(r.x); o.d(r.y); o.d(l); });
  s.exact("closest_to_line_v3", F { V3 p = g.v3(), a = g.v3(), b = g.v3(), r; float l = closest_to_line_v3(r, p, a, b); o.v3(r); o.f(l); l = closest_to_line_segment_v3(r, p, a, b); o.v3(r); o.f(l);
    l = closest_to_ray_v3(r, p, a, b); o.v3(r); o.f(l); });
  s.exact("closest_ray_to_segment_v3", F { V3 p = g.v3(), d = g.v3(), a = g.v3(), b = g.v3(), r; float l = closest_ray_to_segment_v3(p, d, a, b, r); o.v3(r); o.f(l); });
  s.tame("closest_seg_seg_v2", F { V2 a = g.v2(), b = g.v2(), c = g.v2(), d = g.v2(), p, q; float l, m, e = closest_seg_seg_v2(p, q, &l, &m, a, b, c, d); o.f(e); o.v2(p); o.v2(q); o.f(l); o.f(m); });
  s.exact("closest_to_plane", F { V4 l = g.v4(); V3 p = g.v3(), r; closest_to_plane_v3(r, l, p); o.v3(r); closest_to_plane_normalized_v3(r, l, p); o.v3(r);
    closest_to_plane3_v3(r, l, p); o.v3(r); closest_to_plane3_normalized_v3(r, l, p); o.v3(r); });
  s.exact("dist_v2", F { V2 p = g.v2(), a = g.v2(), b = g.v2(); o.f(dist_squared_to_line_v2(p, a, b)); o.f(dist_to_line_v2(p, a, b));
    o.f(dist_squared_to_line_segment_v2(p, a, b)); o.f(dist_to_line_segment_v2(p, a, b)); });
  s.exact("dist_v3", F { V3 p = g.v3(), a = g.v3(), b = g.v3(); o.f(dist_squared_to_line_v3(p, a, b)); o.f(dist_to_line_v3(p, a, b));
    o.f(dist_squared_to_line_segment_v3(p, a, b)); o.f(dist_to_line_segment_v3(p, a, b)); o.f(dist_squared_to_ray_v3_normalized(a, b, p)); });
  s.exact("dist_seg_seg_v2", F { V2 a = g.v2(), b = g.v2(), c = g.v2(), d = g.v2(); o.f(dist_seg_seg_v2(a, b, c, d)); });
  s.exact("dist_plane", F { V3 p = g.v3(); V4 l = g.v4(); o.f(dist_signed_squared_to_plane_v3(p, l)); o.f(dist_squared_to_plane_v3(p, l)); o.f(dist_signed_to_plane_v3(p, l)); o.f(dist_to_plane_v3(p, l));
    o.f(dist_signed_squared_to_plane3_v3(p, l)); o.f(dist_squared_to_plane3_v3(p, l)); o.f(dist_signed_to_plane3_v3(p, l)); o.f(dist_to_plane3_v3(p, l)); });
  s.exact("dist_corner", F { V3 p = g.v3(); TRI V3 r = g.v3(); o.f(dist_signed_squared_to_corner_v3v3v3(p, a, b, c, r)); });
  s.exact("factors", F { V3 p = g.v3(), a = g.v3(), b = g.v3(), c = g.v3(); float e = g.unit() * 0.5f; o.f(ray_point_factor_v3_ex(p, a, b, e, -1.0f)); o.f(ray_point_factor_v3(p, a, b));
    o.f(line_point_factor_v3_ex(p, a, b, e, -1.0f)); o.f(line_point_factor_v3(p, a, b)); o.f(line_point_factor_v2_ex(p, a, b, e, -1.0f)); o.f(line_point_factor_v2(p, a, b)); o.f(line_plane_factor_v3(p, a, b, c)); });
  s.exact("limit_dist_v3", F { V3 a = g.v3(), b = g.v3(); float d = fabsf(g.f()); limit_dist_v3(a, b, d); o.v3(a); o.v3(b); });
}

static int whole(Gen &g) { return g.mode == 3 ? g.below(5) - 2 : g.mode == 4 ? int(uint32_t(g.r.next())) : g.below(201) - 100; }

static void flat(Suite &s)
{
  s.exact("isect_seg_seg_v2", F { V2 a = g.v2(), b = g.v2(), c = g.v2(), d = g.v2(); o.i(isect_seg_seg_v2(a, b, c, d)); o.i(isect_seg_seg_v2_simple(a, b, c, d)); });
  s.exact("isect_seg_seg_v2_int", F { int v[4][2]; for (auto &p : v) for (int &x : p) x = whole(g); o.i(isect_seg_seg_v2_int(v[0], v[1], v[2], v[3])); });
  s.exact("isect_seg_seg_v2_lambda_mu_db", F { D2 a = g.d2(), b = g.d2(), c = g.d2(), d = g.d2(); double l = 0, m = 0; o.i(isect_seg_seg_v2_lambda_mu_db(a, b, c, d, &l, &m)); o.d(l); o.d(m); });
  s.exact("isect_line_line_v2_point", F { V2 a = g.v2(), b = g.v2(), c = g.v2(), d = g.v2(), r; bool ok = isect_line_line_v2_point(a, b, c, d, r) == ISECT_LINE_LINE_CROSS; o.i(ok); if (ok) o.v2(r); });
  s.exact("isect_seg_seg_v2_point", F { V2 a = g.v2(), b = g.v2(), c = g.v2(), d = g.v2(), r; if (g.below(4) == 0) b = a; bool ok = isect_seg_seg_v2_point(a, b, c, d, r) == 1; o.i(ok); if (ok) o.v2(r);
    ok = isect_seg_seg_v2_point_ex(a, b, c, d, g.range(-0.1f, 0.1f), r) == 1; o.i(ok); if (ok) o.v2(r); });
  s.exact("isect_ray_seg_v2", F { V2 a = g.v2(), b = g.v2(), c = g.v2(), d = g.v2(); float l, u; bool ok = isect_ray_seg_v2(a, b, c, d, &l, &u); opt(o, ok, l); if (ok) o.f(u); });
  s.exact("isect_line_sphere_v2", F { V2 a = g.v2(), b = g.v2(), c = g.v2(), p{0, 0}, q{0, 0}; int n = isect_line_sphere_v2(a, b, c, g.f(), p, q); o.i(n); o.v2(p); o.v2(q); });
  s.exact("isect_point_poly_v2", F { V2 p = g.v2(), v[8]; int n = g.below(9); for (int i = 0; i < n; i++) v[i] = g.v2(); o.i(isect_point_poly_v2(p, (float (*)[2])v, n)); });
  s.exact("isect_point_tri_v2", F { V2 p = g.v2(), a = g.v2(), b = g.v2(), c = g.v2(), d = g.v2(); o.i(isect_point_tri_v2(p, a, b, c)); o.i(isect_point_tri_v2_cw(p, a, b, c)); o.i(isect_point_quad_v2(p, a, b, c, d)); });
  s.exact("isect_point_tri_v2_int", F { int v[6]; for (int &x : v) x = whole(g); o.i(isect_point_tri_v2_int(v[0], v[1], v[2], v[3], v[4], v[5])); });
  s.exact("isect_tri_tri_v2", F { V2 v[6]; for (V2 &x : v) x = g.v2(); o.i(isect_tri_tri_v2(v[0], v[1], v[2], v[3], v[4], v[5])); });
  // Coordinates whose products fit: the overflow of the others is undefined in C++, and stops the
  // program when it divides the least number by -1.
  s.exact("lasso", F { int n = g.below(9), m = g.mode == 3 ? 5 : 2001; int2 v[8]; for (int i = 0; i < n; i++) { v[i][0] = g.below(m) - m / 2; v[i][1] = g.below(m) - m / 2; }
    int p[4]; for (int &x : p) x = g.below(m) - m / 2; Span<int2> l(v, n); rcti r{0, 0, 0, 0}; if (n) BLI_lasso_boundbox(&r, l); o.i(r.xmin); o.i(r.xmax); o.i(r.ymin); o.i(r.ymax);
    o.i(BLI_lasso_is_point_inside(l, p[0], p[1], 1)); o.i(BLI_lasso_is_edge_inside(l, p[0], p[1], p[2], p[3], 1)); });
}

static void space(Suite &s)
{
  s.exact("isect_seg_seg_v3", F { V3 a = g.v3(), b = g.v3(), c = g.v3(), d = g.v3(), p, q; isect_seg_seg_v3(a, b, c, d, p, q); o.v3(p); o.v3(q); });
  s.exact("isect_line_sphere_v3", F { TRI V3 p{0, 0, 0}, q{0, 0, 0}; int n = isect_line_sphere_v3(a, b, c, g.f(), p, q); o.i(n); o.v3(p); o.v3(q); });
  s.exact("isect_line_line_v3", F { TRI V3 d = g.v3(), p{0, 0, 0}, q{0, 0, 0}; if (g.below(2)) a.z = b.z = c.z = d.z; int n = isect_line_line_v3(a, b, c, d, p, q); o.i(n); o.v3(p); o.v3(q);
    float l; bool ok = isect_line_line_strict_v3(a, b, c, d, p, &l); opt3(o, ok, p); if (ok) o.f(l); });
  s.exact("isect_ray_ray_v3", F { TRI V3 d = g.v3(); float l, m; bool ok = isect_ray_ray_v3(a, b, c, d, &l, &m); opt(o, ok, l); if (ok) o.f(m);
    ok = isect_ray_ray_epsilon_v3(a, b, c, d, 0.1f, &l, &m); opt(o, ok, l); if (ok) o.f(m); });
  s.exact("isect_point_tri_v3", F { V3 p = g.v3(); TRI V3 r; bool ok = isect_point_tri_v3(p, a, b, c, r); opt3(o, ok, r); o.i(point_in_slice_seg(p, a, b)); });
  s.exact("clip_segment_v3_plane", F { V3 a = g.v3(), b = g.v3(), p = a, q = b; V4 l = g.v4(); bool ok = clip_segment_v3_plane(a, b, l, p, q); opt3(o, ok, p); if (ok) o.v3(q); });
  s.exact("clip_segment_v3_plane_n", F { V3 a = g.v3(), b = g.v3(), p, q; V4 l[4]; int n = g.below(4); for (int i = 0; i < n; i++) l[i] = g.v4(); bool ok = clip_segment_v3_plane_n(a, b, (float (*)[4])l, n, p, q); opt3(o, ok, p); if (ok) o.v3(q); });
  s.exact("isect_sweeping_sphere_tri_v3", F { TRI V3 p = g.v3(), q = g.v3(), r; float l; bool ok = isect_sweeping_sphere_tri_v3(p, q, g.unit() * 0.5f, a, b, c, &l, r); opt(o, ok, l); if (ok) o.v3(r); });
}

static void interp(Suite &s)
{
  // A point of the plane of the triangle, or any.
  s.exact("interp_weights_tri_v3", F { TRI V3 p = g.v3(); if (g.below(2)) { float u = g.unit(), v = g.unit(); for (int i = 0; i < 3; i++) p[i] = a[i] + (b[i] - a[i]) * u + (c[i] - a[i]) * v; }
    V3 w; interp_weights_tri_v3(w, a, b, c, p); o.v3(w); });
  s.exact("interp_weights_quad_v3", F { TRI V3 d = g.v3(), p = g.v3(); if (g.below(6) == 0) p = g.below(2) ? a : c; V4 w; interp_weights_quad_v3(w, a, b, c, d, p); o.v4(w); });
  s.exact("barycentric_v2", F { V2 a = g.v2(), b = g.v2(), c = g.v2(), p = g.v2(); V3 w; barycentric_weights_v2(a, b, c, p, w); o.v3(w); o.i(barycentric_inside_triangle_v2(w));
    barycentric_weights_v2_clamped(a, b, c, p, w); o.v3(w); o.i(barycentric_inside_triangle_v2(w)); bool ok = barycentric_coords_v2(a, b, c, p, w); opt3(o, ok, w); });
  s.exact("barycentric_weights_v2_persp", F { V4 a = g.v4(), b = g.v4(), c = g.v4(); V2 p = g.v2(); V3 w; barycentric_weights_v2_persp(a, b, c, p, w); o.v3(w); });
  s.exact("barycentric_weights_v2_quad", F { V2 a = g.v2(), b = g.v2(), c = g.v2(), d = g.v2(), p = g.v2(); V4 w; barycentric_weights_v2_quad(a, b, c, d, p, w); o.v4(w); });
  s.exact("interp_weights_poly_v3", F { int n = 2 + g.below(7); V3 v[9], p = g.v3(); bool z = g.below(2); for (int i = 0; i < n; i++) { v[i] = g.v3(); if (z) v[i].z = p.z; } v[n] = v[0];
    if (g.below(4) == 0) p = v[g.below(n)]; float w[9] = {0}; interp_weights_poly_v3(w, (float (*)[3])v, n, p); for (int i = 0; i < n; i++) o.f(w[i]); });
  s.exact("interp_weights_poly_v2", F { int n = 2 + g.below(7); V2 v[9], p = g.v2(); for (int i = 0; i < n; i++) v[i] = g.v2(); v[n] = v[0];
    int k = g.below(6), j = g.below(n); if (k == 0) p = v[j]; if (k == 1) for (int i = 0; i < 2; i++) p[i] = v[j][i] + (v[(j + 1) % n][i] - v[j][i]) * 0.25f;
    float w[9] = {0}; interp_weights_poly_v2(w, (float (*)[2])v, n, p); for (int i = 0; i < n; i++) o.f(w[i]); });
  s.exact("interp_cubic_v3", F { V3 a = g.v3(), b = g.v3(), c = g.v3(), d = g.v3(), x, v; float t = g.unit(); interp_cubic_v3(x, v, a, b, c, d, t); o.v3(x); o.v3(v); });
  s.exact("interp_sparse_array", F { int n = g.below(12); float v[12]; for (int i = 0; i < n; i++) v[i] = g.below(2) ? 7.0f : g.f(); o.i(interp_sparse_array(v, n, 7.0f)); for (int i = 0; i < n; i++) o.f(v[i]); });
  s.exact("transform_point_by_tri_v3", F { V3 p = g.v3(); TRI V3 d = g.v3(), e = g.v3(), f = g.v3(), r; transform_point_by_tri_v3(r, p, a, b, c, d, e, f); o.v3(r); transform_point_by_seg_v3(r, p, a, b, c, d); o.v3(r); });
  s.exact("resolve_tri_uv", F { V2 p = g.v2(), a = g.v2(), b = g.v2(), c = g.v2(), r; resolve_tri_uv_v2(r, p, a, b, c); o.v2(r); V3 q = g.v3(), d = g.v3(), e = g.v3(), f = g.v3(); resolve_tri_uv_v3(r, q, d, e, f); o.v2(r); });
  s.exact("resolve_quad_uv", F { V2 p = g.v2(), a = g.v2(), b = g.v2(), c = g.v2(), d = g.v2(), r; float m[2][2]; if (g.below(3) == 0) { c.x = b.x; d.x = a.x; b.y = a.y; d.y = c.y; }
    resolve_quad_uv_v2(r, p, a, b, c, d); o.v2(r); resolve_quad_uv_v2_deriv(r, m, p, a, b, c, d); o.v2(r); o.v2(m[0]); o.v2(m[1]); o.f(resolve_quad_u_v2(p, a, b, c, d)); });
  s.exact("interp_bilinear", F { V3 v[4]; for (V3 &x : v) x = g.v3(); V3 r; float u = g.f(), t = g.f(); interp_bilinear_quad_v3((float (*)[3])v, u, t, r); o.v3(r); interp_barycentric_tri_v3((float (*)[3])v, u, t, r); o.v3(r); });
}

static void views(Suite &s)
{
  s.exact("axis_dominant_v3_to_m3", F { V3 n = g.n3(); float m[3][3]; axis_dominant_v3_to_m3(m, n); for (auto &c : m) o.v3(c); axis_dominant_v3_to_m3_negate(m, n); for (auto &c : m) o.v3(c); });
  s.exact("orthographic_m4", F { float v[6]; for (float &x : v) x = g.f(); float m[4][4]; bool ok = v[1] - v[0] != 0 && v[3] - v[2] != 0 && v[5] - v[4] != 0;
    o.i(ok); if (ok) { orthographic_m4(m, v[0], v[1], v[2], v[3], v[4], v[5]); for (auto &c : m) o.v4(c); perspective_m4(m, v[0], v[1], v[2], v[3], v[4], v[5]); for (auto &c : m) o.v4(c); } });
  s.exact("window_translate_m4", F { M4 w = g.m4(), p = g.m4(); if (g.below(2)) w.m[2][3] = -1.0f; float x = g.f(), y = g.f(); window_translate_m4(w.m, p.m, x, y); for (auto &c : w.m) o.v4(c); });
  s.exact("projmat_dimensions", F { M4 m = g.below(2) ? g.m4() : g.proj(); if (g.below(2)) m.m[3][3] = 0.0f; if (g.below(4) == 0) m.m[2][2] = -1.0f; float v[6]; double d[6];
    projmat_dimensions(m.m, v, v + 1, v + 2, v + 3, v + 4, v + 5); o.fn(v, 6); projmat_dimensions_db(m.m, d, d + 1, d + 2, d + 3, d + 4, d + 5); for (double x : d) o.d(x); });
  s.exact("projmat_from_subregion", F { M4 m = g.below(2) ? g.m4() : g.proj(), r; int w[2] = {1 + g.below(1000), 1 + g.below(1000)}; int v[4]; for (int &x : v) x = g.below(1000);
    projmat_from_subregion(m.m, w, v[0], v[1], v[2], v[3], r.m); for (auto &c : r.m) o.v4(c); });
  s.exact("box_clip_bounds_m4", F { M4 m = g.proj(); V3 bb[2]; box(g, bb[0], bb[1]); V4 b = g.v4(); auto p = (float (*)[3])bb; o.i(box_clip_bounds_m4(p, nullptr, m.m)); o.i(box_clip_bounds_m4(p, b, m.m));
    V3 lo = g.v3(), hi = lo; box_minmax_bounds_m4(lo, hi, p, m.m); o.v3(lo); o.v3(hi); });
  s.exact("vcloud_estimate_transform_v3", F { int n = 1 + g.below(8); V3 p[8], q[8]; float w[8], v[8]; for (int i = 0; i < n; i++) { p[i] = g.v3(); q[i] = g.v3(); w[i] = g.unit(); v[i] = g.unit(); }
    bool a = g.below(2), b = g.below(2); V3 l, k; float r[3][3], c[3][3]; vcloud_estimate_transform_v3(n, (float (*)[3])p, a ? w : nullptr, (float (*)[3])q, b ? v : nullptr, l, k, r, c);
    o.v3(l); o.v3(k); for (auto &x : r) o.v3(x); for (auto &x : c) o.v3(x); });
  s.exact("templates", F { TRI V3 d = g.v3(); o.v3(math::normal_quad(float3(a), float3(b), float3(c), float3(d))); o.v3(math::closest_to_line_segment(float3(a), float3(b), float3(c)));
    o.f(math::dist_squared_to_line_segment(float3(a), float3(b), float3(c))); V2 p = g.v2(), q = g.v2(), r = g.v2(), t = g.v2(), u = g.v2(); o.v2(math::closest_to_line_segment(float2(p), float2(q), float2(r)));
    o.f(math::dist_squared_to_line_segment(float2(p), float2(q), float2(r))); o.i(math::isect_point_tri(float2(p), float2(q), float2(r), float2(t))); o.i(math::isect_point_quad(float2(p), float2(q), float2(r), float2(t), float2(u))); });
  // The rest of that header against the functions of math_geom.cc that stand for them here.
  s.tame("templates_same", F { TRI V3 d = g.v3(); V4 l = g.v4(); V2 p = g.v2(), q = g.v2(), r = g.v2(), t = g.v2(); o.f(math::area_tri(float3(a), float3(b), float3(c))); o.f(math::cotangent_tri_weight(float3(a), float3(b), float3(c)));
    o.v4(math::plane_from_point_normal(float3(a), float3(b))); o.f(math::plane_point_side(float4(l), float3(a))); o.v3(math::closest_to_plane_normalized(float4(l), float3(a))); o.v3(math::closest_to_plane(float4(l), float3(a)));
    o.f(math::dist_squared_to_plane(float3(a), float4(l))); o.f(math::line_point_factor(float3(a), float3(b), float3(c))); o.f(math::line_point_factor(float2(p), float2(q), float2(r)));
    o.v3(math::barycentric_weights(float2(p), float2(q), float2(r), float2(t))); float u = g.unit(), v = g.unit(); o.v3(math::interp_bilinear_quad(float3(a), float3(b), float3(c), float3(d), u, v)); });
  s.loose("perspective_m4_fov", F { float v[4]; for (float &x : v) x = g.range(0.1f, 1.4f); float m[4][4]; perspective_m4_fov(m, -v[0], v[1], v[2], -v[3], 0.1f, 100.0f); for (auto &c : m) o.v4(c); });
  s.loose("polarview_m4", F { float v[4]; for (float &x : v) x = g.range(-6.0f, 6.0f); float m[4][4]; polarview_m4(m, v[0], v[1], v[2], v[3]); for (auto &c : m) o.v4(c); });
  s.loose("lookat_m4", F { V3 a = g.v3(), b = g.v3(); if (g.below(6) == 0) { b.x = a.x; b.z = a.z; } float m[4][4]; lookat_m4(m, a.x, a.y, a.z, b.x, b.y, b.z, g.range(-6.0f, 6.0f));
    // The last column grows with the distance to the origin, and so does its rounding.
    float d = 1.0f + fabsf(a.x) + fabsf(a.y) + fabsf(a.z); for (int i = 0; i < 3; i++) m[3][i] /= d; for (auto &c : m) o.v4(c); });
  s.loose("map_to_tube", F { V3 a = g.v3(); float u, v; bool ok = map_to_tube(&u, &v, a.x, a.y, a.z); o.f(u); o.f(v); o.f(ok); });
  s.loose("map_to_sphere", F { V3 a = g.v3(); float u, v; bool ok = map_to_sphere(&u, &v, a.x, a.y, a.z); o.f(u); o.f(v); o.f(ok); });
  s.loose("map_to_plane", F { V3 a = g.v3(), n = g.n3(); V2 r; map_to_plane_v2_v3v3(r, a, n); o.v2(r); map_to_plane_axis_angle_v2_v3v3fl(r, a, n, g.range(-6.0f, 6.0f)); o.v2(r); });
}

int main(int argc, char **argv)
{
  std::string dir = argc > 1 ? argv[1] : "../data";
  { Suite s((dir + "/prim_ray.txt").c_str(), "Rays, planes, boxes and triangle pairs", 1000); ray(s); planes(s); boxes(s); }
  { Suite s((dir + "/prim_poly.txt").c_str(), "Polygons and distances", 2000); poly(s); dist(s); }
  { Suite s((dir + "/prim_isect.txt").c_str(), "Lines, segments and lassos", 3000); flat(s); space(s); }
  { Suite s((dir + "/prim_interp.txt").c_str(), "Weights, projections and maps", 4000); interp(s); views(s); }
}
