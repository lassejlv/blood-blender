// SPDX-License-Identifier: GPL-3.0-or-later
// The C++ side of normals/normals_bench.blood: `bench_normals THREADS [SIDE]` on a grid of SIDE
// squared quads. Build as normals_oracle.cc says, with intern/mesh_tangent.cc added.
#include "BKE_mesh.hh"
#include "BKE_mesh_mapping.hh"
#include "BKE_mesh_tangent.hh"
#include "BLI_task.hh"
#include <tbb/global_control.h>
#include <chrono>
using namespace blender;
using namespace blender::bke::mesh;
#include "fix.hh"
static double now(){return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();}
template<typename F> void run(const char*n,F f){double b=1e9,s=0;for(int i=0;i<7;i++){double t=now();f();t=now()-t;b=std::min(b,t);s+=t;}printf("%-28s best %.2f ms mean %.2f\n",n,b*1e3,s/7*1e3);}
int main(int c,char**v){
  int th=c>1?atoi(v[1]):1; int n=c>2?atoi(v[2]):1000;
  tbb::global_control g(tbb::global_control::max_allowed_parallelism,th);
  tbb::task_arena ar(th);
  ar.execute([&]{
  int w=n+1; Array<float3> p(w*w); Rng r{1};
  for(int y=0;y<w;y++)for(int x=0;x<w;x++)p[y*w+x]=float3(x*0.01f,y*0.01f,r.unit()*0.01f);
  Array<int> off(n*n+1),cv(n*n*4),ce(n*n*4); 
  // edges: horizontal y*(n)+x for (x,y)-(x+1,y): n*w of them, then vertical
  for(int y=0;y<n;y++)for(int x=0;x<n;x++){int f=y*n+x;off[f]=f*4;int*q=&cv[f*4];q[0]=y*w+x;q[1]=y*w+x+1;q[2]=(y+1)*w+x+1;q[3]=(y+1)*w+x;
    int*e=&ce[f*4];e[0]=y*n+x;e[1]=n*w+y*w+x+1;e[2]=(y+1)*n+x;e[3]=n*w+y*w+x;}
  off[n*n]=n*n*4; int ne=n*w*2;
  OffsetIndices<int> faces(off);
  Array<int> mo,mi; GroupedSpan<int> map;
  run("vert_to_face_map",[&]{map=build_vert_to_face_map(faces,cv,w*w,mo,mi);});
  Array<float3> fn(n*n),vn(w*w),cn(n*n*4);
  run("faces",[&]{normals_calc_faces(p,faces,cv,fn);});
  run("verts",[&]{normals_calc_verts(p,faces,cv,map,fn,vn);});
  run("corners none sharp",[&]{normals_calc_corners(p,faces,cv,ce,map,fn,{},{},{},nullptr,cn);});
  Array<bool> se(ne); for(int i=0;i<ne;i++)se[i]=r.below(10)==0;
  run("corners 10% sharp",[&]{normals_calc_corners(p,faces,cv,ce,map,fn,se,{},{},nullptr,cn);});
  Array<short2> cu(n*n*4); for(auto&x:cu)x=short2(r.below(20000)-10000,r.below(20000)-10000);
  run("corners custom",[&]{normals_calc_corners(p,faces,cv,ce,map,fn,se,{},cu,nullptr,cn);});
  normals_calc_corners(p,faces,cv,ce,map,fn,se,{},{},nullptr,cn);
  Array<float2> uv(n*n*4); for(int i=0;i<n*n*4;i++){auto q=p[cv[i]];uv[i]=float2(q.x*0.1f+q.z,q.y*0.1f);}
  Array<float4> tan(n*n*4);
  run("tangents",[&]{calc_uv_tangent_tris_quads(p,faces,cv,cn,uv,tan,nullptr);});
  Array<float3> want(n*n*4); 
  run("custom set",[&]{Array<bool> s2=se;for(int i=0;i<n*n*4;i++)want[i]=vn[cv[i]];cu.fill(short2(0));normals_corner_custom_set(p,faces,cv,ce,map,vn,fn,{},s2,want,cu);});
  run("sharp from angle",[&]{Array<bool> s2(ne,false);Array<int> cf=build_corner_to_face_map(faces);edges_sharp_from_angle_set(faces,cv,ce,fn,cf,{},0.5f,s2);});
  uint64_t h=0; for(auto&t:tan)h=h*31+uint64_t(t.x*1e6); printf("%lx\n",h);
  });
}
