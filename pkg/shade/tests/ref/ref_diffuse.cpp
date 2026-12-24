/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "cycles_ref.h"

int main()
{
  Ref r;
  Table t("diffuse");
  for (int i = 0; i < 200; i++) {
    const float3 n = r.sphere();
    const float3 ng = normalize(n + 0.3f * r.sphere());
    const float3 wi = r.hemisphere(n), wo = r.sphere();
    const float2 rand = r.square();
    auto sd = r.surface(n, ng, wi);
    bsdf_diffuse_setup(sd.get(), n, one_float3());
    bsdf_translucent_setup(sd.get(), n, one_float3());
    t << n << ng << wo << rand;
    for (int k = 0; k < 2; k++) {
      float pdf, eta;
      float2 rough;
      float3 f = bsdf_eval(r.kg, sd.get(), &sd->closure[k], wo, &pdf), dir;
      t << f << pdf;
      const int label = bsdf_sample(
          r.kg, sd.get(), &sd->closure[k], make_float3(rand.x, rand.y, 0.5f), &f, &dir, &pdf, &rough, &eta);
      t << float(label) << f << dir << pdf;
    }
    t.end_row();
  }
}
