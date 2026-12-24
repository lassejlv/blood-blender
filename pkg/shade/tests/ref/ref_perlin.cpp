/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "cycles_ref.h"

int main()
{
  Ref r;
  Table t("perlin");
  const float edge[] = {0.0f, 1.0f, -1.0f, -0.5f, 99999.0f, -100001.5f, 4194303.5f, 8388607.0f, 3e9f, -5e9f};
  for (int i = 0; i < 200; i++) {
    float p[4];
    for (float &v : p) {
      v = (i % 4 == 3 && r.uniform() < 0.5f) ? edge[int(r.uniform() * 10.0f)] :
                                                r.uniform(-300.0f, 300.0f);
    }
    const float4 v = make_float4(p[0], p[1], p[2], p[3]);
    t << p[0] << p[1] << p[2] << p[3];
    t << perlin_1d(v.x) << perlin_2d(v.x, v.y) << perlin_3d(v.x, v.y, v.z)
      << perlin_4d(v.x, v.y, v.z, v.w);
    t << noise_1d(v.x) << noise_2d(make_float2(v.x, v.y)) << noise_3d(make_float3(v))
      << noise_4d(v);
    t.end_row();
  }
}
