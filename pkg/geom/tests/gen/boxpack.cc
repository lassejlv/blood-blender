// SPDX-License-Identifier: GPL-3.0-or-later
// build_oracle.sh boxpack.cc -o p && ./p pkg/geom/tests/data/boxpack_fixed.txt; ./p time
#include "BLI_boxpack_2d.hh"
#include "BLI_listbase.hh"
#include "fix.hh"
#include <chrono>
#include <vector>
using namespace blender;
int main(int, char **argv)
{
  if (std::string(argv[1]) == "time") {
    for (int n : {1000, 4000}) {
      double best = 1e9;
      for (int k = 0; k < 5; k++) {
        Rng r{4}; std::vector<BoxPack> b(n);
        for (auto &x : b) { x.w = r.range(0.01f, 1); x.h = r.range(0.01f, 1); }
        float w, h; auto t = std::chrono::steady_clock::now();
        BLI_box_pack_2d(b.data(), n, true, &w, &h);
        best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count());
      }
      printf("%d boxes: %.2f ms\n", n, best * 1e3);
    }
    return 0;
  }
  Fixture w(argv[1], "BLI_box_pack_2d without sorting, and BLI_box_pack_2d_fixedarea", "boxpack.cc");
  Rng r{12};
  for (int c = 0; c < 40; c++) {
    int n = 1 + r.below(60); std::vector<BoxPack> b(n);
    w.tag("pack"); w.i(n);
    for (auto &x : b) { x.w = c % 2 ? 1 + r.below(3) : r.unit(); x.h = c % 2 ? 1 + r.below(3) : r.unit(); w.v(x.w); w.v(x.h); }
    float tx, ty; BLI_box_pack_2d(b.data(), n, false, &tx, &ty);
    for (auto &x : b) { w.v(x.x); w.v(x.y); }
    w.v(tx); w.v(ty);
  }
  for (int c = 0; c < 40; c++) {
    int n = 1 + r.below(60); std::vector<FixedSizeBoxPack> b(n); ListBaseT<FixedSizeBoxPack> in = {}, out = {};
    int W = 20 + r.below(100), H = 20 + r.below(100);
    w.tag("fixed"); w.i(n); w.i(W); w.i(H);
    for (auto &x : b) { x = {}; x.w = 1 + r.below(c % 2 ? 40 : 12); x.h = 1 + r.below(c % 2 ? 40 : 12); w.i(x.w); w.i(x.h); BLI_addtail(&in, &x); }
    BLI_box_pack_2d_fixedarea(&in, W, H, &out);
    int m = 0; for (auto &x : out) { (void)x; m++; }
    w.i(m); for (auto &x : out) { w.i(&x - b.data()); w.i(x.x); w.i(x.y); }
  }
  w.tag("end");
}
