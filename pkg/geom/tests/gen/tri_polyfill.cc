// SPDX-License-Identifier: GPL-3.0-or-later
// BLI_polyfill_calc and BLI_polyfill_beautify on random, concave, crossing, flat and repeated
// corners, with every coords_sign, and the two measures that beautify uses.
#include "fix.hh"
#include <array>
#include <cmath>
#include <vector>
#include "BLI_heap.hh"
#include "BLI_memarena.hh"
#include "BLI_polyfill_2d.hh"
#include "BLI_polyfill_2d_beautify.hh"
using namespace blender;
using P = std::vector<std::array<float, 2>>;
static P make(Rng &r, int kind, int n)
{
  P p(n);
  for (int i = 0; i < n; i++) {
    /* Clockwise, as a coords_sign of 1 says. */
    float a = -6.2831853f * i / n, k = 1.0f;
    switch (kind) {
      case 0: k = 1.0f; break;                               /* convex */
      case 1: k = r.range(0.2f, 1.0f); break;                /* star */
      case 2: k = (i & 1) ? 0.35f : 1.0f; break;             /* regular star, many ties */
      case 3: p[i] = {r.range(-1, 1), r.range(-1, 1)}; continue; /* crosses itself */
      case 4: p[i] = {float(r.below(4)), float(r.below(4))}; continue; /* repeated and collinear */
      case 5: p[i] = {float(i), 0.0f}; continue;             /* no area */
      case 6: p[i] = {1.0f, 2.0f}; continue;                 /* one point */
      case 7: k = r.range(0.2f, 1.0f); break;                /* star with NaN and infinity */
      case 8: k = 1000.0f * r.range(0.9f, 1.0f); break;      /* large */
      case 9: k = 1e-7f * r.range(0.5f, 1.0f); break;        /* tiny */
    }
    p[i] = {std::cos(a) * k, std::sin(a) * k};
    if (kind == 7 && r.below(6) == 0) p[i][r.below(2)] = r.below(3) ? NAN : INFINITY;
  }
  return p;
}
int main(int, char **argv)
{
  Fixture out(argv[1], "Polygons, coords_sign, triangles, beautified triangles", "tri_polyfill.cc");
  Rng r{21};
  MemArena *arena = BLI_memarena_new(BLI_POLYFILL_ARENA_SIZE, "x");
  Heap *heap = BLI_heap_new_ex(64);
  for (int c = 0; c < 360; c++) {
    int kind = c % 10, n = c < 260 ? 3 + r.below(16) : c < 352 ? 10 + r.below(50) : 300;
    if (kind == 5 || kind == 6) n = 3 + r.below(9);
    P p = make(r, kind, n);
    int sign = c % 3 == 0 ? 0 : c % 3 == 1 ? 1 : -1;
    std::vector<std::array<uint, 3>> t(n - 2);
    out.tag("poly"); out.i(sign); out.i(n);
    for (auto &q : p) out.vn(q.data(), 2);
    auto *co = reinterpret_cast<const float(*)[2]>(p.data());
    auto *tri = reinterpret_cast<uint(*)[3]>(t.data());
    BLI_polyfill_calc(co, n, sign, tri);
    for (auto &q : t) for (uint x : q) out.i(x);
    BLI_polyfill_beautify(co, n, tri, arena, heap);
    BLI_memarena_clear(arena);
    out.tag("nice");
    for (auto &q : t) for (uint x : q) out.i(x);
  }
  for (int c = 0; c < 300; c++) {
    float v[4][3];
    int kind = c % 6;
    for (int i = 0; i < 4; i++) for (int k = 0; k < 3; k++)
      v[i][k] = kind == 0 ? r.range(-1, 1) : kind == 1 ? float(r.below(3)) : kind == 2 ? (k == 2 ? 0.0f : r.range(-1, 1)) :
        kind == 3 ? (((i + 1) >> 1 & 1) == (k == 0) ? 1.0f : 0.0f) + r.range(-0.3f, 0.3f) : kind == 4 ? (k == 0 ? float(i) : 0.0f) : float(r.below(2)) * 1e-5f;
    bool lock = r.below(2);
    float area = -1.0f;
    out.tag("quad"); for (auto &q : v) out.vn(q, 3);
    out.i(lock);
    out.v(BLI_polyfill_edge_calc_rotate_beauty__area(v[0], v[1], v[2], v[3], lock));
    out.v(BLI_polyfill_beautify_quad_rotate_calc_ex(v[0], v[1], v[2], v[3], lock, &area));
    out.v(area);
  }
}
