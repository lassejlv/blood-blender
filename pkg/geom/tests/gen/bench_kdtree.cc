// SPDX-License-Identifier: GPL-3.0-or-later
// The same work as kd/kdtree_bench.blood in C++, one thread:
// build_oracle.sh bench_kdtree.cc -o bench_kdtree && ./bench_kdtree
#include "BLI_kdtree.hh"
#include "BLI_kdtree_new.hh"
#include "fix.hh"
#include <chrono>
#include <tbb/global_control.h>
using namespace blender;
template<typename F> void run(const char *name, F f)
{
  double best = 1e9; uint64_t acc = 0;
  for (int i = 0; i < 7; i++) {
    auto a = std::chrono::steady_clock::now(); acc += f();
    best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - a).count());
  }
  printf("%-28s %8.2f ms  (%llu)\n", name, best * 1e3, (unsigned long long)acc);
}
static Array<float3> cloud(uint64_t seed, int n) { Rng r{seed}; Array<float3> p(n); for (auto &v : p) { v.x = r.unit(); v.y = r.unit(); v.z = r.unit(); } return p; }
int main()
{
  tbb::global_control one(tbb::global_control::max_allowed_parallelism, 1);
  const int n = 1000000;
  Array<float3> p = cloud(1, n), q = cloud(2, 100000);
  auto build = [&]() { auto *t = kdtree_new<float3>(n); for (int i = 0; i < n; i++) kdtree_insert(t, i, p[i]); kdtree_balance(t); return t; };
  run("kdtree_build_1m", [&]() { auto *t = build(); uint64_t r = t->root; kdtree_free(t); return r; });
  auto *t = build();
  run("kdtree_nearest_100k", [&]() { uint64_t a = 0; for (auto &c : q) a += kdtree_find_nearest<float3>(t, c, nullptr); return a; });
  run("kdtree_nearest8_100k", [&]() { uint64_t a = 0; KDTreeNearest<float3> o[8]; for (auto &c : q) { kdtree_find_nearest_n(t, c, o, 8); a += o[7].index; } return a; });
  run("kdtree_duplicates_1m", [&]() { Array<int> d(n, -1); return uint64_t(kdtree_calc_duplicates_fast(t, 0.005f, true, d.data())); });
  run("kdtree_new_build_1m", [&]() { KDTreeNew<float3> x(p.as_span()); return uint64_t(x.size()); });
  KDTreeNew<float3> x(p.as_span());
  run("kdtree_new_nearest_100k", [&]() { uint64_t a = 0; for (auto &c : q) a += x.find_nearest(c); return a; });
  run("kdtree_new_nearest8_100k", [&]() { uint64_t a = 0; KDTreeNew<float3>::Nearest o[8]; for (auto &c : q) { x.find_nearest_n(c, MutableSpan(o, 8)); a += o[7].index; } return a; });
  run("kdtree_new_duplicates_1m", [&]() { Array<int> d(n, -1); return uint64_t(kdtree::calc_duplicates(x, 0.005f, d.as_mutable_span())); });
}
