// SPDX-License-Identifier: GPL-3.0-or-later
// build_oracle.sh kdtree_new.cc -o kdtree_new && ./kdtree_new pkg/geom/tests/data/kdtree_new.txt
#include "BLI_kdtree.hh"
#include "BLI_kdtree_new.hh"
#include "fix.hh"
#include <cmath>
using namespace blender;

static Vector<float3> cloud(Rng &r, int kind, int n)
{
  Vector<float3> p;
  for (int i = 0; i < n; i++) {
    float3 a, b;
    a.x = r.unit(); a.y = r.unit(); a.z = r.unit();
    b.x = r.below(6); b.y = r.below(6); b.z = r.below(6);
    if (kind == 0) p.append(a);
    if (kind == 1) p.append(b);
    if (kind == 2) p.append(float3(0.25f));
    if (kind == 3) p.append(float3(std::ldexp(a.x, -int(r.below(120))), 0.0f, a.y * 1e-6f)); // a deep tree
  }
  return p;
}

int main(int, char **argv)
{
  Fixture w(argv[1], "KDTreeNew and the duplicate searches of both kd-trees", "kdtree_new.cc");
  Rng r{7};
  struct { int kind, n; } cases[] = {{0, 1}, {0, 33}, {0, 700}, {1, 500}, {2, 100}, {3, 600}, {0, 20000}, {1, 30000}, {0, 200000}};
  for (auto c : cases) {
    // Input comes from the seed, not from the file: see geom.testing.Rng.
    uint64_t seed = r.next() >> 1;
    Rng q{seed};
    Vector<float3> p = cloud(q, c.kind, c.n);
    KDTreeNew<float3> t(p.as_span());
    w.tag("cloud"); w.i(c.kind); w.i(c.n); w.i(int64_t(seed));
    uint64_t h = MIX;
    for (int i : t.tree_indices()) h = mix(h, i);
    w.tag("order"); w.i(int64_t(h >> 1));
    float radius = c.kind == 1 ? 1.0f : 0.1f;
    for (int k = 0; k < 20; k++) {
      float3 co = k % 2 ? p[q.below(c.n)] : float3(q.range(-0.2f, 1.2f));
      w.tag("q"); w.vn(&co.x, 3);
      float d = -1; int i = t.find_nearest(co, &d);
      w.i(i); w.v(d);
      i = t.find_nearest_filtered(co, [](int x) { return x % 5 == 3; }, &d);
      w.i(i);
      KDTreeNew<float3>::Nearest near[10];
      int n = t.find_nearest_n(co, MutableSpan(near, 10));
      w.i(n);
      for (int j = 0; j < n; j++) { w.i(near[j].index); w.v(near[j].distance_sq); }
      Vector<KDTreeNew<float3>::Nearest> in;
      t.find_in_radius(co, radius, in);
      h = MIX;
      for (auto &x : in) h = mix(h, x.index);
      w.i(in.size()); w.i(t.count_in_radius(co, radius)); w.i(int64_t(h >> 1));
      h = MIX;
      t.foreach_in_radius(co, radius, [&](int x, float) { h = mix(h, x); });
      w.i(int64_t(h >> 1));
    }
    float range = c.kind == 1 ? 1.0f : 0.5f / std::cbrt(float(c.n));
    auto dups = [&](const char *tag, int found, Span<int> dup) {
      uint64_t h = MIX; for (int i : dup) h = mix(h, uint32_t(i));
      w.tag(tag); w.i(found); w.i(int64_t(h >> 1));
    };
    auto fresh = [&]() { Array<int> d(c.n, -1); for (int i = 0; i < c.n; i += 11) d[i] = i; return d; };
    w.tag("range"); w.v(range);
    { Array<int> d(c.n, -1); int f = kdtree::calc_duplicates(t, range, d.as_mutable_span()); dups("new", f, d); }
    { Array<int> d = fresh(); Array<int> o(c.n); for (int i = 0; i < c.n; i++) o[i] = i;
      int f = kdtree::calc_duplicates(t, range, o.as_span(), d.as_mutable_span()); dups("ordered", f, d); }
    auto *old = kdtree_new<float3>(c.n);
    for (int i = 0; i < c.n; i++) kdtree_insert(old, i, p[i]);
    kdtree_balance(old);
    { Array<int> d(c.n, -1); int f = kdtree_calc_duplicates_fast(old, range, true, d.data()); dups("fast_index", f, d); }
    { Array<int> d = fresh(); int f = kdtree_calc_duplicates_fast(old, range, false, d.data()); dups("fast", f, d); }
    auto choose = [](const int *cluster, int n) { int b = 0; for (int i = 1; i < n; i++) if (cluster[i] < cluster[b]) b = i; return b; };
    { Array<int> d(c.n, -1); int f = kdtree_calc_duplicates_cb(old, range, d.data(), false, choose); dups("cb", f, d); }
    { Array<int> d = fresh(); int f = kdtree_calc_duplicates_cb(old, range, d.data(), true, choose); dups("cb_self", f, d); }
    kdtree_free(old);
  }
  w.tag("end");
}
