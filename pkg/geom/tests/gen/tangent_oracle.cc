// SPDX-License-Identifier: GPL-3.0-or-later
// Tangents that Python cannot reach: meshes with n-gons, without corner normals and without a UV
// map, on the smaller meshes of normals_mesh.txt, and hashes of tangents on many random soups whose
// numbers repeat and come as 0.0 and -0.0. All on one thread. Writes tangent_tris.txt.
//   build_oracle.sh $INC tangent_oracle.cc $S/blenkernel/intern/mesh_tangent.cc \
//     -ffunction-sections -Wl,--gc-sections -Wl,--unresolved-symbols=ignore-all -o tangent_oracle
//   tangent_oracle pkg/geom/tests/data          ($S and $INC as in normals_oracle.cc)
#include <tbb/global_control.h>
#include <tbb/task_arena.h>

#include <fstream>
#include <sstream>

#include "BLI_math_geom_c.hh"

#include "BKE_mesh_tangent.hh"
#include "fix.hh"

using namespace blender;
using namespace blender::bke::mesh;

struct In {
  std::stringstream s;
  In(std::string path) { std::ifstream f(path); std::string l; while (std::getline(f, l)) if (l[0] != '#') s << l << "\n"; }
  std::string word() { std::string w; s >> w; return w; }
  int i() { int x; s >> x; return x; }
  float f() { std::string w; s >> w; uint32_t b = std::stoul(w, nullptr, 16); float x; memcpy(&x, &b, 4); return x; }
  Array<float3> vecs(int n) { Array<float3> a(n); for (float3 &v : a) { v.x = f(); v.y = f(); v.z = f(); } return a; }
  Array<int> ints() { Array<int> a(i()); for (int &x : a) x = i(); return a; }
};

static uint64_t mix(uint64_t h, float x)
{
  uint32_t b;
  memcpy(&b, &x, 4);
  if (x != x) b = 0x7fc00000;
  return (h ^ b) * 0x100000001b3ull;
}

/* One of a few numbers, 0.0 and -0.0 among them. */
static float few(Rng &r) { const float a[] = {0.0f, -0.0f, 0.5f, -0.5f, 1.0f, 0.0f, -0.0f, -1.0f}; return a[r.below(8)]; }

static void soups(Fixture &fx, int count, int verts, int faces_num)
{
  uint64_t all = 0xcbf29ce484222325ull;
  for (int k = 0; k < count; k++) {
    Rng r{uint64_t(1000 * faces_num + k)};
    Array<float3> pos(verts), normals(verts);
    for (int i = 0; i < verts; i++) {
      for (int j = 0; j < 3; j++) pos[i][j] = few(r);
      for (int j = 0; j < 3; j++) normals[i][j] = few(r);
    }
    Vector<int> off = {0}, cv;
    Vector<float3> cn;
    Vector<float2> uv;
    for (int f = 0; f < faces_num; f++) {
      const int size = 3 + r.below(2), first = r.below(verts);
      for (int c = 0; c < size; c++) {
        cv.append((first + c * (1 + f % 3) + r.below(2)) % verts);
        cn.append(normals[cv.last()]);
        const float u = few(r), v = few(r);
        uv.append(k % 2 ? float2(u, v) : float2(pos[cv.last()].x + pos[cv.last()].z * 0.25f, pos[cv.last()].y));
      }
      off.append(cv.size());
    }
    Array<float4> out(cv.size());
    calc_uv_tangent_tris_quads(pos, OffsetIndices<int>(off), cv, cn, uv, out, nullptr);
    for (float4 &t : out) for (int j = 0; j < 4; j++) all = mix(all, t[j]);
  }
  fx.tag("soups");
  fx.i(count); fx.i(verts); fx.i(faces_num);
  fprintf(fx.f, " %016llx", (unsigned long long)all);
}

int main(int, char **argv)
{
  const std::string dir = argv[1];
  tbb::global_control one(tbb::global_control::max_allowed_parallelism, 1);
  tbb::task_arena(1).execute([&] {
    Fixture fx((dir + "/tangent_tris.txt").c_str(), "Tangents from corner triangles, and hashes of tangents of random soups", "tangent_oracle.cc");
    In in(dir + "/normals_mesh.txt");
    Rng r{7};
    while (in.word() == "mesh") {
      const std::string name = in.word();
      Array<float3> pos = in.vecs(in.i());
      in.ints();
      Array<int> off = in.ints(), cv = in.ints();
      in.ints(); in.ints(); in.ints(); in.word();
      Array<float3> vn = in.vecs(pos.size()), fn = in.vecs(off.size() - 1), cn = in.vecs(cv.size());
      in.word();
      for (int i = 0; i < (off.size() - 1) * 4; i++) in.f();
      if (cv.is_empty() || cv.size() > 110) continue;
      const OffsetIndices<int> faces(off);
      /* Fans do for triangles here. */
      Vector<int3> tris;
      Vector<int> tri_faces;
      for (int f : faces.index_range())
        for (int i = 2; i < faces[f].size(); i++) { tris.append(int3(off[f], off[f] + i - 1, off[f] + i)); tri_faces.append(f); }
      Array<float2> uv(cv.size());
      for (int c : cv.index_range()) { uv[c].x = pos[cv[c]].x * 0.5f + r.unit() * 0.1f; uv[c].y = pos[cv[c]].y * 0.5f; }
      Array<bool> sharp(faces.size());
      for (bool &s : sharp) s = r.below(3) == 0;
      auto put = [&](const char *kind, Span<float4> a) { fx.tag(kind); for (const float4 &t : a) for (int j = 0; j < 4; j++) fx.v(t[j]); };
      const Array<Span<float2>> maps = {uv.as_span()};
      fx.tag("mesh"); fx.tag(name.c_str());
      put("corner", calc_uv_tangents(pos, faces, cv, tris, tri_faces, sharp, vn, fn, cn, maps)[0]);
      put("face", calc_uv_tangents(pos, faces, cv, tris, tri_faces, sharp, vn, fn, {}, maps)[0]);
      put("none", calc_uv_tangents(pos, faces, cv, tris, tri_faces, sharp, vn, {}, {}, maps)[0]);
      fx.tag("sphere");
      for (const float3 &p : pos) { float u, v; map_to_sphere(&u, &v, p.x, p.y, p.z); fx.v(u); fx.v(v); }
      put("orco", calc_orco_tangents(pos, faces, cv, tris, tri_faces, sharp, vn, fn, cn, pos));
    }
    soups(fx, 400, 12, 30);
    soups(fx, 60, 60, 400);
    soups(fx, 4, 3000, 20000);
  });
}
