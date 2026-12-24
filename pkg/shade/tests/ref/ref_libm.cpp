/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "cycles_ref.h"

int main()
{
  Ref r;
  Table t("libm");
  const float edge[] = {0.0f, -0.0f, 1e-5f, -0.78539816f, 0.7853982f, 1.5707964f, 119.99999f, 120.0f, -1e6f, 3e38f, 1e-40f};
  for (int i = 0; i < 1500; i++) {
    /* All magnitudes, but most of them where the textures are. */
    float x = r.uniform(-1.0f, 1.0f) * expf(r.uniform(-9.0f, 9.0f));
    if (i % 5 == 4) {
      x = r.uniform(-1.0f, 1.0f) * powf(2.0f, r.uniform(8.0f, 127.0f));
    }
    if (i < 11) {
      x = edge[i];
    }
    const float e = r.uniform(-90.0f, 90.0f);
    const float b = i < 11 ? fabsf(edge[i]) : expf(r.uniform(-8.0f, 8.0f));
    const float y = i % 7 == 6 ? float(int(r.uniform(-5.0f, 5.0f))) : r.uniform(-12.0f, 12.0f);
    t << x << sinf(x) << cosf(x) << e << expf(e) << b << y << powf(b, y);
    t.end_row();
  }
}
