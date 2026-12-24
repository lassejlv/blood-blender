// SPDX-License-Identifier: GPL-3.0-or-later
// Writes data/hull_misc.txt: random numbers, quadrics, covariance, jitter, voxels, disjoint sets.
//   build_oracle.sh hull_misc.cc -o /tmp/hull_misc && /tmp/hull_misc ../data
#include <cfloat>
#include <vector>

#include "BLI_atomic_disjoint_set.hh"
#include "BLI_disjoint_set.hh"
#include "BLI_jitter_2d.hh"
#include "BLI_math_statistics.hh"
#include "BLI_quadric.hh"
#include "BLI_rand.hh"
#include "BLI_rand_c.hh"
#include "BLI_voxel.hh"
#include "fix.hh"

using namespace blender;

int main(int, char **argv)
{
  Fixture f((std::string(argv[1]) + "/hull_misc.txt").c_str(), "Random numbers, quadrics, covariance, jitter, voxels, disjoint sets", "hull_misc.cc");
  Rng r{11};
  std::vector<uint32_t> seeds = {0, 1, 2, 255, 256, 31415926, 0x7fffffff, 0x80000000, 0xffffffff};
  while (seeds.size() < 40) seeds.push_back(uint32_t(r.next()));
  for (uint32_t seed : seeds) {
    f.tag("rand");
    f.i(seed);
    RandomNumberGenerator g(seed);
    for (int k = 0; k < 3; k++) f.i(g.get_uint32());
    f.i(g.get_int32());
    f.i(g.get_int32(1000));
    uint64_t u = g.get_uint64();
    f.i(int64_t(u >> 32)); f.i(int64_t(u & 0xffffffff));
    f.d(g.get_double());
    f.v(g.get_float());
    float3 b = g.get_barycentric_coordinates();
    f.vn(b, 3);
    for (float x : {0.0f, 4.6f, 1e6f + 0.5f}) f.i(g.round_probabilistic(x));
    float3 t[3];
    for (float3 &p : t) for (int k = 0; k < 3; k++) p[k] = r.range(-5, 5);
    f.vn(&t[0].x, 9);
    f.vn(g.get_triangle_sample(t[0].xy(), t[1].xy(), t[2].xy()), 2);
    f.vn(g.get_triangle_sample_3d(t[0], t[1], t[2]), 3);
    f.vn(g.get_unit_float2(), 2);
    f.vn(g.get_unit_float3(), 3);
    int n = r.below(40);
    std::vector<int> v(n);
    for (int k = 0; k < n; k++) v[k] = k;
    g.shuffle(MutableSpan<int>(v));
    f.i(n);
    for (int x : v) f.i(x);
    std::vector<char> bytes(n);
    g.get_bytes(bytes);
    f.i(n);
    for (char c : bytes) f.i(uint8_t(c));
    int skip = r.below(3000);
    g.skip(skip);
    f.i(skip);
    f.i(g.get_int32());

    RNG *c = BLI_rng_new_srandom(seed);
    f.i(BLI_rng_get_int(c));
    BLI_rng_shuffle_array(c, v.data(), sizeof(int), n);
    f.i(n);
    for (int x : v) f.i(x);
    unsigned int bits[2] = {uint32_t(r.next()), uint32_t(r.next())};
    f.i(bits[0]); f.i(bits[1]);
    BLI_rng_shuffle_bitmap(c, bits, 20 + n);
    f.i(bits[0]); f.i(bits[1]);
    BLI_rng_free(c);
    f.v(BLI_hash_frand(seed));
  }
  for (int k = 0; k < 40; k++) {
    static const unsigned int primes[] = {2, 3, 5, 7, 11, 13, 101};
    unsigned int p[3];
    double o[3], out[3];
    for (int i = 0; i < 3; i++) { p[i] = primes[r.below(7)]; o[i] = k < 4 ? 0.0 : r.next() / 18446744073709551616.0; }
    int n = r.below(60);
    f.tag("halton");
    for (int i = 0; i < 3; i++) { f.i(p[i]); f.d(o[i]); }
    f.i(n);
    BLI_halton_1d(p[0], o[0], n, out); f.d(out[0]);
    double o2[2] = {o[0], o[1]};
    BLI_halton_2d(p, o2, n, out); f.d(out[1]); f.d(o2[0]);
    BLI_halton_3d(p, o, n, out); f.d(out[2]); f.d(o[2]);
    uint32_t h = k ? uint32_t(r.next()) : 0;
    BLI_hammersley_1d(h, out); f.i(h); f.d(out[0]);
  }
  for (int k = 0; k < 100; k++) {
    f.tag("quadric");
    Quadric q, one, sum;
    BLI_quadric_clear(&q);
    int planes = 1 + r.below(5);
    f.i(planes);
    for (int i = 0; i < planes; i++) {
      double pl[4];
      for (double &x : pl) { x = k % 10 == 0 ? r.below(3) - 1 : r.range(-1, 1) * (k % 7 == 0 ? 1e-3 : 3.0); f.d(x); }
      BLI_quadric_from_plane(&one, pl);
      BLI_quadric_add_qu_qu(&q, &one);
    }
    double s = r.range(0, 4), eps = k % 3 ? 1e-8 : 1e-2, v[3], at[3] = {r.range(-2, 2), r.range(-2, 2), r.range(-2, 2)};
    f.d(s); f.d(eps); for (double x : at) f.d(x);
    BLI_quadric_mul(&q, s);
    BLI_quadric_add_qu_ququ(&sum, &q, &one);
    for (int i = 0; i < 10; i++) f.d((&sum.a2)[i]);
    f.d(BLI_quadric_evaluate(&sum, at));
    bool ok = BLI_quadric_optimize(&sum, v, eps);
    f.i(ok);
    if (ok) for (double x : v) f.d(x);
  }
  for (int n : {0, 1, 2, 3, 10, 200}) {
    for (int correct : {0, 1}) {
      f.tag("cov");
      std::vector<float> co(3 * n);
      for (float &x : co) x = r.range(-3, 8);
      f.i(3 * n); f.vn(co.data(), 3 * n);
      f.i(correct);
      float m[9], c[3], big[36];
      BLI_covariance_m3_v3n(reinterpret_cast<float(*)[3]>(co.data()), n, correct, reinterpret_cast<float(*)[3]>(m), c);
      f.vn(m, 9); f.vn(c, 3);
      BLI_covariance_m_vn_ex(6, co.data(), n / 2, nullptr, correct, big);
      f.vn(big, 36);
      BLI_covariance_m_vn_ex(1, co.data(), 3 * n, c, correct, big);
      f.v(big[0]);
    }
  }
  for (int n : {1, 2, 3, 5, 16, 64, 100}) {
    std::vector<float2> j(n);
    BLI_jitter_init(reinterpret_cast<float(*)[2]>(j.data()), n);
    f.tag("jitter"); f.i(n); f.vn(&j[0].x, 2 * n);
  }
  for (int k = 0; k < 60; k++) {
    int res[3] = {1 + r.below(4), 1 + r.below(4), 1 + r.below(4)};
    std::vector<float> d(res[0] * res[1] * res[2]);
    for (float &x : d) x = r.range(-1, 1);
    f.tag("voxel");
    for (int x : res) f.i(x);
    f.i(d.size()); f.vn(d.data(), d.size());
    for (int i = 0; i < 8; i++) {
      float s = i < 5 ? 0.0f : i < 7 ? 3.0f : 1e6f;
      float co[3] = {r.range(0 - s, 1 + s), r.range(0 - s, 1 + s), r.range(0 - s, 1 + s)};
      f.vn(co, 3); f.v(BLI_voxel_sample_trilinear(d.data(), res, co));
    }
  }
  for (int k = 0; k < 40; k++) {
    int n = 1 + r.below(60), joins = r.below(60);
    DisjointSet<int> a(n);
    AtomicDisjointSet b(n);
    f.tag("set"); f.i(n); f.i(joins);
    for (int i = 0; i < joins; i++) {
      int x = r.below(n), y = r.below(n);
      f.i(x); f.i(y); f.i(a.join(x, y));
      b.join(x, y);
    }
    for (int i = 0; i < n; i++) f.i(a.find_root(i));
    for (int i = 0; i < n; i++) f.i(b.find_root(i));
    std::vector<int> ids(n);
    f.i(b.calc_reduced_ids(ids)); f.i(b.count_sets());
    for (int i : ids) f.i(i);
  }
}
