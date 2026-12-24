// SPDX-License-Identifier: GPL-3.0-or-later
// BLI_scanfill_calc_ex with every flag its callers use, and BLI_scanfill_calc_self_isect, on
// outlines with holes, outlines that cross, loose ends, repeated points and nets of edges.
#include "fix.hh"
#include <array>
#include <cmath>
#include <map>
#include <vector>
#include "BLI_scanfill.hh"
#include "BLI_listbase.hh"
using namespace blender;

struct Shape {
  std::vector<std::array<float, 3>> co;
  std::vector<std::array<int, 2>> edges;
  std::vector<int> sizes; /* of the outlines, when there is nothing else */
};

static void ring(Rng &r, Shape &s, int n, float x, float y, float size, int kind)
{
  int base = int(s.co.size());
  float turn = r.range(0, 6.28f);
  for (int i = 0; i < n; i++) {
    float a = turn + 6.2831853f * i / n, k = kind == 1 ? r.range(0.3f, 1.0f) : 1.0f;
    std::array<float, 3> p = {x + std::cos(a) * k * size, y + std::sin(a) * k * size, 0.0f};
    if (kind == 2) p = {x + float(r.below(5)), y + float(r.below(5)), 0.0f};
    if (kind == 3 && i > 0 && r.below(3) == 0) p = s.co.back();
    if (kind == 4) p[2] = 0.3f * p[0] + 0.1f * p[1] + r.range(-0.05f, 0.05f);
    if (kind == 5 && r.below(8) == 0) p[r.below(2)] = NAN;
    s.co.push_back(p);
    s.edges.push_back({base + i, base + (i + 1) % n});
  }
  s.sizes.push_back(n);
}

static Shape make(Rng &r, int c)
{
  Shape s;
  int kind = c % 6;
  if (c % 4 == 3) {
    /* A net: a grid with edges taken away, and ends that nearly touch. */
    int w = 3 + r.below(3);
    for (int i = 0; i < w * w; i++) s.co.push_back({float(i % w) + r.range(-0.2f, 0.2f), float(i / w) + r.range(-0.2f, 0.2f), 0.0f});
    for (int i = 0; i < w * w; i++) {
      if (i % w + 1 < w && r.below(6)) s.edges.push_back({i, i + 1});
      if (i + w < w * w && r.below(6)) s.edges.push_back({i + w, i});
    }
    for (int k = 0; k < 3; k++) {
      auto e = s.edges[size_t(r.below(int(s.edges.size())))];
      auto a = s.co[size_t(e[0])], b = s.co[size_t(e[1])];
      float t = k == 0 ? 0.0f : r.range(0.1f, 0.9f);
      int n = int(s.co.size());
      s.co.push_back({a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0.0f});
      s.co.push_back({a[0] + r.range(-1, 1), a[1] + r.range(-1, 1), 0.0f});
      s.edges.push_back({n, n + 1});
    }
    return s;
  }
  int lines = 1 + r.below(4);
  for (int l = 0; l < lines; l++) {
    bool hole = l > 0 && r.below(3);
    ring(r, s, 3 + r.below(12), hole ? 0.1f * l : 4.0f * l, 0.0f, hole ? 0.9f / l : r.range(1.0f, 2.5f), kind);
  }
  return s;
}

int main(int, char **argv)
{
  Fixture out(argv[1], "Points, edges, flags, triangles; the order of the points after; what crossing edges become", "tri_scanfill.cc");
  Rng r{77};
  for (int c = 0; c < 200; c++) {
    Shape s = make(r, c);
    bool lines = !s.sizes.empty();
    int flag;
    bool numbered = false;
    if (!lines) flag = BLI_SCANFILL_CALC_HOLES | BLI_SCANFILL_CALC_POLYS | BLI_SCANFILL_CALC_LOOSE;
    else {
      const int all[4] = {BLI_SCANFILL_CALC_REMOVE_DOUBLES | BLI_SCANFILL_CALC_POLYS | BLI_SCANFILL_CALC_HOLES,
        BLI_SCANFILL_CALC_POLYS | BLI_SCANFILL_CALC_HOLES, BLI_SCANFILL_CALC_HOLES,
        BLI_SCANFILL_CALC_HOLES | BLI_SCANFILL_CALC_POLYS | BLI_SCANFILL_CALC_LOOSE};
      flag = all[r.below(4)];
      numbered = r.below(2);
      if (s.sizes.size() == 1 && r.below(3) == 0) flag = 0;
    }
    bool normal = r.below(2), isect = numbered && c % 6 != 5 && r.below(2);
    ScanFillContext sf;
    BLI_scanfill_begin(&sf);
    std::vector<ScanFillVert *> v;
    std::map<ScanFillVert *, int> index;
    size_t at = 0;
    for (int line = 0, left = 0; at < s.co.size(); at++, left--) {
      if (numbered && left == 0) { left = s.sizes[size_t(line++)]; sf.poly_nr++; }
      v.push_back(BLI_scanfill_vert_add(&sf, s.co[at].data()));
    }
    if (numbered) sf.poly_nr = SF_POLY_UNSET;
    at = 0;
    for (int line = 0, left = 0; at < s.edges.size(); at++, left--) {
      if (numbered && left == 0) { left = s.sizes[size_t(line++)]; sf.poly_nr++; }
      BLI_scanfill_edge_add(&sf, v[size_t(s.edges[at][0])], v[size_t(s.edges[at][1])]);
    }
    out.tag("fill"); out.i(s.co.size()); for (auto &p : s.co) out.vn(p.data(), 3);
    out.i(s.edges.size() * 2); for (auto &e : s.edges) { out.i(e[0]); out.i(e[1]); }
    out.i(numbered ? s.sizes.size() : 0); if (numbered) for (int x : s.sizes) out.i(x);
    out.i(flag); out.i(normal); out.i(isect);
    ListBaseT<ScanFillVert> remv = {nullptr, nullptr};
    ListBaseT<ScanFillEdge> reme = {nullptr, nullptr};
    for (size_t i = 0; i < v.size(); i++) index[v[i]] = int(i);
    if (isect) {
      bool changed = BLI_scanfill_calc_self_isect(&sf, &remv, &reme);
      out.i(changed);
      out.i(int(sf.fillvertbase.count()));
      for (ScanFillVert &x : sf.fillvertbase) out.vn(x.co, 3);
      out.i(int(sf.filledgebase.count()));
      for (ScanFillEdge &e : sf.filledgebase) { out.vn(e.v1->co, 2); out.vn(e.v2->co, 2); }
      out.i(int(remv.count())); for (ScanFillVert &x : remv) out.vn(x.co, 3);
      out.i(int(reme.count())); for (ScanFillEdge &e : reme) { out.vn(e.v1->co, 2); out.vn(e.v2->co, 2); }
      if (changed) flag |= BLI_SCANFILL_CALC_POLYS;
    }
    const float no[3] = {r.range(-0.2f, 0.2f), 0.1f, r.below(2) ? 1.0f : -2.0f};
    if (normal) out.vn(no, 3);
    uint n = BLI_scanfill_calc_ex(&sf, flag, normal ? no : nullptr);
    out.i(n);
    if (isect) { for (ScanFillFace &f : sf.fillfacebase) { out.vn(f.v1->co, 2); out.vn(f.v2->co, 2); out.vn(f.v3->co, 2); } }
    else {
      for (ScanFillFace &f : sf.fillfacebase) { out.i(index[f.v1]); out.i(index[f.v2]); out.i(index[f.v3]); }
      out.i(int(sf.fillvertbase.count())); for (ScanFillVert &x : sf.fillvertbase) out.i(index[&x]);
    }
    BLI_scanfill_end(&sf);
  }
}
