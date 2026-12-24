/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Run after gen_graphs.py. A Combined pass contains light from random-walk exits, even with
 * max_bounces=0. Query the same Cycles shader at the entry point, before tracing that walk. */
#include "closures_ref.h"
#include <fstream>

static SVMInputFloat input(float x) { return {__float_as_uint(x)}; }
static SVMInputFloat3 input(float3 x) { return {input(x.x), input(x.y), input(x.z)}; }

static std::vector<float> load(const char *name)
{
  std::ifstream file(std::string(getenv("SHADE_DATA")) + "/" + name + ".tab", std::ios::binary);
  uint32_t h[3];
  if (!file.read((char *)h, sizeof(h))) std::abort();
  std::vector<float> data(h[1] * h[2]);
  if (!file.read((char *)data.data(), data.size() * sizeof(float))) std::abort();
  return data;
}

static float3 vector_at(const float *v) { return make_float3(v[0], v[1], v[2]); }

static void skin(ClosureRef &r)
{
  const auto context = load("graph_context"), points = load("graph_points_flat");
  const float3 sun = vector_at(&context[40]);
  Table t("graph_principled_sss");
  for (size_t i = 0; i < points.size(); i += 65) {
    const float *p = &points[i];
    auto sd = r.surface(vector_at(p + 3), vector_at(p + 6), make_float3(0, 0, 1));
    if (p[12]) sd->runtime_flag |= SR_BACKFACING;
    SVMNodePrincipledBsdfData d{};
    d.distribution = CLOSURE_BSDF_MICROFACET_MULTI_GGX_GLASS_ID;
    d.ior = input(1.5f);
    d.roughness = input(0.6f);
    d.specular_ior_level = input(0.5f);
    d.specular_tint = input(one_float3());
    d.alpha = input(1.0f);
    d.normal_offset = d.coat_normal_offset = d.tangent_offset = SVM_STACK_INVALID;
    d.base_color = input(vector_at(p + 23));
    d.subsurface_method = CLOSURE_BSSRDF_RANDOM_WALK_SKIN_ID;
    d.subsurface_weight = input(p[26]);
    d.subsurface_scale = input(0.005f);
    d.subsurface_radius = input(make_float3(1, 0.2f, 0.1f));
    d.subsurface_ior = input(1.4f);
    static_assert(sizeof(d) <= sizeof(r.svm));
    memcpy(r.svm, &d, sizeof(d));
    SVMNodeClosureBsdf node{};
    node.closure_type = CLOSURE_BSDF_PRINCIPLED_ID;
    node.mix_weight_offset = SVM_STACK_INVALID;
    float stack[SVM_STACK_SIZE] = {};
    svm_node_closure_bsdf<KERNEL_FEATURE_NODE_MASK_SURFACE, SHADER_TYPE_SURFACE>(
        r.kg, sd.get(), stack, one_spectrum(), node, PathRayVisibility(0), 0, 0);
    float3 f = zero_float3(), weight = zero_float3(), radius = zero_float3();
    for (int j = 0; j < sd->num_closure; j++) {
      auto *sc = &sd->closure[j];
      if (CLOSURE_IS_BSSRDF(sc->type)) {
        weight = sc->weight;
        radius = ((Bssrdf *)sc)->radius;
      }
      else if (CLOSURE_IS_BSDF(sc->type)) {
        float pdf = 0;
        f += sc->weight * bsdf_eval(r.kg, sd.get(), sc, sun, &pdf);
      }
    }
    t << f << weight << radius;
    t.end_row();
  }
}

static void ggx(ClosureRef &r)
{
  Table t("ggx_energy");
  const float3 n = make_float3(0, 0.6f, 0.8f);
  const float3 wi = normalize(make_float3(0.4226f, 0.5438f, 0.7250f));
  float3 x, y;
  make_orthonormals(n, &x, &y);
  for (int glass = 0; glass < 2; glass++) {
    MicrofacetBsdf b{};
    b.N = n;
    b.T = make_float3(1, 0, 0);
    b.alpha_x = 0.35f;
    b.alpha_y = 0.52f;
    b.ior = 1.5f;
    if (glass) {
      bsdf_microfacet_ggx_glass_setup(&b);
      bsdf_microfacet_setup_fresnel_dielectric(r.kg, &b, wi);
    }
    else bsdf_microfacet_ggx_refraction_setup(&b);
    double energy = 0, density = 0;
    const float ds = 2.0f / 480, dp = M_2PI_F / 576;
    for (int i = 0; i < 480; i++) {
      const float s = (i + 0.5f) * ds;
      const float z = s < 1 ? 1 - sqr(s) : sqr(2 - s) - 1;
      const float area = 2 * std::min(s, 2 - s) * ds * dp;
      for (int j = 0; j < 576; j++) {
        const float a = (j + 0.5f) * dp;
        const float3 wo = (x * cosf(a) + y * sinf(a)) * sqrtf(1 - z * z) + n * z;
        float pdf = 0;
        const auto f = bsdf_microfacet_ggx_eval(r.kg, SC(b), wi, wo, &pdf);
        energy += f.x * area;
        density += pdf * area;
      }
    }
    printf("Cycles GGX %s: energy %.8g, density %.8g\n", glass ? "glass" : "refraction", energy, density);
    t << float(energy) << float(density);
    t.end_row();
  }
}

int main()
{
  ClosureRef r;
  skin(r);
  ggx(r);
}
