/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * The loops of benches/closures.blood on the Cycles kernel, in ns per call. */
#include "closures_ref.h"
#include <chrono>

#define VC(x) ((ShaderVolumeClosure *)&(x))
static float3 N = make_float3(0.0f, 0.6f, 0.8f), T = make_float3(1.0f, 0.0f, 0.0f);
static float3 WI = make_float3(0.36f, 0.48f, 0.8f), SIGMA = make_float3(0.3f, 0.6f, 1.4f);

struct Data {
  std::vector<float3> wo, rand;
  std::vector<float2> rand2;
  uint32_t state = 1;
  float step()
  {
    state = state * 747796405u + 2891336453u;
    const uint32_t x = ((state >> ((state >> 28) + 4)) ^ state) * 277803737u;
    return float(((x >> 22) ^ x) >> 8) * (1.0f / 16777216.0f);
  }
  Data()
  {
    for (int i = 0; i < 1024; i++) {
      const float x = step(), y = step(), z = step();
      const float3 w = sample_uniform_sphere(make_float2(x, y));
      wo.push_back(dot(w, N) < 0.0f && z < 0.8f ? -w : w);
      const float a = step(), b = step();
      rand.push_back(make_float3(a, b, z));
      rand2.push_back(make_float2(a, b));
    }
  }
};

/* Hides a closure from the compiler, which would otherwise move what depends on it and the viewer
 * alone out of the loop. */
template<typename T> static void opaque(T &x)
{
  asm volatile("" : : "r"(&x) : "memory");
}

/* The median of 30 runs of at least 2 ms. */
template<typename F> static void bench(const char *name, F call)
{
  using clock = std::chrono::steady_clock;
  std::vector<double> times;
  volatile float sink;
  int rounds = 1;
  while (times.size() < 30) {
    const auto start = clock::now();
    float sum = 0.0f;
    for (int k = 0; k < rounds; k++) {
      for (int i = 0; i < 1024; i++) {
        sum += call(i);
      }
    }
    sink = sum;
    const double ns = std::chrono::duration<double, std::nano>(clock::now() - start).count();
    if (ns < 2e6) {
      rounds *= 2;
      continue;
    }
    times.push_back(ns / rounds / 1024);
  }
  (void)sink;
  std::sort(times.begin(), times.end());
  printf("%-26s %8.2f\n", name, times[times.size() / 2]);
}

int main()
{
  ClosureRef r;
  Data d;
  opaque(N);
  opaque(WI);
  opaque(d);
  {
    MicrofacetBsdf b{};
    b.N = N;
    b.T = T;
    b.alpha_x = 0.35f;
    b.alpha_y = 0.52f;
    b.ior = 1.5f;
    bsdf_microfacet_ggx_setup(&b);
    opaque(b);
    bench("ggx_eval", [&](int i) __attribute__((noinline)) {
      float pdf = 0;
      const auto f = bsdf_microfacet_ggx_eval(r.kg, SC(b), WI, d.wo[i], &pdf);
      return f.y + pdf;
    });
    bench("ggx_sample", [&](int i) __attribute__((noinline)) {
      float pdf = 0, eta;
      float2 rough;
      float3 f = zero_float3(), wo = zero_float3();
      const int label = bsdf_microfacet_ggx_sample(r.kg, SC(b), N, WI, d.rand[i], &f, &wo, &pdf, &rough, &eta);
      return label ? f.y + pdf + wo.x : 0.0f;
    });
    bench("math_sine", [&](int i) __attribute__((noinline)) {
      return svm_math(NODE_MATH_SINE, d.wo[i].x, 0, 0);
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    bsdf_sheen_setup(r.kg, sd.get(), one_spectrum(), N, 0.4f);
    ShaderClosure *sc = &sd->closure[0];
    bench("sheen_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_sheen_eval(sc, WI, d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    bsdf_sheen_setup(r.kg, sd.get(), one_spectrum(), N, 0.4f);
    ShaderClosure *sc = &sd->closure[0];
    bench("sheen_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_sheen_sample(sc, N, WI, d.rand2[i], &f, &wo, &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    VelvetBsdf b;
    b.N = N;
    b.sigma = 0.4f;
    bsdf_ashikhmin_velvet_setup(&b);
    bench("velvet_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_ashikhmin_velvet_eval(SC(b), WI, d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    VelvetBsdf b;
    b.N = N;
    b.sigma = 0.4f;
    bsdf_ashikhmin_velvet_setup(&b);
    bench("velvet_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_ashikhmin_velvet_sample(SC(b), N, WI, d.rand2[i], &f, &wo, &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    MicrofacetBsdf b;
    b.N = N;
    b.T = T;
    b.alpha_x = 0.3f;
    b.alpha_y = 0.1f;
    bsdf_ashikhmin_shirley_setup(&b);
    bench("shirley_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_ashikhmin_shirley_eval(SC(b), WI, d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    MicrofacetBsdf b;
    b.N = N;
    b.T = T;
    b.alpha_x = 0.3f;
    b.alpha_y = 0.1f;
    bsdf_ashikhmin_shirley_setup(&b);
    bench("shirley_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_ashikhmin_shirley_sample(SC(b), N, WI, d.rand2[i], &f, &wo, &pdf, &rough);
      return f.y + pdf + wo.x;
    });
  }
  {
    ToonBsdf b;
    b.N = N;
    b.size = 0.4f;
    b.smooth = 0.2f;
    bsdf_glossy_toon_setup(&b);
    bench("toon_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_glossy_toon_eval(SC(b), WI, d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    ToonBsdf b;
    b.N = N;
    b.size = 0.4f;
    b.smooth = 0.2f;
    bsdf_glossy_toon_setup(&b);
    bench("toon_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_glossy_toon_sample(SC(b), N, WI, d.rand2[i], &f, &wo, &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    BurleyBsdf b;
    b.N = N;
    bsdf_burley_setup(&b, 0.4f);
    bench("burley_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_burley_eval(SC(b), WI, d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    BurleyBsdf b;
    b.N = N;
    bsdf_burley_setup(&b, 0.4f);
    bench("burley_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_burley_sample(SC(b), N, WI, d.rand2[i], &f, &wo, &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    HairBsdf b;
    b.N = N;
    b.T = T;
    b.roughness1 = 0.3f;
    b.roughness2 = 0.4f;
    b.offset = 0.05f;
    bsdf_hair_reflection_setup(&b);
    bench("hair_reflection_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_hair_reflection_eval(SC(b), WI, d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    HairBsdf b;
    b.N = N;
    b.T = T;
    b.roughness1 = 0.3f;
    b.roughness2 = 0.4f;
    b.offset = 0.05f;
    bsdf_hair_reflection_setup(&b);
    bench("hair_reflection_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_hair_reflection_sample(SC(b), N, WI, d.rand2[i], &f, &wo, &pdf, &rough);
      return f.y + pdf + wo.x;
    });
  }
  {
    HairBsdf b;
    b.N = N;
    b.T = T;
    b.roughness1 = 0.3f;
    b.roughness2 = 0.4f;
    b.offset = 0.05f;
    bsdf_hair_reflection_setup(&b);
    bench("hair_transmission_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_hair_transmission_eval(SC(b), WI, d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    HairBsdf b;
    b.N = N;
    b.T = T;
    b.roughness1 = 0.3f;
    b.roughness2 = 0.4f;
    b.offset = 0.05f;
    bsdf_hair_reflection_setup(&b);
    bench("hair_transmission_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_hair_transmission_sample(SC(b), N, WI, d.rand2[i], &f, &wo, &pdf, &rough);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    sd->type = PRIMITIVE_CURVE_RIBBON;
    sd->v = 0.2f;
    sd->dPdu = T;
    ChiangHairBSDF b;
    b.sigma = SIGMA;
    b.v = b.s = 0.3f;
    b.m0_roughness = 1.0f;
    b.alpha = 0.035f;
    b.eta = 1.55f;
    bsdf_hair_chiang_setup(sd.get(), &b);
    bench("chiang_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_hair_chiang_eval(r.kg, sd.get(), SC(b), d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    sd->type = PRIMITIVE_CURVE_RIBBON;
    sd->v = 0.2f;
    sd->dPdu = T;
    ChiangHairBSDF b;
    b.sigma = SIGMA;
    b.v = b.s = 0.3f;
    b.m0_roughness = 1.0f;
    b.alpha = 0.035f;
    b.eta = 1.55f;
    bsdf_hair_chiang_setup(sd.get(), &b);
    bench("chiang_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_hair_chiang_sample(r.kg, SC(b), sd.get(), d.rand[i], &f, &wo, &pdf, &rough);
      return f.y + pdf + wo.x;
    });
  }
  {
    HuangHairExtra x;
    HuangHairBSDF b;
    memset((void *)&x, 0, sizeof(x));
    memset((void *)&b, 0, sizeof(b));
    b.extra = &x;
    x.R = x.TT = x.TRT = 1.0f;
    x.pixel_coverage = 1.0f;
    b.sigma = SIGMA;
    b.roughness = 0.3f;
    b.tilt = 0.035f;
    b.eta = 1.55f;
    b.aspect_ratio = 1.0f;
    b.N = N;
    auto sd = r.surface(N, N, WI);
    sd->type = PRIMITIVE_CURVE_RIBBON;
    sd->v = 0.2f;
    sd->dPdu = T;
    sd->num_closure = 1;
    sd->lcg_state = 5;
    bsdf_hair_huang_setup(sd.get(), &b, 0);
    bench("huang_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_hair_huang_eval(r.kg, sd.get(), SC(b), d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    HuangHairExtra x;
    HuangHairBSDF b;
    memset((void *)&x, 0, sizeof(x));
    memset((void *)&b, 0, sizeof(b));
    b.extra = &x;
    x.R = x.TT = x.TRT = 1.0f;
    x.pixel_coverage = 1.0f;
    b.sigma = SIGMA;
    b.roughness = 0.3f;
    b.tilt = 0.035f;
    b.eta = 1.55f;
    b.aspect_ratio = 1.0f;
    b.N = N;
    auto sd = r.surface(N, N, WI);
    sd->type = PRIMITIVE_CURVE_RIBBON;
    sd->v = 0.2f;
    sd->dPdu = T;
    sd->num_closure = 1;
    sd->lcg_state = 5;
    bsdf_hair_huang_setup(sd.get(), &b, 0);
    bench("huang_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_hair_huang_sample(r.kg, SC(b), sd.get(), d.rand[i], &f, &wo, &pdf, &rough);
      return f.y + pdf + wo.x;
    });
  }
  {
    HuangHairExtra x;
    HuangHairBSDF b;
    memset((void *)&x, 0, sizeof(x));
    memset((void *)&b, 0, sizeof(b));
    b.extra = &x;
    x.R = x.TT = x.TRT = 1.0f;
    x.pixel_coverage = 1.0f;
    b.sigma = SIGMA;
    b.roughness = 0.3f;
    b.tilt = 0.035f;
    b.eta = 1.55f;
    b.aspect_ratio = 0.8f;
    b.N = N;
    auto sd = r.surface(N, N, WI);
    sd->type = PRIMITIVE_CURVE_RIBBON;
    sd->v = 0.2f;
    sd->dPdu = T;
    sd->num_closure = 1;
    sd->lcg_state = 5;
    bsdf_hair_huang_setup(sd.get(), &b, 0);
    bench("huang_ellipse_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = bsdf_hair_huang_eval(r.kg, sd.get(), SC(b), d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    HuangHairExtra x;
    HuangHairBSDF b;
    memset((void *)&x, 0, sizeof(x));
    memset((void *)&b, 0, sizeof(b));
    b.extra = &x;
    x.R = x.TT = x.TRT = 1.0f;
    x.pixel_coverage = 1.0f;
    b.sigma = SIGMA;
    b.roughness = 0.3f;
    b.tilt = 0.035f;
    b.eta = 1.55f;
    b.aspect_ratio = 0.8f;
    b.N = N;
    auto sd = r.surface(N, N, WI);
    sd->type = PRIMITIVE_CURVE_RIBBON;
    sd->v = 0.2f;
    sd->dPdu = T;
    sd->num_closure = 1;
    sd->lcg_state = 5;
    bsdf_hair_huang_setup(sd.get(), &b, 0);
    bench("huang_ellipse_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      bsdf_hair_huang_sample(r.kg, SC(b), sd.get(), d.rand[i], &f, &wo, &pdf, &rough);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    HenyeyGreensteinVolume b;
    b.g = 0.7f;
    volume_henyey_greenstein_setup(&b);
    bench("hg_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = volume_henyey_greenstein_eval(sd.get(), VC(b), d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    HenyeyGreensteinVolume b;
    b.g = 0.7f;
    volume_henyey_greenstein_setup(&b);
    bench("hg_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      volume_henyey_greenstein_sample(sd.get(), VC(b), d.rand2[i], &f, &wo, &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    DraineVolume b;
    b.g = 0.6f;
    b.alpha = 5.0f;
    volume_draine_setup(&b);
    bench("draine_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = volume_draine_eval(sd.get(), VC(b), d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    DraineVolume b;
    b.g = 0.6f;
    b.alpha = 5.0f;
    volume_draine_setup(&b);
    bench("draine_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      volume_draine_sample(sd.get(), VC(b), d.rand2[i], &f, &wo, &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    FournierForandVolume b;
    volume_fournier_forand_setup(&b, 0.1f, 1.33f);
    bench("fournier_forand_eval", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      f = volume_fournier_forand_eval(sd.get(), VC(b), d.wo[i], &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    FournierForandVolume b;
    volume_fournier_forand_setup(&b, 0.1f, 1.33f);
    bench("fournier_forand_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      volume_fournier_forand_sample(sd.get(), VC(b), d.rand2[i], &f, &wo, &pdf);
      return f.y + pdf + wo.x;
    });
  }
  {
    auto sd = r.surface(N, N, WI);
    bench("rayleigh_sample", [&](int i) __attribute__((noinline)) {
      asm volatile("" : : : "memory");
      Spectrum f = zero_spectrum();
      float3 wo = zero_float3();
      float2 rough = zero_float2();
      float pdf = 0.0f;
      volume_rayleigh_sample(sd.get(), d.rand2[i], &f, &wo, &pdf);
      return f.y + pdf + wo.x;
    });
  }
  bench("bssrdf_sample", [&](int i) __attribute__((noinline)) {
    float radius, height;
    bssrdf_sample(SIGMA, d.rand[i].x, &radius, &height);
    return radius;
  });
  bench("bssrdf_setup_skin", [&](int i) __attribute__((noinline)) {
    ShaderData sd;
    sd.num_closure = 0;
    Bssrdf b;
    b.weight = one_spectrum();
    b.radius = SIGMA;
    b.albedo = d.rand[i];
    b.anisotropy = 0.0f;
    b.ior = 1.4f;
    bssrdf_setup(&sd, &b, 0, CLOSURE_BSSRDF_RANDOM_WALK_SKIN_ID);
    return b.radius.x;
  });
}
