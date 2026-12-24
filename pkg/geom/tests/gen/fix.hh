// SPDX-License-Identifier: GPL-3.0-or-later
// Writes fixtures for tests/fixture_tests.blood from C++ programs built with build_oracle.sh.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

struct Fixture {
  FILE *f;
  Fixture(const char *path, const char *note, const char *script)
  {
    f = fopen(path, "w");
    if (!f) { perror(path); exit(1); }
    fprintf(f, "# %s\n# From a program built from the unmodified Blender 5.3.1 source (6dba84d904e6) by tests/gen/%s\n", note, script);
  }
  ~Fixture() { fprintf(f, "\n"); fclose(f); }
  void tag(const char *w) { fprintf(f, "\n%s", w); }
  void i(int64_t x) { fprintf(f, " %lld", (long long)x); }
  void v(float x) { uint32_t b; memcpy(&b, &x, 4); fprintf(f, " %08x", b); }
  void d(double x) { uint64_t b; memcpy(&b, &x, 8); fprintf(f, " %016llx", (unsigned long long)b); }
  void vn(const float *x, int n) { for (int k = 0; k < n; k++) v(x[k]); }
};

inline uint64_t mix(uint64_t h, uint32_t x) { return (h ^ x) * 0x100000001b3ull; }
#define MIX 0xcbf29ce484222325ull

// The same small generator everywhere, so that a program gives the same numbers each time.
struct Rng {
  uint64_t s;
  uint64_t next() { s += 0x9e3779b97f4a7c15ull; uint64_t z = s; z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ull;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebull; return z ^ (z >> 31); }
  float unit() { return float(next() >> 40) * (1.0f / 16777216.0f); }
  float range(float a, float b) { return a + (b - a) * unit(); }
  int below(int n) { return int(next() % uint64_t(n)); }
};
