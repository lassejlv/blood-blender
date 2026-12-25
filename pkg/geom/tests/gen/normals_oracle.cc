// SPDX-License-Identifier: GPL-3.0-or-later
// Runs the unmodified mesh_normals.cc on the meshes and inputs of normals_mesh.txt and
// normals_custom.txt and counts where it differs from what the binary wrote there: the check that
// the source build and the binary agree. Also writes normals_maps.txt, the maps of
// mesh_mapping.cc for the smaller meshes, and normals_fans.txt. Compile the kernel file beside it, as Python reaches
// everything else these tests need:
//   S=~/blender-src/source/blender; INC="-I$S/blenkernel -I$S/functions -I$S/makesrna -I$S/blentranslation -I$S/imbuf"
//   build_oracle.sh $INC normals_oracle.cc $S/blenkernel/intern/mesh_normals.cc $S/blenkernel/intern/mesh_mapping.cc \
//     -ffunction-sections -Wl,--gc-sections -Wl,--unresolved-symbols=ignore-all -o normals_oracle
//   normals_oracle pkg/geom/tests/data
#include <fstream>
#include <map>
#include <sstream>

#include "BLI_math_vector.hh"

#include "BKE_mesh.hh"
#include "BKE_mesh_mapping.hh"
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
  Array<bool> bools() { Array<int> a = ints(); Array<bool> b(a.size()); for (int k : a.index_range()) b[k] = a[k]; return b; }
};

struct M {
  Array<float3> pos, vn, fn, cn;
  Array<int> edges, off, cv, ce, mo, mi;
  Array<bool> se, sf;
  GroupedSpan<int> map;
};

static int wrong(Span<float3> a, Span<float3> b)
{
  int n = 0;
  for (int i : a.index_range()) n += !(a[i] == b[i]);
  return n;
}

int main(int, char **argv)
{
  std::string dir = argv[1];
  std::map<std::string, M> meshes;
  In r(dir + "/normals_mesh.txt");
  Fixture fans((dir + "/normals_fans.txt").c_str(), "normals_calc_corners on the meshes of normals_mesh.txt without sharp marks", "normals_oracle.cc");
  while (r.word() == "mesh") {
    std::string name = r.word();
    M &m = meshes[name];
    m.pos = r.vecs(r.i());
    m.edges = r.ints(); m.off = r.ints(); m.cv = r.ints(); m.ce = r.ints(); m.se = r.bools(); m.sf = r.bools();
    r.word();
    m.vn = r.vecs(m.pos.size()); m.fn = r.vecs(m.off.size() - 1); m.cn = r.vecs(m.cv.size());
    r.word();
    for (int i = 0; i < (m.off.size() - 1) * 4; i++) r.f();
    if (m.cv.is_empty()) continue;
    m.map = build_vert_to_face_map(OffsetIndices<int>(m.off), m.cv, m.pos.size(), m.mo, m.mi);
    Array<float3> fn(m.fn.size()), vn(m.vn.size()), cn(m.cn.size());
    normals_calc_faces(m.pos, OffsetIndices<int>(m.off), m.cv, fn);
    normals_calc_verts(m.pos, OffsetIndices<int>(m.off), m.cv, m.map, fn, vn);
    normals_calc_corners(m.pos, OffsetIndices<int>(m.off), m.cv, m.ce, m.map, fn, m.se, m.sf, {}, nullptr, cn);
    /* Without marks the binary copies the vertex normals and does not come here. */
    const bool marks = !m.se.is_empty() || !m.sf.is_empty();
    if (!marks) { fans.tag("fans"); fans.tag(name.c_str()); for (const float3 &n : cn) fans.vn(n, 3); }
    if (int n = wrong(fn, m.fn) + wrong(vn, m.vn) + (marks ? wrong(cn, m.cn) : 0)) printf("%s: %d normals differ\n", name.c_str(), n);
  }
  {
    Fixture fx((dir + "/normals_maps.txt").c_str(), "Topology maps of the meshes of normals_mesh.txt", "normals_oracle.cc");
    for (auto &[name, m] : meshes) {
      if (m.cv.is_empty() || m.cv.size() > 200) continue;
      const OffsetIndices<int> faces(m.off);
      const int nv = m.pos.size(), ne = m.edges.size() / 2;
      auto put = [&](Span<int> a) { fx.i(a.size()); for (int x : a) fx.i(x); };
      auto map = [&](GroupedSpan<int> g) { put(g.offsets.data()); put(g.data); };
      Array<int> o, i;
      fx.tag("maps"); fx.tag(name.c_str());
      map(build_vert_to_edge_map(Span<int>(m.edges).cast<int2>(), nv, o, i));
      map(build_vert_to_face_map(faces, m.cv, nv, o, i));
      map(build_vert_to_corner_map(m.cv, nv, o, i));
      map(build_edge_to_corner_map(m.ce, ne, o, i));
      map(build_edge_to_face_map(faces, m.ce, ne, o, i));
      put(build_corner_to_face_map(faces));
    }
  }
  In c(dir + "/normals_custom.txt");
  int cases = 0;
  for (std::string kind = c.word(); !kind.empty(); kind = c.word(), cases++) {
    std::string name = c.word();
    M &m = meshes[name];
    const OffsetIndices<int> faces(m.off);
    if (kind == "decode") {
      Array<short2> data(m.cv.size());
      for (short2 &d : data) { d.x = c.i(); d.y = c.i(); }
      Array<float3> want = c.vecs(m.cv.size()), got(m.cv.size());
      normals_calc_corners(m.pos, faces, m.cv, m.ce, m.map, m.fn, m.se, m.sf, data, nullptr, got);
      if (int n = wrong(got, want)) printf("%s decode: %d of %d differ\n", name.c_str(), n, int(want.size()));
      if (c.i()) c.vecs(m.pos.size() + m.fn.size());
      continue;
    }
    const bool verts = kind == "set_verts";
    Array<float3> want = c.vecs(verts ? m.pos.size() : m.cv.size());
    Array<short2> data(m.cv.size()), got(m.cv.size(), short2(0));
    for (short2 &d : data) { d.x = c.i(); d.y = c.i(); }
    Array<bool> sharp(m.edges.size() / 2), se(m.edges.size() / 2, false);
    for (bool &b : sharp) b = c.i();
    if (!m.se.is_empty()) se = m.se;
    for (float3 &n : want) n = math::normalize(n);
    (verts ? normals_corner_custom_set_from_verts : normals_corner_custom_set)(
        m.pos, faces, m.cv, m.ce, m.map, m.vn, m.fn, m.sf, se, want, got);
    int n = 0;
    for (int i : data.index_range()) n += data[i] != got[i];
    if (n || se.as_span() != sharp.as_span()) printf("%s %s: %d of %d data differ, sharp %s\n", name.c_str(), kind.c_str(), n, int(data.size()), se.as_span() == sharp.as_span() ? "same" : "differs");
  }
  printf("%d custom cases\n", cases);
}
