// SPDX-License-Identifier: GPL-3.0-or-later
// Fixtures for solve/small_matrix.blood, math_solvers.blood, filter.blood, linear_solver.blood.
// From pkg/geom: bash tests/gen/solve_oracle.sh tests/gen/solve_small.cc -o /tmp/s && /tmp/s
#include "fix.hh"
#include "BLI_math_filter.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_solvers.hh"
#include "eigen_capi.h"
#include <array>
#include <vector>
using namespace blender;

static float pick(Rng &r, int kind) {
  switch (kind) {
    case 0: return r.range(-1, 1);
    case 1: return r.range(-1000, 1000);
    case 2: return r.range(-1e-6f, 1e-6f);
    case 3: return float(r.below(3) - 1);
    case 4: return r.below(3) ? 0.0f : r.range(-2, 2);
    default: return r.range(-1, 1) * (r.below(2) ? 1e12f : 1e-12f);
  }
}

static void newton_delta(void *, const float x[3], float d[3]) {
  d[0] = x[0] * x[0] + x[1] - 3.0f; d[1] = x[1] * x[1] - x[2]; d[2] = x[2] * x[0] - 2.0f;
}
static void newton_jacobian(void *, const float x[3], float j[3][3]) {
  j[0][0] = 2.0f * x[0]; j[1][0] = 1.0f; j[2][0] = 0.0f;
  j[0][1] = 0.0f; j[1][1] = 2.0f * x[1]; j[2][1] = -1.0f;
  j[0][2] = x[2]; j[1][2] = 0.0f; j[2][2] = x[0];
}
static bool newton_fix(void *, const float x[3], float step[3], float next[3]) {
  for (int i = 0; i < 3; i++) if (next[i] > 4.0f) { next[i] = 4.0f; step[i] = x[i] - 4.0f; }
  return next[0] > -4.0f;
}

int main() {
  Rng r{1};
  {
    Fixture f("tests/data/solve_small.txt", "eigen m values vectors; svd m U S V; inverse m result; newton x result", "solve_small.cc");
    for (int i = 0; i < 360; i++) {
      float m[3][3], val[3], vec[3][3];
      for (int a = 0; a < 3; a++) for (int b = a; b < 3; b++) m[a][b] = m[b][a] = pick(r, i % 6);
      if (i % 50 == 6) for (auto &c : m) for (float &x : c) x = 0;
      f.tag("eigen"); f.vn(m[0], 9);
      bool ok = BLI_eigen_solve_selfadjoint_m3(m, val, vec);
      f.i(ok); if (ok) { f.vn(val, 3); f.vn(vec[0], 9); }
    }
    for (int i = 0; i < 360; i++) {
      float m[3][3], u[3][3], s[3], v[3][3];
      for (auto &c : m) for (float &x : c) x = pick(r, i % 6);
      if (i % 7 == 5) for (int k = 0; k < 3; k++) m[2][k] = m[0][k] * 2.0f;
      if (i % 50 == 6) for (auto &c : m) for (float &x : c) x = 0;
      BLI_svd_m3(m, u, s, v);
      f.tag("svd"); f.vn(m[0], 9); f.vn(u[0], 9); f.vn(s, 3); f.vn(v[0], 9);
    }
    for (int i = 0; i < 360; i++) {
      float m[4][4], v[4][4];
      for (auto &c : m) for (float &x : c) x = pick(r, i % 6);
      if (i % 7 == 5) for (int k = 0; k < 4; k++) m[2][k] = m[0][k] * 2.0f;
      if (i % 5 == 0) { m[0][3] = m[1][3] = m[2][3] = 0; m[3][3] = 1; }
      bool ok = invert_m4_m4(v, m);
      f.tag("inverse"); f.vn(m[0], 16); f.i(ok); f.vn(v[0], 16);
    }
    for (int i = 0; i < 200; i++) {
      float x[3], res[3] = {0, 0, 0};
      for (float &a : x) a = i % 9 == 8 ? 0.0f : r.range(-3, 3);
      bool fix = i % 2;
      int iters = i % 5 == 0 ? 3 : 20;
      float eps = i % 3 ? 1e-4f : 1e-6f;
      bool ok = BLI_newton3d_solve(newton_delta, newton_jacobian, fix ? newton_fix : nullptr, nullptr, eps, iters, false, x, res);
      f.tag("newton"); f.vn(x, 3); f.i(fix); f.i(iters); f.v(eps); f.i(ok); f.vn(res, 3);
    }
  }
  {
    Fixture f("tests/data/solve_tridiagonal.txt", "system n a b c d, ok x of the plain and of the cyclic solve; filter x and the seven kernels", "solve_small.cc");
    for (int i = 0; i < 240; i++) {
      int n = 1 + r.below(i % 10 == 0 ? 40 : 7);
      std::vector<float> a(n), b(n), c(n), d(n), x(n), y(n);
      for (int k = 0; k < n; k++) {
        a[k] = pick(r, i % 5 == 4 ? 3 : 0); c[k] = pick(r, i % 5 == 4 ? 3 : 0); d[k] = r.range(-5, 5);
        b[k] = i % 5 == 4 ? float(r.below(3)) : r.range(1.5f, 4);
      }
      if (i % 4 == 0) a[0] = c[n - 1] = 0;
      bool p = BLI_tridiagonal_solve(a.data(), b.data(), c.data(), d.data(), x.data(), n);
      bool q = BLI_tridiagonal_solve_cyclic(a.data(), b.data(), c.data(), d.data(), y.data(), n);
      f.tag("system"); f.i(n); f.vn(a.data(), n); f.vn(b.data(), n); f.vn(c.data(), n); f.vn(d.data(), n);
      f.i(p); if (p) f.vn(x.data(), n);
      f.i(q); if (q) f.vn(y.data(), n);
    }
    for (int i = 0; i <= 200; i++) {
      float x = (i - 100) * 0.0125f;
      f.tag("filter"); f.v(x);
      for (int k = 0; k < 7; k++) f.v(math::filter_kernel_value(math::FilterKernel(k), x));
    }
  }
  {
    Fixture f("tests/data/solve_linear.txt", "solver rows variables sides lsq, locked, values, entries, then two rounds (one when it fails) of right-hand sides: ok values", "solve_small.cc");
    for (int i = 0; i < 90; i++) {
      bool lsq = i % 2;
      int n = 1 + r.below(12), rows = lsq ? n + r.below(6) : n, sides = 1 + r.below(4);
      LinearSolver *s = lsq ? EIG_linear_least_squares_solver_new(rows, n, sides) : EIG_linear_solver_new(0, n, sides);
      f.tag("solver"); f.i(rows); f.i(n); f.i(sides); f.i(lsq);
      for (int k = 0; k < n; k++) {
        bool lock = i % 3 == 0 && r.below(3) == 0;
        f.i(lock); if (lock) EIG_linear_solver_variable_lock(s, k);
        for (int j = 0; j < sides; j++) { float x = r.range(-1, 1); f.v(x); EIG_linear_solver_variable_set(s, j, k, x); }
      }
      // Every ninth system has an empty column: singular.
      std::vector<std::array<float, 3>> e;
      for (int k = 0; k < rows; k++) {
        if (!(i % 9 == 8 && k % n == 0)) e.push_back({float(k), float(k % n), 4.0f});
        for (int j = 0; j < 2; j++) { int c = r.below(n); if (!(i % 9 == 8 && c == 0)) e.push_back({float(k), float(c), r.range(-1, 1)}); }
      }
      f.i(e.size());
      for (auto &x : e) { f.i(int(x[0])); f.i(int(x[1])); f.v(x[2]); EIG_linear_solver_matrix_add(s, int(x[0]), int(x[1]), x[2]); }
      for (int round = 0; round < 2; round++) {
        for (int j = 0; j < sides; j++) for (int k = 0; k < rows; k++) { float x = r.range(-3, 3); f.v(x); EIG_linear_solver_right_hand_side_add(s, j, k, x); }
        bool ok = EIG_linear_solver_solve(s);
        f.i(ok);
        for (int j = 0; j < sides; j++) for (int k = 0; k < n; k++) f.d(EIG_linear_solver_variable_get(s, j, k));
        // Blender reads a factorisation that does not exist when it solves again after a failure.
        if (!ok) break;
      }
      EIG_linear_solver_delete(s);
    }
  }
}
