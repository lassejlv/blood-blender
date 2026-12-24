/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Compares nothing itself: it runs Blender's own C++ on made-up images and writes what came out.
 * build.sh compiles it together with the original source files. */
#include "common.hh"

static std::string dir;
static FILE *hashes;

void put_hash(const std::string &name, const Hash &h)
{
  fprintf(hashes, "%s %llu %016llx\n", name.c_str(), (unsigned long long)h.n, (unsigned long long)h.h);
}

void put_floats(const std::string &name, int w, int h, int c, const float *p)
{
  FILE *f = fopen((dir + "/" + name + ".raw").c_str(), "wb");
  uint32_t head[3] = {uint32_t(w), uint32_t(h), uint32_t(c)};
  fwrite(head, 4, 3, f);
  fwrite(p, 4, size_t(w) * h * c, f);
  fclose(f);
}

void put_bytes(const std::string &name, int w, int h, int c, const uint8_t *p)
{
  std::vector<float> v(p, p + size_t(w) * h * c);
  put_floats(name, w, h, c, v.data());
}

std::vector<float> random_floats(Rng &r, size_t n, float lo, float hi)
{
  std::vector<float> v(n);
  for (float &x : v) x = r.range(lo, hi);
  return v;
}

std::vector<uint8_t> random_bytes(Rng &r, size_t n)
{
  std::vector<uint8_t> v(n);
  for (uint8_t &x : v) x = r.byte();
  return v;
}

void interp_cases();
void interp_benches();

int main(int argc, char **argv)
{
  dir = argc > 1 ? argv[1] : ".";
  if (dir == "bench") {
    interp_benches();
    return 0;
  }
  hashes = fopen((dir + "/hashes.txt").c_str(), "w");
  interp_cases();
  fclose(hashes);
}
