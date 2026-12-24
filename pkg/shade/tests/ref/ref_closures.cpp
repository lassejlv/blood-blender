/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "closures_ref.h"

static void sheen(ClosureRef &r)
{
  Table t("sheen");
  for (int i = 0; i < 300; i++) {
    const Case c(r);
    const float roughness = r.param(0.0f, 1.0f);
    auto sd = r.surface(c.n, c.ng, c.wi);
    const Spectrum albedo = bsdf_sheen_setup(r.kg, sd.get(), one_spectrum(), c.n, roughness);
    SheenBsdf b = *(SheenBsdf *)&sd->closure[0];
    c.write(t);
    t << roughness << albedo.x;
    write_result(
        r, t, 0.3f,
        [&](float3 wo, Result &e) { return bsdf_sheen_eval(SC(b), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_sheen_sample(SC(b), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf);
        });
    t.end_row();
  }
}

static void velvet(ClosureRef &r)
{
  Table t("velvet");
  for (int i = 0; i < 300; i++) {
    const Case c(r);
    VelvetBsdf b;
    b.N = c.n;
    b.sigma = r.param(0.0f, 1.0f);
    c.write(t);
    t << b.sigma;
    bsdf_ashikhmin_velvet_setup(&b);
    write_result(
        r, t, 0.3f,
        [&](float3 wo, Result &e) { return bsdf_ashikhmin_velvet_eval(SC(b), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_ashikhmin_velvet_sample(
              SC(b), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf);
        });
    t.end_row();
  }
}

static void shirley(ClosureRef &r)
{
  Table t("ashikhmin_shirley");
  for (int i = 0; i < 400; i++) {
    const Case c(r);
    MicrofacetBsdf b;
    b.N = c.n;
    b.T = r.sphere();
    b.alpha_x = i % 2 ? r.param(0.0f, 1.0f) : sqr(r.uniform());
    b.alpha_y = r.pick(2) ? b.alpha_x : i % 2 ? r.param(0.0f, 1.0f) : sqr(r.uniform());
    c.write(t);
    t << b.T << b.alpha_x << b.alpha_y;
    bsdf_ashikhmin_shirley_setup(&b);
    write_result(
        r, t, 0.3f * max(b.alpha_x, b.alpha_y),
        [&](float3 wo, Result &e) { return bsdf_ashikhmin_shirley_eval(SC(b), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_ashikhmin_shirley_sample(
              SC(b), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf, &s.rough);
        });
    t.end_row();
  }
}

static void toon(ClosureRef &r)
{
  Table t("toon");
  for (int i = 0; i < 300; i++) {
    const Case c(r);
    ToonBsdf b;
    b.N = c.n;
    b.size = r.param(0.0f, 1.0f);
    b.smooth = r.param(0.0f, 1.0f);
    c.write(t);
    t << b.size << b.smooth;
    bsdf_diffuse_toon_setup(&b);
    write_result(
        r, t, 0.3f,
        [&](float3 wo, Result &e) { return bsdf_diffuse_toon_eval(SC(b), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_diffuse_toon_sample(
              SC(b), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf);
        });
    write_result(
        r, t, 0.3f,
        [&](float3 wo, Result &e) { return bsdf_glossy_toon_eval(SC(b), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_glossy_toon_sample(
              SC(b), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf);
        });
    t.end_row();
  }
}

static void burley(ClosureRef &r)
{
  Table t("burley_diffuse");
  for (int i = 0; i < 300; i++) {
    const Case c(r);
    BurleyBsdf b;
    b.N = c.n;
    const float roughness = r.param(0.0f, 1.0f);
    c.write(t);
    t << roughness;
    bsdf_burley_setup(&b, roughness);
    write_result(
        r, t, 0.3f, [&](float3 wo, Result &e) { return bsdf_burley_eval(SC(b), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_burley_sample(SC(b), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf);
        });
    t.end_row();
  }
}

static void ramps(ClosureRef &r)
{
  Table t("ramp");
  for (int i = 0; i < 200; i++) {
    const Case c(r);
    float3 colors[8];
    c.write(t);
    for (float3 &color : colors) {
      color = r.cube();
      t << color;
    }
    DiffuseRampBsdf d;
    d.N = c.n;
    d.colors = colors;
    bsdf_diffuse_ramp_setup(&d);
    PhongRampBsdf p;
    p.N = c.n;
    p.colors = colors;
    p.exponent = r.pick(2) ? r.param(0.0f, 10.0f) : r.uniform(0.0f, 1000.0f);
    t << p.exponent;
    bsdf_phong_ramp_setup(&p);
    write_result(
        r, t, 0.3f,
        [&](float3 wo, Result &e) { return bsdf_diffuse_ramp_eval(SC(d), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_diffuse_ramp_sample(
              SC(d), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf);
        });
    write_result(
        r, t, 0.3f / (1.0f + 0.1f * p.exponent),
        [&](float3 wo, Result &e) { return bsdf_phong_ramp_eval(SC(p), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_phong_ramp_sample(
              SC(p), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf, &s.rough);
        });
    t.end_row();
  }
}

static void hair(ClosureRef &r)
{
  Table t("hair");
  for (int i = 0; i < 300; i++) {
    const Case c(r);
    HairBsdf b;
    b.N = c.n;
    b.T = r.sphere();
    if (r.pick(8) == 0) {
      /* Looking almost along the hair. */
      b.T = normalize(c.wi + 0.01f * r.sphere());
    }
    b.roughness1 = r.param(0.0f, 1.0f);
    b.roughness2 = r.param(0.0f, 1.0f);
    b.offset = r.pick(3) ? r.uniform(-0.3f, 0.3f) : r.uniform(-M_PI_2_F, M_PI_2_F);
    c.write(t);
    t << b.T << b.roughness1 << b.roughness2 << b.offset;
    bsdf_hair_reflection_setup(&b);
    write_result(
        r, t, 0.3f,
        [&](float3 wo, Result &e) { return bsdf_hair_reflection_eval(SC(b), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_hair_reflection_sample(
              SC(b), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf, &s.rough);
        });
    write_result(
        r, t, 0.3f,
        [&](float3 wo, Result &e) { return bsdf_hair_transmission_eval(SC(b), c.wi, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_hair_transmission_sample(
              SC(b), c.ng, c.wi, make_float2(c.rand), &s.f, &s.wo, &s.pdf, &s.rough);
        });
    t.end_row();
  }
}

static SVMInputFloat in(const float v)
{
  return {__float_as_uint(v)};
}
static SVMInputFloat3 in(const float3 v)
{
  return {in(v.x), in(v.y), in(v.z)};
}

/* Fills in a Principled Hair node, writes it to the table and returns the ShaderData after the
 * SVM has made its closure. */
static std::unique_ptr<ShaderData> hair_node(ClosureRef &r, Table &t, const Case &c, const bool huang)
{
  SVMNodePrincipledHairBsdfData d;
  memset(&d, 0, sizeof(d));
  const int parametrization = r.pick(3);
  const NodePrincipledHairParametrization kinds[3] = {NODE_PRINCIPLED_HAIR_REFLECTANCE,
                                                      NODE_PRINCIPLED_HAIR_PIGMENT_CONCENTRATION,
                                                      NODE_PRINCIPLED_HAIR_DIRECT_ABSORPTION};
  d.parametrization = kinds[parametrization];
  const float3 color = r.pick(6) ? 0.001f + 0.998f * r.cube() : r.pick(2) ? one_float3() : zero_float3();
  const float3 tint = r.pick(3) ? one_float3() : 0.01f + 0.99f * r.cube();
  const float3 absorption = r.pick(5) ? 3.0f * r.cube() : r.pick(2) ? zero_float3() : 50.0f * r.cube();
  const float melanin = r.param(0.0f, 1.0f), redness = r.inner(0.0f, 1.0f);
  const float roughness = r.param(0.0f, 1.0f), radial = r.param(0.0f, 1.0f);
  const float coat = r.param(0.0f, 1.0f), ior = r.pick(6) ? r.uniform(1.1f, 2.0f) : 1.55f;
  const float offset = r.pick(4) ? r.uniform(-0.2f, 0.2f) : 0.0f;
  const float random = r.inner(0.0f, 1.0f), random_color = r.param(0.0f, 1.0f);
  const float random_roughness = r.pick(2) ? 0.0f : r.inner(0.0f, 1.0f);
  const float R = r.inner(0.0f, 1.0f), TT = r.inner(0.0f, 1.0f), TRT = r.inner(0.0f, 1.0f);
  d.color = in(color);
  d.tint = in(tint);
  d.absorption_coefficient = in(absorption);
  d.melanin = in(melanin);
  d.melanin_redness = in(redness);
  d.roughness = in(roughness);
  d.radial_roughness = in(radial);
  d.coat = in(coat);
  d.ior = in(ior);
  d.offset = in(offset);
  d.random = in(random);
  d.random_color = in(random_color);
  d.random_roughness = in(random_roughness);
  d.aspect_ratio = in(1.0f);
  d.R = in(R);
  d.TT = in(TT);
  d.TRT = in(TRT);
  auto sd = r.surface(c.n, c.ng, c.wi);
  sd->object = OBJECT_NONE;
  const int shape = r.pick(3);
  sd->type = shape == 0 ? PRIMITIVE_TRIANGLE : shape == 1 ? PRIMITIVE_CURVE_THICK : PRIMITIVE_CURVE_RIBBON;
  sd->v = r.uniform(-1.0f, 1.0f);
  /* On a round hair the normal is at right angles to the tangent. */
  sd->dPdu = r.uniform(0.1f, 3.0f) * normalize(cross(c.n, r.sphere()));
  if (r.pick(10) == 0) {
    sd->dPdu = zero_float3();
  }
  t << sd->dPdu << sd->v << float(shape);
  t << float(parametrization) << color << tint << absorption << melanin << redness << roughness << radial;
  t << coat << ior << offset << random << random_color << random_roughness << R << TT << TRT;
  memcpy(r.svm, &d, sizeof(d));
  SVMNodeClosureBsdf node;
  memset(&node, 0, sizeof(node));
  node.closure_type = huang ? CLOSURE_BSDF_HAIR_HUANG_ID : CLOSURE_BSDF_HAIR_CHIANG_ID;
  node.mix_weight_offset = SVM_STACK_INVALID;
  float stack[SVM_STACK_SIZE] = {};
  svm_node_closure_bsdf<KERNEL_FEATURE_NODE_MASK_SURFACE, SHADER_TYPE_SURFACE>(
      r.kg, sd.get(), stack, one_spectrum(), node, PathRayVisibility(0), 0, 0);
  return sd;
}

static void chiang(ClosureRef &r)
{
  Table t("hair_chiang");
  for (int i = 0; i < 300; i++) {
    const Case c(r);
    /* A normal along the ray, not a tilted one: the ray hits the hair at `n`. */
    c.write(t);
    auto sd = hair_node(r, t, c, false);
    ShaderClosure *sc = &sd->closure[0];
    ChiangHairBSDF *b = (ChiangHairBSDF *)sc;
    t << b->sigma << b->v << b->s << b->m0_roughness << b->h;
    t << bsdf_hair_chiang_albedo(sd.get(), sc);
    write_result(
        r, t, 0.3f,
        [&](float3 wo, Result &e) { return bsdf_hair_chiang_eval(r.kg, sd.get(), sc, wo, &e.pdf); },
        [&](Result &s) {
          return bsdf_hair_chiang_sample(
              r.kg, sc, sd.get(), c.rand, &s.f, &s.wo, &s.pdf, &s.rough);
        });
    t.end_row();
  }
}

/* Writes the lcg state in two halves, which a float holds exactly. */
static void write_state(Table &t, const uint state)
{
  t << float(state >> 16) << float(state & 0xffff);
}

static void write_huang(ClosureRef &r, Table &t, const Case &c, ShaderData *sd, const ShaderClosure *sc)
{
  const uint seed = r.rng() >> 8;
  t << float(seed);
  uint after_sample = 0, after_eval = 0;
  write_result(
      r, t, 0.3f,
      [&](float3 wo, Result &e) {
        sd->lcg_state = seed;
        const float3 f = bsdf_hair_huang_eval(r.kg, sd, sc, wo, &e.pdf);
        after_eval = sd->lcg_state;
        return f;
      },
      [&](Result &s) {
        sd->lcg_state = seed;
        const int label = bsdf_hair_huang_sample(
            r.kg, sc, sd, c.rand, &s.f, &s.wo, &s.pdf, &s.rough);
        after_sample = sd->lcg_state;
        return label;
      });
  write_state(t, after_eval);
  write_state(t, after_sample);
}

static void huang(ClosureRef &r)
{
  Table t("hair_huang");
  for (int i = 0; i < 300; i++) {
    const Case c(r);
    HuangHairExtra extra;
    HuangHairBSDF b;
    memset((void *)&extra, 0, sizeof(extra));
    memset((void *)&b, 0, sizeof(b));
    b.extra = &extra;
    extra.R = r.inner(0.0f, 1.0f);
    extra.TT = r.inner(0.0f, 1.0f);
    extra.TRT = r.inner(0.0f, 1.0f);
    extra.pixel_coverage = r.pick(3) ? 1.0f : r.uniform(0.0f, 1.5f);
    b.sigma = r.pick(5) ? 3.0f * r.cube() : r.pick(2) ? zero_float3() : 50.0f * r.cube();
    b.roughness = r.pick(8) ? r.uniform(0.02f, 1.0f) : r.param(0.0f, 1.0f);
    b.tilt = r.pick(4) ? r.uniform(-0.2f, 0.2f) : 0.0f;
    b.eta = r.pick(6) ? r.uniform(1.1f, 2.0f) : r.uniform(0.6f, 0.95f);
    const int k = r.pick(4);
    b.aspect_ratio = k == 0 ? 1.0f : k == 1 ? r.uniform(1.0f, 3.0f) : r.uniform(0.1f, 1.0f);
    b.N = r.sphere();
    auto sd = r.surface(c.n, c.ng, c.wi);
    const int shape = r.pick(3);
    sd->type = shape == 0 ? PRIMITIVE_TRIANGLE : shape == 1 ? PRIMITIVE_CURVE_THICK : PRIMITIVE_CURVE_RIBBON;
    sd->v = r.uniform(-1.0f, 1.0f);
    sd->dPdu = r.uniform(0.1f, 3.0f) * normalize(cross(c.n, r.sphere()));
    if (r.pick(20) == 0) {
      sd->dPdu = normalize(c.wi + 0.02f * r.sphere());
    }
    c.write(t);
    t << sd->dPdu << sd->v << float(shape) << b.N;
    t << extra.R << extra.TT << extra.TRT << extra.pixel_coverage;
    t << b.sigma << b.roughness << b.tilt << b.eta << b.aspect_ratio;
    sd->num_closure = 1;
    sd->num_closure_left -= 2;
    b.weight = one_spectrum();
    const int flag = bsdf_hair_huang_setup(sd.get(), &b, 0);
    t << float(flag != 0);
    t << b.N << extra.Y << extra.Z << b.h << extra.radius;
    if (flag == 0) {
      /* Transparent: the closure is gone. */
      for (int j = 0; j < 3 + 1 + 17 + 4; j++) {
        t << 0.0f;
      }
    }
    else {
      t << bsdf_hair_huang_albedo(sd.get(), SC(b));
      write_huang(r, t, c, sd.get(), SC(b));
    }
    t.end_row();
  }
}

static void huang_node(ClosureRef &r)
{
  Table t("hair_huang_node");
  for (int i = 0; i < 100; i++) {
    const Case c(r);
    c.write(t);
    auto sd = hair_node(r, t, c, true);
    const bool made = sd->num_closure == 1 && sd->closure[0].type == CLOSURE_BSDF_HAIR_HUANG_ID;
    const HuangHairBSDF *b = (const HuangHairBSDF *)&sd->closure[0];
    t << float(made ? 2 : sd->num_closure == 1 ? 1 : 0);
    if (made) {
      t << b->sigma << b->roughness << b->tilt << b->eta << b->h;
      t << b->extra->R << b->extra->TT << b->extra->TRT << b->extra->pixel_coverage << b->N;
    }
    else {
      for (int j = 0; j < 14; j++) {
        t << 0.0f;
      }
    }
    t.end_row();
  }
}

/* The light Huang's model gives back, by integrating the value and by sampling: they differ, so
 * the port has to differ alike. Mean and standard error of each. */
static void huang_energy(ClosureRef &r)
{
  Table t("hair_huang_energy");
  const float3 n = make_float3(0.0f, 0.6f, 0.8f);
  for (int i = 0; i < 24; i++) {
    const float3 wi = normalize(i & 1 ? make_float3(-0.9659f, 0.1553f, 0.2071f) :
                                        make_float3(0.4226f, 0.5438f, 0.7250f));
    HuangHairExtra extra;
    HuangHairBSDF b;
    memset((void *)&extra, 0, sizeof(extra));
    memset((void *)&b, 0, sizeof(b));
    b.extra = &extra;
    extra.R = extra.TT = extra.TRT = 1.0f;
    extra.pixel_coverage = i & 16 ? 0.3f : 1.0f;
    const float sigma = i & 8 ? 1.0f : 0.0f;
    b.sigma = make_float3(sigma);
    b.roughness = i & 2 ? 0.6f : 0.3f;
    b.tilt = 0.03f;
    b.eta = 1.55f;
    b.aspect_ratio = i & 4 ? 0.6f : 1.0f;
    b.N = n;
    b.weight = one_spectrum();
    auto sd = r.surface(n, n, wi);
    sd->type = PRIMITIVE_CURVE_RIBBON;
    sd->v = 0.2f;
    sd->dPdu = make_float3(1.0f, 0.0f, 0.0f);
    sd->num_closure = 1;
    sd->lcg_state = 5;
    t << wi << n << b.sigma.x << b.roughness << b.tilt << b.eta << b.aspect_ratio << sd->v;
    t << extra.pixel_coverage;
    bsdf_hair_huang_setup(sd.get(), &b, 0);
    double sum[2] = {}, sum2[2] = {};
    const int count = 400000;
    for (int j = 0; j < count; j++) {
      float pdf;
      const float x = average(bsdf_hair_huang_eval(r.kg, sd.get(), SC(b), r.sphere(), &pdf)) *
                      M_4PI_F;
      sum[0] += x;
      sum2[0] += double(x) * x;
      Result s;
      const float3 rand = r.cube();
      if (bsdf_hair_huang_sample(r.kg, SC(b), sd.get(), rand, &s.f, &s.wo, &s.pdf, &s.rough)) {
        const float y = average(s.f) / s.pdf;
        sum[1] += y;
        sum2[1] += double(y) * y;
      }
    }
    for (int k = 0; k < 2; k++) {
      const double mean = sum[k] / count;
      t << float(mean) << float(sqrt((sum2[k] / count - mean * mean) / count));
    }
    t.end_row();
  }
}

static void subsurface(ClosureRef &r)
{
  Table t("bssrdf");
  const ClosureType types[4] = {CLOSURE_BSSRDF_BURLEY_ID,
                                CLOSURE_BSSRDF_RANDOM_WALK_ID,
                                CLOSURE_BSSRDF_RANDOM_WALK_LEGACY_ID,
                                CLOSURE_BSSRDF_RANDOM_WALK_SKIN_ID};
  for (int i = 0; i < 400; i++) {
    const int method = i % 4;
    const float3 n = r.sphere();
    auto sd = r.surface(n, n, n);
    const float3 weight = 0.05f + r.cube();
    ccl_private Bssrdf *b = bssrdf_alloc(sd.get(), weight);
    b->N = n;
    b->radius = make_float3(r.inner(0.0f, 1.0f), r.inner(0.0f, 1.0f), r.inner(0.0f, 1.0f));
    if (r.pick(4) == 0) {
      b->radius = b->radius * 1e-8f;
    }
    else if (r.pick(4) == 0) {
      b->radius = b->radius * 1000.0f;
    }
    b->albedo = make_float3(r.inner(0.0f, 1.0f), r.inner(0.0f, 1.0f), r.inner(0.0f, 1.0f));
    b->anisotropy = r.param(-1.0f, 1.0f);
    if (method >= 2) {
      b->anisotropy = r.param(0.0f, 1.0f);
    }
    b->ior = r.param(1.01f, 3.8f);
    b->alpha = r.inner(0.0f, 1.0f);
    const bool after_diffuse = r.pick(6) == 0;
    const float xi = r.random_number();
    const float distance = r.uniform();
    t << float(method) << weight << b->radius << b->albedo << b->anisotropy << b->ior << b->alpha;
    t << float(after_diffuse) << xi << distance;
    bssrdf_setup(sd.get(), b, after_diffuse ? PATH_RAY_DIFFUSE_ANCESTOR : 0, types[method]);
    const bool scatters = b->type != CLOSURE_NONE_ID;
    t << float(scatters) << b->sample_weight;
    t << (sd->num_closure > 1 ? sd->closure[1].weight : zero_spectrum());
    if (!scatters) {
      for (int j = 0; j < 9 + 6 + 9 + 3; j++) {
        t << 0.0f;
      }
      t.end_row();
      continue;
    }
    t << b->weight << b->radius << b->anisotropy << b->ior << b->alpha;
    float radius, height;
    bssrdf_sample(b->radius, xi, &radius, &height);
    t << radius << height << bssrdf_eval(b->radius, radius) << bssrdf_pdf(b->radius, radius);
    Spectrum sigma_t, alpha, throughput = weight;
    subsurface_random_walk_coefficients(b->albedo,
                                        b->radius,
                                        b->anisotropy,
                                        types[method] == CLOSURE_BSSRDF_RANDOM_WALK_ID,
                                        &sigma_t,
                                        &alpha,
                                        &throughput);
    t << sigma_t << alpha << throughput;
    Bssrdf fit = *b;
    bssrdf_burley_setup(&fit);
    t << fit.radius;
    t.end_row();
  }
}

static void phase(ClosureRef &r)
{
  Table t("phase");
  const ClosureType types[4] = {CLOSURE_VOLUME_HENYEY_GREENSTEIN_ID,
                                CLOSURE_VOLUME_RAYLEIGH_ID,
                                CLOSURE_VOLUME_DRAINE_ID,
                                CLOSURE_VOLUME_FOURNIER_FORAND_ID};
  for (int i = 0; i < 600; i++) {
    const int kind = i % 4;
    const Case c(r);
    auto sd = r.surface(c.n, c.n, c.wi);
    float param1 = 0.0f, param2 = 0.0f;
    if (kind == 0) {
      param1 = r.pick(6) ? r.param(-1.0f, 1.0f) : r.uniform(-2e-3f, 2e-3f);
    }
    else if (kind == 2) {
      param1 = r.pick(6) ? r.param(-1.0f, 1.0f) : r.uniform(-2e-2f, 2e-2f);
      param2 = r.pick(3) ? r.uniform(0.0f, 1.0f) : r.pick(2) ? 1.0f : r.uniform(0.0f, 250.0f);
    }
    else if (kind == 3) {
      param1 = r.pick(5) ? r.uniform(1.01f, 1.6f) : r.uniform(1.0f, 2.0f);
      param2 = r.pick(5) ? r.uniform(0.001f, 0.1f) : r.inner(0.001f, 0.5f);
    }
    SVMNodeClosureVolume node;
    memset(&node, 0, sizeof(node));
    node.closure_type = types[kind];
    node.density = in(1.0f);
    node.param1 = in(param1);
    node.param_extra = in(param2);
    node.mix_weight_offset = SVM_STACK_INVALID;
    float stack[SVM_STACK_SIZE] = {};
    sd->object = OBJECT_NONE;
    svm_node_closure_volume<SHADER_TYPE_VOLUME>(r.kg, sd.get(), stack, one_spectrum(), node);
    const ShaderVolumeClosure *svc = (ShaderVolumeClosure *)&sd->closure[0];
    c.write(t);
    t << float(kind) << param1 << param2 << volume_phase_get_g(svc);
    write_result(
        r, t, 0.3f,
        [&](float3 wo, Result &e) { return volume_phase_eval(sd.get(), svc, wo, &e.pdf); },
        [&](Result &s) {
          return volume_phase_sample(sd.get(), svc, make_float2(c.rand), &s.f, &s.wo, &s.pdf);
        });
    t.end_row();
  }
}

static void volume_nodes(ClosureRef &r)
{
  Table t("volume_node");
  for (int i = 0; i < 200; i++) {
    const float3 color = r.pick(5) ? r.cube() : r.pick(2) ? one_float3() : zero_float3();
    const float density = r.param(0.0f, 10.0f);
    /* Diameters around the seams of the fit at 0.1, 1.5 and 5. */
    const int k = r.pick(5);
    const float diameter = k == 0 ? r.uniform(-0.1f, 0.12f) : k == 1 ? r.uniform(0.1f, 1.5f) : k == 2 ? r.uniform(1.4f, 5.0f) : k == 3 ? r.uniform(5.0f, 50.0f) : r.pick(2) ? 0.1f : 1.5f;
    float stack[SVM_STACK_SIZE] = {};
    SVMNodeClosureVolume node;
    memset(&node, 0, sizeof(node));
    node.density = in(density);
    node.param1 = in(diameter);
    node.mix_weight_offset = SVM_STACK_INVALID;
    t << color << density << diameter;
    auto sd = r.surface(zero_float3(), zero_float3(), zero_float3());
    sd->object = OBJECT_NONE;
    sd->runtime_flag = SR_IS_VOLUME_SHADER_EVAL;
    node.closure_type = CLOSURE_VOLUME_ABSORPTION_ID;
    svm_node_closure_volume<SHADER_TYPE_VOLUME>(r.kg, sd.get(), stack, color, node);
    t << sd->closure_transparent_extinction;
    sd = r.surface(zero_float3(), zero_float3(), zero_float3());
    sd->object = OBJECT_NONE;
    sd->runtime_flag = SR_IS_VOLUME_SHADER_EVAL;
    node.closure_type = CLOSURE_VOLUME_MIE_ID;
    svm_node_closure_volume<SHADER_TYPE_VOLUME>(r.kg, sd.get(), stack, color, node);
    t << sd->closure_transparent_extinction;
    /* Closures without weight are not made; their weight is what the table needs then. */
    float3 weights[2] = {zero_float3(), zero_float3()};
    for (int j = 0; j < sd->num_closure; j++) {
      const bool draine = sd->closure[j].type == CLOSURE_VOLUME_DRAINE_ID;
      weights[draine] = sd->closure[j].weight;
    }
    float g_hg, g_d, alpha, mixture;
    phase_mie_fitted_parameters(diameter, &g_hg, &g_d, &alpha, &mixture);
    HenyeyGreensteinVolume hg;
    hg.g = g_hg;
    volume_henyey_greenstein_setup(&hg);
    DraineVolume draine;
    draine.g = g_d;
    draine.alpha = alpha;
    volume_draine_setup(&draine);
    t << weights[0] << weights[1] << hg.g << draine.g << draine.alpha << mixture;

    SVMNodePrincipledVolume p;
    memset(&p, 0, sizeof(p));
    const float3 absorption = r.pick(4) ? r.cube() : zero_float3();
    p.absorption_color = in(absorption);
    p.density = in(density);
    p.mix_weight_offset = SVM_STACK_INVALID;
    sd = r.surface(zero_float3(), zero_float3(), zero_float3());
    sd->object = OBJECT_NONE;
    sd->runtime_flag = SR_IS_VOLUME_SHADER_EVAL;
    svm_node_principled_volume<SHADER_TYPE_VOLUME>(
        r.kg, sd.get(), stack, color, p, PathRayVisibility(0), 0);
    t << absorption << (sd->num_closure ? sd->closure[0].weight : zero_spectrum());
    t << sd->closure_transparent_extinction;

    const float3 throughput = r.pick(4) ? r.cube() : r.pick(2) ? zero_float3() : 1e-42f * r.cube();
    const float distance = r.uniform(0.0f, 3.0f), rand = r.random_number();
    float reused = rand;
    Spectrum pdf;
    const int channel = volume_sample_channel(color, throughput, &reused, &pdf);
    t << throughput << rand << float(channel) << reused << pdf;
    t << distance << volume_color_transmittance(color, distance);
    t.end_row();
  }
}

int main()
{
  ClosureRef r;
  sheen(r);
  velvet(r);
  shirley(r);
  toon(r);
  burley(r);
  ramps(r);
  hair(r);
  chiang(r);
  huang(r);
  huang_node(r);
  subsurface(r);
  phase(r);
  volume_nodes(r);
  huang_energy(r);
}
