// SPDX-License-Identifier: GPL-3.0-or-later
// g++ -O2 -std=c++20 sort.cc -o /tmp/sort && /tmp/sort > sort.txt
// What GCC's std::ranges::sort does with items that compare equal. A line: the keys, "|", the indexes after.
#include <algorithm>
#include <cstdio>
#include <random>
#include <vector>
int main()
{
  std::mt19937 rng(3);
  for (int round = 0; round < 60; round++) {
    int n = round < 40 ? rng() % 60 : 100 + rng() % 200;
    int kinds = 1 + rng() % 12;
    std::vector<int> key(n), index(n);
    for (int i = 0; i < n; i++) {
      /* Some runs that drive the quick sort to its depth limit, so that the heap sort is seen too. */
      key[i] = round % 5 == 4 ? (i % 2 ? i : n / 2 + i / 2) : rng() % kinds;
      index[i] = i;
    }
    std::ranges::sort(index, [&](const int &a, const int &b) { return key[a] > key[b]; });
    for (int k : key) printf("%d ", k);
    printf("|");
    for (int k : index) printf(" %d", k);
    printf("\n");
  }
}
