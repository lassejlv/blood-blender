// SPDX-License-Identifier: GPL-3.0-or-later
// safe_asinf on every 257th float from 0 to 1 and on both sides of it: hashes of the results,
// FNV-1a over their bits, one for each 65536. With a second argument of 1 every float is taken.
#include "fix.hh"
#include <cstdlib>
#include "BLI_math_base_safe.hh"
using namespace blender;

int main(int argc, char **argv)
{
  Fixture out(argv[1], "Step between floats, then hashes of safe_asinf", "tri_asinf.cc");
  uint32_t step = argc > 2 ? uint32_t(atoi(argv[2])) : 257;
  out.tag("asinf"); out.i(step);
  uint64_t h = 0xcbf29ce484222325ull;
  int n = 0;
  for (uint32_t b = 0; b <= 0x3f800100u; b += step) {
    for (uint32_t sign : {0u, 0x80000000u}) {
      uint32_t u = b | sign;
      float x;
      memcpy(&x, &u, 4);
      x = safe_asinf(x);
      memcpy(&u, &x, 4);
      h = (h ^ u) * 0x100000001b3ull;
    }
    if (++n % 65536 == 0 && step > 1) { out.i(int64_t(h >> 32)); out.i(int64_t(h & 0xffffffff)); }
  }
  out.i(int64_t(h >> 32)); out.i(int64_t(h & 0xffffffff));
}
