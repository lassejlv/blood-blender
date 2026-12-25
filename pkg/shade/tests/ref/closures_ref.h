/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Random cases and direct calls for the closures of hair, cloth, toon, subsurface and volumes,
 * shared by ref_closures.cpp and bench_closures.cpp. */
#pragma once
/* As in a release build. The kernel's own assert in bsdf_hair_transmission_sample fails for some
 * of these cases (its comment knows), and Blender goes on. */
#define NDEBUG
#include "util/optimization.h"
/* build_exact.sh compiles the SSE4.2 kernel, build_ref.sh the one for AVX2. */
#define __KERNEL_SSSE3__
#define __KERNEL_SSE42__
#ifdef __AVX2__
#  define __KERNEL_AVX__
#  define __KERNEL_AVX2__
#endif
#define CCL_NAMESPACE_BEGIN namespace ccl {
#define CCL_NAMESPACE_END }
#define KERNEL_ARCH cpu_avx2
#include "kernel/device/cpu/compat.h"
#include "kernel/device/cpu/globals.h"
/* These three exist for OSL only. Nothing in them needs OSL itself. */
#define __OSL__
#include "kernel/closure/bsdf_burley.h"
#include "kernel/closure/bsdf_diffuse_ramp.h"
#include "kernel/closure/bsdf_phong_ramp.h"
#undef __OSL__
/* The rest of the kernel comes before cycles_ref.h, which turns AVX2 on for what it includes. */
#include "kernel/closure/bsdf.h"
#include "kernel/closure/bssrdf.h"
#include "kernel/closure/volume.h"
#include "kernel/svm/svm.h"
#include "kernel/integrator/subsurface_random_walk.h"
#include "cycles_ref.h"

struct ClosureRef : Ref {
  uint svm[64];
  ClosureRef()
  {
    /* Luminance of Blender's scene-linear Rec.709, as in colorspace.blood. */
    kg->data.film.rgb_to_y = make_float4(0.212639081f, 0.715169114f, 0.0721927383f, 0.0f);
    kg->svm_nodes.data = svm;
    kg->svm_nodes.width = 64;
  }
  int pick(const int n)
  {
    return rng() % n;
  }
  /* A parameter that meets its limits, and values beyond them, often. */
  float param(const float lo, const float hi)
  {
    const float x = uniform(lo, hi);
    switch (pick(10)) {
      case 0:
        return lo;
      case 1:
        return hi;
      case 2:
        return lo - 0.3f * (hi - lo);
      case 3:
        return hi + 0.3f * (hi - lo);
      case 4:
        return lo + 1e-3f * (hi - lo);
      default:
        return x;
    }
  }
  /* A parameter within its limits. */
  float inner(const float lo, const float hi)
  {
    const float x = uniform(lo, hi);
    const int k = pick(8);
    return k == 0 ? lo : k == 1 ? hi : x;
  }
  float random_number()
  {
    const float x = uniform();
    const int k = pick(24);
    return k == 0 ? 0.0f : k == 1 ? 1.0f - 1.0f / 16777216.0f : x;
  }
};

struct Result {
  float3 f = zero_float3(), wo = zero_float3();
  float pdf = 0.0f;
  float2 rough = one_float2();
  int label = 0;
};

struct Case {
  float3 n, ng, wi, rand;
  Case(ClosureRef &r)
  {
    n = r.sphere();
    const float3 tilt = r.sphere();
    ng = r.pick(2) ? n : normalize(n + 0.3f * tilt);
    wi = r.hemisphere(n);
    const int k = r.pick(16);
    float3 t, b;
    make_orthonormals(n, &t, &b);
    if (k == 0) {
      wi = normalize(t + 1e-3f * n);
    }
    else if (k == 1) {
      wi = normalize(0.3f * t - b + 1e-5f * n);
    }
    else if (k == 2) {
      wi = n;
    }
    else if (k == 3) {
      wi = -wi;
    }
    rand.x = r.random_number();
    rand.y = r.random_number();
    rand.z = r.random_number();
  }
  void write(Table &t) const
  {
    t << n << ng << wi << rand;
  }
};

/* Writes a direction, the closure's value for it, and what the closure samples. Every other
 * direction lies near the sampled one, or sharp lobes would never be met. */
template<typename Eval, typename Sample>
void write_result(ClosureRef &r, Table &t, const float spread, Eval eval, Sample sample)
{
  Result s;
  s.label = sample(s);
  float3 wo = r.sphere();
  if (s.label == LABEL_NONE) {
    s = Result();
  }
  else if (r.pick(2)) {
    wo = normalize(s.wo + spread * r.uniform() * wo);
  }
  Result e;
  e.f = eval(wo, e);
  t << wo << e.f << e.pdf;
  t << float(s.label) << s.f << s.wo << s.pdf << s.rough;
}

#define SC(x) ((ShaderClosure *)&(x))
