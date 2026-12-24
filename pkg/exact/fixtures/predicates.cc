// SPDX-License-Identifier: GPL-3.0-or-later
//
// Writes predicates.bin: points and the signs that Blender 5.3.1's own predicates give for them.
// Python cannot reach these functions, so this links Blender's source file directly:
//
//   S=~/blender-src/source/blender/blenlib
//   g++ -std=c++20 -O2 -ffp-contract=off -DWITH_GMP -I$S -I$S/../../../intern/guardedalloc \
//       -I$S/../../../intern/profile -I$S/../../../extern/fmtlib/include \
//       predicates.cc $S/intern/math_boolean.cc -lgmpxx -lgmp -o /tmp/predicates && /tmp/predicates predicates.bin
//
// Each record: u8 kind (0 orient2d, 1 orient3d, 2 incircle, 3 insphere), i8 sign, i8 sign from GMP
// rationals (9 when Blender has none), i8 sign from the fast version, then the coordinates as f64.
#include <cstdio>
#include <cstdint>
#include <cmath>
#include <vector>
#include <random>
#include "BLI_math_boolean.hh"

using namespace blender;
static std::mt19937_64 rng(5);
static double u() { return std::uniform_real_distribution<double>(-1, 1)(rng); }
static int pick(int n) { return int(rng() % n); }

/* A coordinate: plain, on a coarse grid, single precision, or with an odd exponent. */
static double coord(int mode)
{
  switch (mode) {
    case 0: return u();
    case 1: return double(pick(9) - 4) / 2;
    case 2: return double(float(u()));
    case 3: return double(float(u())) * std::ldexp(1.0, pick(20) - 10);
    default: return 0.5 + double(pick(16)) * std::ldexp(1.0, -53);
  }
}

static double nudge(double x)
{
  int k = pick(5) - 2;
  for (; k > 0; --k) x = std::nextafter(x, 1e9);
  for (; k < 0; ++k) x = std::nextafter(x, -1e9);
  return x;
}

int main(int, char **argv)
{
  FILE *f = fopen(argv[1], "wb");
  int counts[4][3] = {};
  for (int i = 0; i < 2400; i++) {
    const int kind = i % 4;
    const int dim = (kind == 0 || kind == 2) ? 2 : 3;
    const int n = kind == 0 ? 3 : kind == 3 ? 5 : 4;
    const int mode = pick(5);
    double p[5][3] = {};
    for (int a = 0; a < n; a++) for (int k = 0; k < dim; k++) p[a][k] = coord(mode);
    /* Often put the last point almost on the line, plane, circle or sphere of the others. */
    if (pick(4)) {
      if (kind == 0) {
        double t = u() * 2;
        for (int k = 0; k < 2; k++) p[2][k] = nudge(p[0][k] + t * (p[1][k] - p[0][k]));
      }
      else if (kind == 1) {
        double s = u(), t = u();
        for (int k = 0; k < 3; k++) p[3][k] = nudge(p[0][k] + s * (p[1][k] - p[0][k]) + t * (p[2][k] - p[0][k]));
      }
      else {
        double c[3] = {coord(mode), coord(mode), coord(mode)}, r = mode == 1 ? 1.0 : std::fabs(u()) + 0.1;
        for (int a = 0; a < n; a++) {
          if (mode == 1) {
            /* Corners of a cube: exactly on the sphere. */
            for (int k = 0; k < dim; k++) p[a][k] = c[k] + (pick(2) ? r : -r);
            if (pick(6) == 0) p[a][0] = nudge(p[a][0]);
            continue;
          }
          double x = u(), y = u(), z = dim == 3 ? u() : 0, l = std::sqrt(x * x + y * y + z * z);
          double q[3] = {x / l, y / l, z / l};
          for (int k = 0; k < dim; k++) p[a][k] = nudge(c[k] + r * q[k]);
        }
      }
    }
    double2 a2[4];
    double3 a3[5];
    for (int a = 0; a < n && a < 4; a++) a2[a] = double2(p[a][0], p[a][1]);
    for (int a = 0; a < n; a++) a3[a] = double3(p[a][0], p[a][1], p[a][2]);
    auto q2 = [&](int a) { return mpq2(p[a][0], p[a][1]); };
    auto q3 = [&](int a) { return mpq3(p[a][0], p[a][1], p[a][2]); };
    int s = 0, e = 9, w = 0;
    switch (kind) {
      case 0: s = orient2d(a2[0], a2[1], a2[2]); e = orient2d(q2(0), q2(1), q2(2)); w = orient2d_fast(a2[0], a2[1], a2[2]); break;
      case 1: s = orient3d(a3[0], a3[1], a3[2], a3[3]); e = orient3d(q3(0), q3(1), q3(2), q3(3)); w = orient3d_fast(a3[0], a3[1], a3[2], a3[3]); break;
      case 2: s = incircle(a2[0], a2[1], a2[2], a2[3]); e = incircle(q2(0), q2(1), q2(2), q2(3)); w = incircle_fast(a2[0], a2[1], a2[2], a2[3]); break;
      case 3: s = insphere(a3[0], a3[1], a3[2], a3[3], a3[4]); w = insphere_fast(a3[0], a3[1], a3[2], a3[3], a3[4]); break;
    }
    counts[kind][s + 1]++;
    int8_t head[4] = {int8_t(kind), int8_t(s), int8_t(e), int8_t(w)};
    fwrite(head, 1, 4, f);
    for (int a = 0; a < n; a++) fwrite(p[a], 8, dim, f);
  }
  fclose(f);
  for (auto &c : counts) printf("- %d  0 %d  + %d\n", c[0], c[1], c[2]);
}
