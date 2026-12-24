// SPDX-License-Identifier: GPL-3.0-or-later
// build_oracle.sh hull_3d.cc -o p && ./p pkg/geom/tests/data/hull_3d.txt; ./p time
#include "LinearMath/btConvexHullComputer.h"
#include "fix.hh"
#include <chrono>
#include <cmath>
#include <vector>

static std::vector<float> points(uint64_t seed, int kind, int n)
{
  Rng r{seed};
  std::vector<float> p;
  for (int i = 0; i < n; i++) {
    float x = r.range(-1, 1), y = r.range(-1, 1), z = r.range(-1, 1);
    int a = r.below(4), b = r.below(4), c = r.below(4);
    if (kind == 1) { float l = 1.0f / sqrtf(x * x + y * y + z * z); x *= l; y *= l; z *= l; }          // a ball
    if (kind == 2) { x = a; y = b; z = c; }                                                            // a lattice
    if (kind == 3) { z = 0.5f; }                                                                       // a plane
    if (kind == 4) { y = x; z = x; }                                                                   // a line
    if (kind == 5) { x = y = z = 0.25f; }                                                              // one place
    if (kind == 6) { x *= 1e-20f; y *= 1e-20f; z *= 1e-20f; }
    if (kind == 7) { x *= 1e15f; y *= 1e15f; z *= 1e15f; }
    if (kind == 8) { y *= 1e-3f; z *= 1e-6f; }                                                         // a needle
    if (kind == 9) { z = x + y; }                                                                      // a slanted plane
    if (kind == 10) { x *= 1e-37f; y *= 1e-37f; z *= 1e-37f; }                                         // no scale at all
    if (kind == 11) { x = a; y = b; z = 0; }                                                           // a flat lattice
    p.push_back(x); p.push_back(y); p.push_back(z);
  }
  return p;
}

int main(int, char **argv)
{
  if (std::string(argv[1]) == "time") {
    for (int kind : {0, 1}) for (int n : {100000, 1000000}) {
      auto p = points(5, kind, n);
      double best = 1e9; size_t faces = 0;
      for (int k = 0; k < 5; k++) {
        auto t = std::chrono::steady_clock::now();
        btConvexHullComputer h; h.compute(p.data(), 12, n, 0, 0); faces = h.faces.size();
        best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count());
      }
      printf("kind %d, %d points: %.1f ms, %zu faces\n", kind, n, best * 1e3, faces);
    }
    return 0;
  }
  Fixture w(argv[1], "btConvexHullComputer: vertices, edges and faces in order, as hashes", "hull_3d.cc");
  Rng r{77};
  for (int kind = 0; kind < 12; kind++) for (int n : {1, 2, 3, 4, 5, 8, 20, 100, 1000, 20000}) for (int k = 0; k < (n < 100 ? 6 : n < 1000 ? 3 : 1); k++) {
    uint64_t seed = r.next() >> 1;
    auto p = points(seed, kind, n);
    btConvexHullComputer h; h.compute(p.data(), 12, n, 0, 0);
    uint64_t a = MIX, b = MIX, c = MIX;
    for (int i = 0; i < h.vertices.size(); i++) a = mix(a, h.original_vertex_index[i]);
    for (int i = 0; i < h.edges.size(); i++) { b = mix(b, h.edges[i].getTargetVertex()); b = mix(b, int(h.edges[i].getNextEdgeOfVertex() - &h.edges[0])); }
    for (int i = 0; i < h.faces.size(); i++) c = mix(c, h.faces[i]);
    w.tag("hull"); w.i(kind); w.i(n); w.i(seed); w.i(h.vertices.size()); w.i(a >> 1); w.i(h.edges.size()); w.i(b >> 1); w.i(h.faces.size()); w.i(c >> 1);
  }
  w.tag("end");
}
