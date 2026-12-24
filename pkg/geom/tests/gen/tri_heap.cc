// SPDX-License-Identifier: GPL-3.0-or-later
// Runs random operations on Blender's two heaps and writes the payloads in the order they leave.
// Values come from a few steps, so that many are equal; some runs have NaN and infinity.
#include "fix.hh"
#include <cmath>
#include <vector>
#include "BLI_heap.hh"
#include "BLI_heap_simple.hh"
using namespace blender;

static float value(Rng &r, int kind)
{
  if (kind == 0) return r.range(-1, 1);
  if (kind == 1) return float(r.below(6));
  int k = r.below(12);
  return k == 0 ? NAN : k == 1 ? INFINITY : k == 2 ? -INFINITY : k == 3 ? -0.0f : float(r.below(4)) - 1.0f;
}

int main(int, char **argv)
{
  Fixture out(argv[1], "Operations on BLI_heap and BLI_heapsimple", "tri_heap.cc");
  Rng r{11};
  for (int run = 0; run < 60; run++) {
    int kind = run % 3, ops = 20 + r.below(280);
    HeapSimple *h = BLI_heapsimple_new();
    out.tag("simple"); out.i(ops);
    for (int k = 0; k < ops; k++) {
      if (BLI_heapsimple_is_empty(h) || r.below(5) < (k < ops / 2 ? 4 : 1)) {
        float v = value(r, kind);
        BLI_heapsimple_insert(h, v, (void *)(intptr_t)k);
        out.i(0); out.v(v);
      }
      else {
        out.i(1); out.v(BLI_heapsimple_top_value(h));
        out.i((int)(intptr_t)BLI_heapsimple_pop_min(h));
      }
    }
    out.i(BLI_heapsimple_len(h));
    BLI_heapsimple_free(h, nullptr);
  }
  for (int run = 0; run < 90; run++) {
    int kind = run % 3, ops = 20 + r.below(280);
    Heap *h = BLI_heap_new();
    std::vector<HeapNode *> node(ops, nullptr);
    std::vector<int> live;
    out.tag("heap"); out.i(ops);
    for (int k = 0; k < ops; k++) {
      int op = BLI_heap_is_empty(h) ? 0 : r.below(10);
      if (op < (k < ops / 2 ? 5 : 2)) {
        float v = value(r, kind);
        node[k] = BLI_heap_insert(h, v, (void *)(intptr_t)k);
        live.push_back(k);
        out.i(0); out.v(v);
      }
      else if (op < 6) {
        out.i(1); out.v(BLI_heap_top_value(h));
        int p = (int)(intptr_t)BLI_heap_pop_min(h);
        out.i(p);
        for (size_t q = 0; q < live.size(); q++) if (live[q] == p) { live.erase(live.begin() + q); break; }
      }
      else {
        int q = r.below((int)live.size()), p = live[q];
        if (op < 8) {
          BLI_heap_remove(h, node[p]);
          live.erase(live.begin() + q);
          out.i(2); out.i(p);
        }
        else {
          float v = value(r, kind);
          BLI_heap_node_value_update(h, node[p], v);
          out.i(3); out.i(p); out.v(v);
        }
      }
    }
    out.i(BLI_heap_len(h));
    BLI_heap_free(h, nullptr);
  }
}
