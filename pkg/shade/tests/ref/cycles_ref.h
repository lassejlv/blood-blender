/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Calls the functions of the Cycles 5.3.1 kernel directly, for what a render cannot show: the
 * density of a sample, the direction chosen for given random numbers, one closure alone.
 * Test tooling only: nothing here is linked into the port.
 *
 * tests/ref/build_ref.sh NAME compiles NAME.cpp against ~/blender-src, with the flags of the
 * AVX2 kernel, and runs it; it writes into tests/data. */
#pragma once
#include "util/optimization.h"
#define __KERNEL_SSSE3__
#define __KERNEL_AVX__
#define __KERNEL_AVX2__
#define CCL_NAMESPACE_BEGIN namespace ccl {
#define CCL_NAMESPACE_END }
#define KERNEL_ARCH cpu_avx2
/* clang-format off */
#include "kernel/device/cpu/compat.h"
#include "kernel/device/cpu/globals.h"
#include "kernel/closure/bsdf.h"
#include "kernel/closure/bssrdf.h"
#include "kernel/closure/volume.h"
#include "kernel/svm/svm.h"
#include "scene/shader.tables"
/* clang-format on */
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <random>
#include <string>
#include <vector>

using namespace ccl;

struct Ref {
  std::unique_ptr<char[]> kg_mem{new char[sizeof(ThreadKernelGlobalsCPU)]()};
  ThreadKernelGlobalsCPU *kg = (ThreadKernelGlobalsCPU *)kg_mem.get();
  std::vector<float> tables;
  std::vector<KernelObject> objects{1};
  std::mt19937 rng{1};

  int add(const float *t, size_t n)
  {
    int at = tables.size();
    tables.insert(tables.end(), t, t + n);
    return at;
  }
  Ref()
  {
#define T(name) kg->data.tables.name = add(table_##name, sizeof(table_##name) / sizeof(float))
    T(ggx_E);
    T(ggx_Eavg);
    T(ggx_glass_E);
    T(ggx_glass_Eavg);
    T(ggx_glass_inv_E);
    T(ggx_glass_inv_Eavg);
    T(sheen_ltc);
    T(ggx_gen_schlick_ior_s);
    T(ggx_gen_schlick_s);
#undef T
    /* ShaderManager::compute_thin_film_table for linear Rec.709, Blender's default space. */
    const float m[3][3] = {{3.24097037f, -1.53738463f, -0.49861145f},
                           {-0.96924353f, 1.87596703f, 0.0415546969f},
                           {0.0556298792f, -0.203976497f, 1.05697119f}};
    std::vector<float> film(6 * THIN_FILM_TABLE_SIZE);
    for (int ch = 0; ch < 3; ch++) {
      float norm = 1.0f;
      for (int i = 0; i < THIN_FILM_TABLE_SIZE; i++) {
        const float *r = table_thin_film_cmf[i];
        const float re = m[ch][0] * r[0] + m[ch][1] * r[1] + m[ch][2] * r[2];
        const float im = m[ch][0] * r[3] + m[ch][1] * r[4] + m[ch][2] * r[5];
        if (i == 0) {
          norm = 1.0f / re;
        }
        film[i + ch * THIN_FILM_TABLE_SIZE] = re * norm;
        film[i + (ch + 3) * THIN_FILM_TABLE_SIZE] = im * norm;
      }
    }
    kg->data.tables.thin_film_table = add(film.data(), film.size());
    kg->lookup_table.data = tables.data();
    kg->lookup_table.width = tables.size();
    memset((void *)objects.data(), 0, sizeof(KernelObject));
    objects[0].shadow_terminator_shading_offset = 1.0f;
    kg->objects.data = objects.data();
    kg->objects.width = 1;
    kg->data.background.transparent_roughness_squared_threshold = -1.0f;
  }

  float uniform(float lo = 0.0f, float hi = 1.0f)
  {
    return lo + (hi - lo) * ((rng() >> 8) * (1.0f / 16777216.0f));
  }
  float2 square()
  {
    const float x = uniform();
    return make_float2(x, uniform());
  }
  float3 cube()
  {
    const float x = uniform(), y = uniform();
    return make_float3(x, y, uniform());
  }
  float3 sphere()
  {
    return sample_uniform_sphere(square());
  }
  /* A direction on the side of n. */
  float3 hemisphere(const float3 n)
  {
    const float3 v = sphere();
    return dot(v, n) < 0.0f ? -v : v;
  }
  /* Shading data for a surface with normals n and ng, seen from wi, with room for closures. */
  std::unique_ptr<ShaderData> surface(const float3 n, const float3 ng, const float3 wi)
  {
    std::unique_ptr<ShaderData> sd(new ShaderData);
    memset((void *)sd.get(), 0, sizeof(ShaderData));
    sd->N = n;
    sd->Ng = ng;
    sd->wi = wi;
    sd->type = PRIMITIVE_TRIANGLE;
    sd->num_closure_left = MAX_CLOSURE;
    return sd;
  }
};

/* A table for shade.fixture: "SHTB", rows, columns, then the rows as f32. */
struct Table {
  std::string name;
  std::vector<float> data;
  size_t cols = 0, start = 0;

  explicit Table(const char *name) : name(name) {}
  Table &operator<<(const float v)
  {
    data.push_back(v);
    return *this;
  }
  Table &operator<<(const float2 v)
  {
    return *this << v.x << v.y;
  }
  Table &operator<<(const float3 v)
  {
    return *this << v.x << v.y << v.z;
  }
  void end_row()
  {
    if (!cols) {
      cols = data.size();
    }
    if (data.size() - start != cols) {
      fprintf(stderr, "%s: uneven rows\n", name.c_str());
      exit(1);
    }
    start = data.size();
  }
  ~Table()
  {
    const std::string path = std::string(getenv("SHADE_DATA")) + "/" + name + ".tab";
    FILE *f = fopen(path.c_str(), "wb");
    const uint32_t head[2] = {uint32_t(data.size() / cols), uint32_t(cols)};
    fwrite("SHTB", 1, 4, f);
    fwrite(head, 4, 2, f);
    fwrite(data.data(), 4, data.size(), f);
    fclose(f);
    printf("saved %s %u x %u\n", name.c_str(), head[0], head[1]);
  }
};
