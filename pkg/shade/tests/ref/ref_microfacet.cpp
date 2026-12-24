/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Every microfacet closure with every Fresnel model: setup, evaluation, sampling, albedo. */
#include "cycles_ref.h"

int main()
{
  Ref r;
  Table t("microfacet");
  const float rough[] = {0.0f, 0.02f, 0.1f, 0.3f, 0.5f, 0.8f, 1.0f};
  const float iors[] = {1.0f, 1.05f, 1.33f, 1.5f, 2.4f, 0.75f, 0.5f, 1.00005f};
  for (int i = 0; i < 1800; i++) {
    const float3 n = r.sphere();
    const float3 ng = normalize(n + 0.2f * r.sphere());
    float3 wi = r.hemisphere(n);
    if (i % 11 == 0) {
      wi = normalize(wi - 0.98f * dot(wi, n) * n);
    }
    if (i % 53 == 0) {
      wi = n;
    }
    const float3 rand = r.cube();
    const float3 T = r.sphere();
    const int lobes = i % 4;
    const bool beckmann = lobes != 3 && (i / 4) % 3 == 2;
    int kind = (i / 12) % 6; /* None, Dielectric, DielectricTint, Conductor, Schlick, F82 */
    const float a = rough[r.rng() % 7];
    const bool aniso = r.rng() % 3 == 0;
    float ax = r.rng() % 2 ? a * a : r.uniform(), ay = aniso ? r.uniform() : ax;
    float ior = r.rng() % 2 ? iors[r.rng() % 8] : r.uniform(0.4f, 3.0f);
    const FresnelThinFilm film = {r.rng() % 2 ? 0.0f : (r.rng() % 4 ? r.uniform(1.0f, 1500.0f) : r.uniform(0.1f, 1.5f)),
                                  r.uniform(1.0f, 2.2f)};
    float3 fa = r.cube(), fb = r.cube(), tr = r.cube(), tt = r.cube();
    float exponent = r.rng() % 2 ? -ior : r.uniform(0.5f, 8.0f);
    bool preserve = r.rng() % 2;
    if (lobes == 1) {
      kind = 0; /* refraction carries no Fresnel model in Cycles */
      preserve = false;
    }
    if (lobes == 2 && (kind == 3 || kind == 5 || kind == 0)) {
      kind = 4;
    }
    if (lobes == 3) {
      kind = 0;
      preserve = true;
      ior = 1.0f;
    }
    if (kind == 1 || kind == 0) {
      preserve = preserve && lobes != 1;
    }
    if (beckmann) {
      preserve = false;
    }
    if (kind == 3) {
      fa = fa * 3.0f;
      fb = fb * 5.0f;
    }
    if (kind == 4) {
      if (film.thickness > 0.1f) {
        exponent = -ior;
      }
      if (exponent < 0.0f) {
        fb = one_float3();
        fa = fa * F0_from_ior(ior);
      }
      if (lobes == 0) {
        tt = zero_float3();
      }
    }
    if (kind == 2) {
      if (lobes == 0) {
        tt = zero_float3();
      }
    }
    if (kind == 5 && i % 5 == 0) {
      fb = one_float3();
    }
    const float3 wo = (r.rng() % 2) ? r.sphere() : normalize(2.0f * dot(n, wi) * n - wi + 0.4f * r.sphere());

    auto sd = r.surface(n, ng, wi);
    MicrofacetBsdf *b = (MicrofacetBsdf *)bsdf_alloc(sd.get(), sizeof(MicrofacetBsdf), one_float3());
    b->N = lobes == 3 ? -n : n;
    b->T = T;
    b->alpha_x = ax;
    b->alpha_y = ay;
    b->ior = ior;
    b->energy_scale = 1.0f;
    FresnelConductor conductor;
    FresnelF82Tint f82;
    FresnelGeneralizedSchlick schlick;
    FresnelDielectricTint tint;
    if (kind == 2) {
      tint.thin_film = film;
      tint.tint = {tr, tt};
      bsdf_dielectric_tint_setup(r.kg, b, sd.get(), &tint, beckmann, preserve);
    }
    else {
      if (lobes == 0) {
        beckmann ? bsdf_microfacet_beckmann_setup(b) : bsdf_microfacet_ggx_setup(b);
      }
      else if (lobes == 1) {
        beckmann ? bsdf_microfacet_beckmann_refraction_setup(b) :
                   bsdf_microfacet_ggx_refraction_setup(b);
      }
      else if (lobes == 2) {
        beckmann ? bsdf_microfacet_beckmann_glass_setup(b) : bsdf_microfacet_ggx_glass_setup(b);
      }
      else {
        bsdf_microfacet_ggx_setup(b);
        b->type = CLOSURE_BSDF_THIN_GLASS_TRANSMISSION_ID;
        bsdf_microfacet_setup_fresnel_constant(r.kg, b, reflect(wi, n), fa);
      }
      if (lobes == 0 && kind == 0 && preserve) {
        bsdf_microfacet_setup_fresnel_constant(r.kg, b, wi, fa);
      }
      if (kind == 1 && lobes != 1) {
        if (preserve) {
          bsdf_microfacet_setup_fresnel_dielectric(r.kg, b, wi);
        }
        else {
          kind = lobes == 2 ? 1 : 0;
        }
      }
      if (kind == 3) {
        conductor.thin_film = film;
        conductor.ior = {fa, fb};
        bsdf_microfacet_setup_fresnel_conductor(r.kg, b, wi, &conductor, preserve);
      }
      if (kind == 4) {
        schlick.thin_film = film;
        schlick.tint = {tr, tt};
        schlick.f0 = fa;
        schlick.f90 = fb;
        schlick.exponent = exponent;
        bsdf_microfacet_setup_fresnel_generalized_schlick(r.kg, b, wi, &schlick, preserve);
      }
      if (kind == 5) {
        f82.thin_film = film;
        f82.f0 = fa;
        bsdf_microfacet_setup_fresnel_f82_tint(r.kg, b, wi, &f82, fb, preserve);
      }
    }
    ShaderClosure *sc = (ShaderClosure *)b;
    t << b->N << ng << wi << wo << rand << T;
    t << float(lobes) << float(beckmann) << float(kind) << float(preserve) << ax << ay << ior;
    t << film.thickness << film.ior << fa << fb << tr << tt << exponent;
    t << b->weight << b->sample_weight << b->energy_scale;
    float pdf = 0.0f, eta = 1.0f;
    float2 ro = one_float2();
    float3 f = bsdf_eval(r.kg, sd.get(), sc, wo, &pdf), dir = zero_float3();
    t << f << pdf;
    const int label = bsdf_sample(r.kg, sd.get(), sc, rand, &f, &dir, &pdf, &ro, &eta);
    if (label == LABEL_NONE) {
      f = dir = zero_float3();
      pdf = 0.0f;
      ro = one_float2();
      eta = 1.0f;
    }
    t << float(label) << f << dir << pdf << ro << eta;
    t << bsdf_albedo(r.kg, sd.get(), sc, true, false) << bsdf_albedo(r.kg, sd.get(), sc, false, true);
    t.end_row();
  }

  Table g("thin_glass");
  for (int i = 0; i < 200; i++) {
    const float3 tr = r.cube(), tt = r.cube();
    const FresnelThinFilm film = {i % 2 ? r.uniform(0.1f, 1200.0f) : 0.0f, r.uniform(1.0f, 2.0f)};
    const float ior = r.uniform(1.0f, 2.5f), c = r.uniform(0.01f, 1.0f);
    const FresnelCoeff f = bsdf_thin_glass_fresnel(r.kg, i % 7 != 0, i % 5 != 0, {tr, tt}, film, ior, c);
    g << float(i % 7 != 0) << float(i % 5 != 0) << tr << tt << film.thickness << film.ior << ior << c;
    g << f.reflectance << f.transmittance << bsdf_thin_glass_transmission_alpha(c, ior);
    g.end_row();
  }

  Table o("oren_nayar");
  for (int i = 0; i < 300; i++) {
    const float3 n = r.sphere(), wi = r.hemisphere(n), wo = r.sphere();
    const float3 ng = normalize(n + 0.3f * r.sphere());
    const float3 color = 1.2f * r.cube();
    const float roughness = i % 9 ? r.uniform() : 1.0f;
    const float2 rand = r.square();
    auto sd = r.surface(n, ng, wi);
    bsdf_thin_subsurface_setup(sd.get(), n, one_float3(), 0.0f, roughness, color);
    o << n << ng << wi << wo << rand << roughness << color;
    for (int k = 0; k < 2; k++) {
      float pdf, eta;
      float2 ro;
      float3 f = bsdf_eval(r.kg, sd.get(), &sd->closure[k], wo, &pdf), dir;
      o << f << pdf;
      const int label = bsdf_sample(r.kg, sd.get(), &sd->closure[k], make_float3(rand.x, rand.y, 0.5f), &f, &dir, &pdf, &ro, &eta);
      o << float(label) << f << dir << pdf;
    }
    o.end_row();
  }

  Table v("valid_reflection");
  for (int i = 0; i < 200; i++) {
    const float3 ng = r.sphere(), wi = r.hemisphere(ng), n = normalize(ng + 0.95f * r.sphere());
    v << ng << wi << n << ensure_valid_specular_reflection(ng, wi, n);
    v.end_row();
  }
}
