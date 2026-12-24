// SPDX-License-Identifier: GPL-3.0-or-later
// Runs functions of Blender on inputs that pkg/geom/prim/harness_tests.blood makes again from the
// same seed, so a fixture holds results only: the first cases in full, and a hash for each block
// of many more. Keep `Gen` the same as there.
#pragma once
#include "fix.hh"

#include <cmath>
#include <vector>

#include "BLI_lasso_2d.hh"
#include "BLI_math_geom.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_math_rotation_c.hh"

using namespace blender;

struct V2 { float x, y; operator const float *() const { return &x; } operator float *() { return &x; } };
struct V3 { float x, y, z; operator const float *() const { return &x; } operator float *() { return &x; } };
struct V4 { float x, y, z, w; operator const float *() const { return &x; } operator float *() { return &x; } };
struct D2 { double x, y; operator const double *() const { return &x; } operator double *() { return &x; } };
struct M4 { float m[4][4]; };

struct Gen {
  Rng r;
  int mode;
  bool tame;  // no huge, infinite or NaN numbers: for functions that read unset memory with them
  float f()
  {
    static const float special[12] = {0.0f, -0.0f, 1.0f, -1.0f, 0.5f, 1e-20f, -1e-20f, 1e20f, -1e20f, INFINITY, -INFINITY, NAN};
    switch (mode) {
      case 0: case 1: case 2: return r.range(-1.0f, 1.0f);
      case 3: return float(r.below(5) - 2);
      case 4: return r.range(-1000.0f, 1000.0f);
      case 5: return r.range(-1e-4f, 1e-4f);
      case 6: return float(r.below(5) - 2) * 0.5f;
      default: if (r.below(4) == 0) return special[r.below(tame ? 5 : 12)]; return r.range(-1.0f, 1.0f);
    }
  }
  V2 v2() { V2 a; a.x = f(); a.y = f(); return a; }
  V3 v3() { V3 a; a.x = f(); a.y = f(); a.z = f(); return a; }
  V4 v4() { V4 a; a.x = f(); a.y = f(); a.z = f(); a.w = f(); return a; }
  D2 d2() { D2 a; a.x = f(); a.y = f(); return a; }
  // Unit length, or zero.
  V2 n2() { V2 a = v2(); normalize_v2(a); return a; }
  V3 n3() { V3 a = v3(); normalize_v3(a); return a; }
  float unit() { return r.unit(); }
  float range(float a, float b) { return r.range(a, b); }
  int below(int n) { return r.below(n); }
  M4 m4() { M4 m; for (auto &c : m.m) for (float &x : c) x = f(); return m; }
  // A perspective or orthographic matrix, times a random affine one.
  M4 proj()
  {
    float p[4][4] = {{0}};
    float w = r.range(0.2f, 2.0f), h = r.range(0.2f, 2.0f), n = 0.1f, fa = 100.0f;
    if (r.below(2)) { p[0][0] = 1.0f / w; p[1][1] = 1.0f / h; p[2][2] = -(fa + n) / (fa - n); p[2][3] = -1.0f; p[3][2] = -2.0f * n * fa / (fa - n); }
    else { p[0][0] = 1.0f / w; p[1][1] = 1.0f / h; p[2][2] = -2.0f / (fa - n); p[3][2] = -(fa + n) / (fa - n); p[3][3] = 1.0f; }
    float a[4][4];
    for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) a[i][j] = j == 3 ? (i == 3 ? 1.0f : 0.0f) : r.range(-1.0f, 1.0f);
    a[3][2] -= 4.0f;
    M4 m;
    for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) m.m[i][j] = p[0][j] * a[i][0] + p[1][j] * a[i][1] + p[2][j] * a[i][2] + p[3][j] * a[i][3];
    return m;
  }
};

struct Out {
  std::vector<uint32_t> v;
  uint64_t hash = 0;
  void u(uint32_t x) { v.push_back(x); hash = (hash ^ x) * 0x100000001b3ull; }
  void f(float x) { uint32_t b; memcpy(&b, &x, 4); u(x != x ? 0x7fc00000u : b); }
  void d(double x) { uint64_t b; memcpy(&b, &x, 8); if (x != x) b = 0x7ff8000000000000ull; u(uint32_t(b >> 32)); u(uint32_t(b)); }
  void i(int x) { u(uint32_t(x)); }
  void fn(const float *x, int n) { for (int k = 0; k < n; k++) f(x[k]); }
  void v2(const float *x) { fn(x, 2); }
  void v3(const float *x) { fn(x, 3); }
  void v4(const float *x) { fn(x, 4); }
};

using Fn = void (*)(Gen &, Out &);

struct Suite {
  Fixture fx;
  uint64_t seed;
  Suite(const char *path, const char *note, uint64_t seed) : fx(path, note, "prim_geom.cc"), seed(seed) {}
  void cases(const char *name, Fn fn, bool tame, int n, int blocks, int size)
  {
    fx.tag(name);
    Gen g{{seed++}, 0, tame};
    for (int k = 0; k < n; k++) {
      Out o; g.mode = g.r.below(8); fn(g, o);
      fx.i(int(o.v.size()));
      for (uint32_t x : o.v) fprintf(fx.f, " %08x", x);
    }
    for (int b = 0; b < blocks; b++) {
      Out o;
      for (int k = 0; k < size; k++) { o.v.clear(); g.mode = g.r.below(8); fn(g, o); }
      fprintf(fx.f, " %016llx", (unsigned long long)o.hash);
    }
  }
  // Compared bit for bit.
  void exact(const char *name, Fn fn) { cases(name, fn, false, 24, 32, 512); }
  void tame(const char *name, Fn fn) { cases(name, fn, true, 24, 32, 512); }
  // Compared with a tolerance: no hashes.
  void loose(const char *name, Fn fn) { cases(name, fn, true, 200, 0, 0); }
};
