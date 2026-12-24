// SPDX-License-Identifier: GPL-3.0-or-later
// Reads data/hull_2d.txt, which hull_2d.py wrote with the Blender binary, checks that this source
// build finds the same hulls, and writes data/hull_2d_sincos.txt: the exact sine and cosine that
// Python only gives as an angle. It adds hulls whose sort falls back to the heap sort.
//   build_oracle.sh hull_2d.cc -o /tmp/hull_2d && /tmp/hull_2d ../data
#include <algorithm>
#include <vector>

#include "BLI_convexhull_2d.hh"
#include "BLI_math_vector_types.hh"
#include "fix.hh"

using namespace blender;

struct Tokens {
  FILE *f;
  bool word(char *w) { while (fscanf(f, "%99s", w) == 1) { if (w[0] == '#') { while (fgetc(f) != '\n') {} continue; } return true; } return false; }
  int i() { char w[100]; word(w); return atoi(w); }
  float v() { char w[100]; word(w); uint32_t b = strtoul(w, nullptr, 16); float x; memcpy(&x, &b, 4); return x; }
};

// "A Killer Adversary for Quicksort", M. D. McIlroy: values that make this std::sort quadratic.
static std::vector<int> killer(int n)
{
  std::vector<int> val(n, n), at(n);
  int solid = 0, candidate = 0;
  for (int i = 0; i < n; i++) at[i] = i;
  std::sort(at.begin(), at.end(), [&](int x, int y) {
    if (val[x] == n && val[y] == n) { if (x == candidate) val[x] = solid++; else val[y] = solid++; }
    if (val[x] == n) candidate = x; else if (val[y] == n) candidate = y;
    return val[x] < val[y];
  });
  return val;
}

int main(int, char **argv)
{
  std::string dir = argv[1];
  Tokens t{fopen((dir + "/hull_2d.txt").c_str(), "r")};
  Fixture f((dir + "/hull_2d_sincos.txt").c_str(), "Sine and cosine for the cases of hull_2d.txt, and hulls of points in a bad order", "hull_2d.cc");
  char w[100];
  int cases = 0, differ = 0;
  while (t.word(w)) {
    std::vector<float2> ps(t.i());
    for (float2 &p : ps) { p.x = t.v(); p.y = t.v(); }
    std::vector<int> hull(t.i());
    for (int &i : hull) i = t.i();
    float angle = t.v();
    std::vector<int> got(2 * ps.size() + 4);
    got.resize(BLI_convexhull_2d(ps, got.data()));
    cases++;
    differ += got != hull || BLI_convexhull_aabb_fit_points_2d(ps) != angle;
    f.tag("fit");
    f.vn(BLI_convexhull_aabb_fit_points_2d_as_sincos(ps), 2);
  }
  printf("%d cases, %d differ from the binary\n", cases, differ);
  Rng r{5};
  auto hull = [&](const std::vector<float2> &ps) {
    f.tag("hull");
    f.i(ps.size());
    for (float2 p : ps) f.vn(p, 2);
    std::vector<int> got(2 * ps.size() + 4);
    got.resize(BLI_convexhull_2d(ps, got.data()));
    f.i(got.size());
    for (int i : got) f.i(i);
    f.vn(BLI_convexhull_aabb_fit_points_2d_as_sincos(ps), 2);
  };
  for (int n : {40, 200, 700}) {
    std::vector<int> y = killer(n);
    std::vector<float2> ps;
    for (int i = 0; i < n; i++) {
      float a = y[i] / 6 * 1.0f;
      ps.push_back(float2(a * a * 0.01f * (y[i] & 1 ? 1 : -1), a));
    }
    hull(ps);
  }
  // Products that are denormal: the binary flushes those to zero, this build keeps them.
  for (float s : {1e-22f, 1e-20f, 1e-19f}) {
    for (int n : {5, 30}) {
      std::vector<float2> ps;
      for (int i = 0; i < n; i++) ps.push_back(float2(r.range(-s, s), r.range(-s, s)));
      hull(ps);
    }
  }
}
