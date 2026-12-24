/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * The parts every case file of the harness uses: the same random numbers and the same hash as
 * pkg/pixels/imbuf/oracle_tests.blood. */
#pragma once

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

struct Rng {
  uint64_t s;
  explicit Rng(uint64_t seed) : s(seed) {}
  uint64_t next()
  {
    s += 0x9E3779B97F4A7C15ull;
    uint64_t z = s;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
  }
  /* 24 random bits, 0 to 1. */
  float unit() { return float(next() >> 40) / 16777216.0f; }
  float range(float lo, float hi) { return lo + unit() * (hi - lo); }
  int below(int n) { return int(next() % uint64_t(n)); }
  uint8_t byte() { return uint8_t(next() >> 56); }
};

struct Hash {
  uint64_t h = 0xcbf29ce484222325ull;
  uint64_t n = 0;
  void word(uint32_t w)
  {
    h = (h ^ w) * 0x100000001b3ull;
    h ^= h >> 29;
    n++;
  }
  void f(float x)
  {
    uint32_t w;
    memcpy(&w, &x, 4);
    word(x != x ? 0x7fc00000u : w);
  }
  void b(uint8_t x) { word(x); }
  void floats(const float *p, size_t count) { for (size_t i = 0; i < count; i++) f(p[i]); }
  void bytes(const uint8_t *p, size_t count) { for (size_t i = 0; i < count; i++) b(p[i]); }
};

/* Every case ends in one line of hashes.txt: name, number of values, hash. */
void put_hash(const std::string &name, const Hash &h);
/* Writes a raw image for pack.py, which turns it into a .pxf. Bytes are stored as floats. */
void put_floats(const std::string &name, int w, int h, int c, const float *p);
void put_bytes(const std::string &name, int w, int h, int c, const uint8_t *p);
/* Prints the best of 25 runs. */
template<typename F> void bench_run(const char *name, F f)
{
  double best = 1e30;
  for (int i = 0; i < 25; i++) {
    auto a = std::chrono::steady_clock::now();
    f();
    best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - a).count());
  }
  printf("%-32s %8.3f ms\n", name, best * 1000);
}

std::vector<float> random_floats(Rng &r, size_t n, float lo, float hi);
std::vector<uint8_t> random_bytes(Rng &r, size_t n);
