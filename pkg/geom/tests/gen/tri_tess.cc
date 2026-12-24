// SPDX-License-Identifier: GPL-3.0-or-later
// mesh_tessellate.cc where Python does not reach: normals from the caller, NaN positions, and
// corner_tri_get_real_edges. Build with
//   B=$BLENDER_SRC/source/blender; build_oracle.sh -I. -I$B/blenkernel -I$B/makesrna -I$B/functions
//     tri_tess.cc $B/blenkernel/intern/mesh_tessellate.cc -o tri_tess
#include "fix.hh"
#include <cmath>
#include <vector>
#include "BKE_mesh.hh"
#include "BLI_math_vector.hh"
using namespace blender;

int main(int, char **argv)
{
  Fixture out(argv[1], "Meshes with given normals or NaN, their triangles, and the edges of these", "tri_tess.cc");
  Rng r{31};
  for (int c = 0; c < 60; c++) {
    std::vector<float3> co, no;
    std::vector<int> off{0}, cv, ce;
    std::vector<int2> edges;
    for (int f = 0; f < 6; f++) {
      int n = 3 + r.below(9), base = int(co.size());
      for (int i = 0; i < n; i++) {
        float a = 6.2831853f * i / n, k = r.range(0.2f, 1.0f);
        float3 p(std::cos(a) * k, std::sin(a) * k, r.range(-0.2f, 0.2f));
        if (c % 3 == 0 && r.below(12) == 0) p[r.below(3)] = r.below(2) ? NAN : INFINITY;
        co.push_back(p);
        cv.push_back(base + i);
        /* Some edges point the other way, some corners name an edge that is not theirs. */
        ce.push_back(int(edges.size()) - (i > 0 && r.below(9) == 0));
        edges.push_back(r.below(2) ? int2(base + i, base + (i + 1) % n) : int2(base + (i + 1) % n, base + i));
      }
      float3 m(r.range(-1, 1), r.range(-1, 1), r.range(-1, 1));
      no.push_back(r.below(5) ? math::normalize(m) : r.below(2) ? float3(0) : float3(0, 0, -1));
      off.push_back(int(cv.size()));
    }
    const OffsetIndices<int> faces(Span<int>(off.data(), off.size()));
    const Span<float3> pos(co.data(), co.size());
    const Span<int> corners(cv.data(), cv.size());
    std::vector<int3> plain(cv.size() - 12), given(cv.size() - 12);
    bke::mesh::corner_tris_calc(pos, faces, corners, {plain.data(), int64_t(plain.size())});
    bke::mesh::corner_tris_calc_with_normals(pos, faces, corners, {no.data(), 6}, {given.data(), int64_t(given.size())});
    out.tag("mesh"); out.i(co.size()); for (auto &p : co) out.vn(p, 3);
    out.i(6); for (auto &p : no) out.vn(p, 3);
    out.i(off.size()); for (int x : off) out.i(x);
    out.i(ce.size()); for (int x : ce) out.i(x);
    out.i(edges.size() * 2); for (auto &e : edges) { out.i(e[0]); out.i(e[1]); }
    for (auto *t : {&plain, &given}) { out.i(t->size() * 3); for (auto &q : *t) for (int k = 0; k < 3; k++) out.i(q[k]); }
    out.i(plain.size() * 3);
    for (auto &q : plain) {
      int3 e = bke::mesh::corner_tri_get_real_edges({edges.data(), int64_t(edges.size())}, corners, {ce.data(), int64_t(ce.size())}, q);
      for (int k = 0; k < 3; k++) out.i(e[k]);
    }
  }
}
