// SPDX-License-Identifier: GPL-3.0-or-later
// mesh_evaluate.cc on the meshes of normals_mesh.txt, and the maps of mesh_mapping.cc that Python
// cannot reach. Writes normals_measure.txt. The kernel file asks a Mesh for its arrays; those few
// methods stand here, over the arrays read from the file.
//   build_oracle.sh $INC normals_measure.cc $S/blenkernel/intern/{mesh_evaluate,mesh_normals,mesh_mapping}.cc \
//     -ffunction-sections -Wl,--gc-sections -Wl,--unresolved-symbols=ignore-all -o normals_measure
//   normals_measure pkg/geom/tests/data          ($S and $INC as in normals_oracle.cc)
#include <fstream>
#include <sstream>

#include "BKE_mesh.h"
#include "BKE_mesh.hh"
#include "BKE_mesh_mapping.hh"
#include "DNA_mesh_types.h"
#include "fix.hh"

namespace blender {
static Array<float3> g_pos;
static Array<int> g_off, g_cv;
Span<float3> Mesh::vert_positions() const { return g_pos; }
OffsetIndices<int> Mesh::faces() const { return g_off.size() > 1 ? OffsetIndices<int>(g_off) : OffsetIndices<int>(); }
Span<int> Mesh::corner_verts() const { return g_cv; }
}  // namespace blender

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

int main(int, char **argv)
{
  const std::string dir = argv[1];
  Fixture fx((dir + "/normals_measure.txt").c_str(), "Angles, areas, centers, volumes and more of the meshes of normals_mesh.txt", "normals_measure.cc");
  alignas(16) static char room[sizeof(Mesh)];
  Mesh *mesh = reinterpret_cast<Mesh *>(room);
  In in(dir + "/normals_mesh.txt");
  Rng r{11};
  auto center = [&](bool ok, const float *c) { fx.i(ok); fx.vn(c, 3); };
  while (in.word() == "mesh") {
    const std::string name = in.word();
    g_pos = in.vecs(in.i());
    in.ints();
    g_off = in.ints(); g_cv = in.ints();
    in.ints(); in.ints(); in.ints(); in.word();
    in.vecs(g_pos.size() + g_off.size() - 1 + g_cv.size());
    in.word();
    for (int i = 0; i < (g_off.size() - 1) * 4; i++) in.f();
    mesh->verts_num = g_pos.size(); mesh->faces_num = g_off.size() - 1; mesh->corners_num = g_cv.size();
    const OffsetIndices<int> faces = mesh->faces();
    float c[3];
    bool ok;
    fx.tag("mesh"); fx.tag(name.c_str());
    fx.v(BKE_mesh_calc_area(mesh));
    ok = BKE_mesh_center_median(mesh, c); center(ok, c);
    ok = BKE_mesh_center_median_from_faces(mesh, c); center(ok, c);
    ok = BKE_mesh_center_of_surface(mesh, c); center(ok, c);
    ok = BKE_mesh_center_of_volume(mesh, c); center(ok, c);
    Vector<int3> tris;
    Vector<int> tri_faces;
    for (int f : faces.index_range())
      for (int i = 2; i < faces[f].size(); i++) { tris.append(int3(g_off[f], g_off[f] + i - 1, g_off[f] + i)); tri_faces.append(f); }
    float volume;
    BKE_mesh_calc_volume(reinterpret_cast<const float (*)[3]>(g_pos.data()), g_pos.size(), tris.data(), tris.size(), g_cv.data(), &volume, c);
    fx.v(volume); fx.vn(c, 3);
    if (g_cv.is_empty() || g_cv.size() > 200) { fx.i(0); continue; }
    fx.i(1);
    for (int f : faces.index_range()) {
      Array<float> angles(faces[f].size());
      face_angles_calc(g_pos, g_cv.as_span().slice(faces[f]), angles);
      fx.vn(angles.data(), angles.size());
    }
    for (int f : faces.index_range()) { const float3 n = face_normal_calc(g_pos, g_cv.as_span().slice(faces[f])); fx.vn(n, 3); }
    Array<float3> src(g_pos.size()), dst(g_pos.size()), out(g_pos.size());
    for (int i : g_pos.index_range()) {
      for (int j = 0; j < 3; j++) src[i][j] = r.range(-1, 1);
      for (int j = 0; j < 3; j++) dst[i][j] = src[i][j] + r.range(-0.2f, 0.2f);
    }
    BKE_mesh_calc_relative_deform(g_off.data(), faces.size(), g_cv.data(), g_pos.size(), reinterpret_cast<const float (*)[3]>(src.data()),
        reinterpret_cast<const float (*)[3]>(dst.data()), reinterpret_cast<const float (*)[3]>(g_pos.data()), reinterpret_cast<float (*)[3]>(out.data()));
    for (const float3 &v : out) fx.vn(v, 3);
    auto map = [&](MeshElemMap *m, int n) { for (int i = 0; i < n; i++) { fx.i(m[i].count); for (int k = 0; k < m[i].count; k++) fx.i(m[i].indices[k]); } };
    MeshElemMap *m; int *mem;
    BKE_mesh_vert_corner_tri_map_create(&m, &mem, g_pos.size(), tris.data(), tris.size(), g_cv.data(), g_cv.size());
    map(m, g_pos.size());
    Array<int> origin(40);
    for (int &o : origin) o = r.below(12) - 1;
    BKE_mesh_origindex_map_create(&m, &mem, 11, origin.data(), origin.size());
    map(m, 11);
  }
  /* Sums over more vertices than one chunk. */
  g_pos.reinitialize(5000);
  Rng q{3};
  for (float3 &p : g_pos) for (int j = 0; j < 3; j++) p[j] = q.range(0, 1);
  mesh->verts_num = 5000;
  float c[3];
  BKE_mesh_center_median(mesh, c);
  fx.tag("median"); fx.vn(c, 3);
}
