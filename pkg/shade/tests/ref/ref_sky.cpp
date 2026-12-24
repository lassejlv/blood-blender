/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * What the Sky Texture node cannot show from Python: the sun as Cycles samples it, the sky baked
 * into the importance map, and exact directions. Built by build_sky_ref.sh. */
#include "cycles_ref.h"
#include "kernel/light/background.h"
#include "util/projection.h"
#include "sky_hosek.h"
#include "sky_nishita.h"
#include <algorithm>
#include <chrono>

struct Scene;

namespace node {
/* The members of SkyTextureNode that the functions taken from scene/shader_nodes.cpp use. */
struct SkyTextureNode {
  int sky_type = NODE_SKY_MULTIPLE_SCATTERING;
  float3 sun_direction = make_float3(0.0f, 0.0f, 1.0f);
  float turbidity = 2.2f, ground_albedo = 0.3f;
  bool sun_disc = true;
  float sun_size = 0.009512044f, sun_intensity = 1.0f, sun_elevation = 0.2617994f, sun_rotation = 0.0f;
  float altitude = 100.0f, air_density = 1.0f, aerosol_density = 1.0f, ozone_density = 1.0f;
  struct {
    void clear() {}
  } handle;
  bool is_modified()
  {
    return false;
  }
  float get_sun_size()
  {
    return fmaxf(sun_size, 0.0005f);
  }
  float get_sun_average_radiance();
  void simplify_settings(Scene *);
};

#pragma clang fp contract(off)
#include "sky_node.h"
#pragma clang fp contract(on)
}  // namespace node
using node::SkyTextureNode;

struct Sky {
  Ref &r;
  SkyTextureNode n;
  node::SunSky s = {};
  std::vector<float4> image;
  KernelImageTexture texture;
  KernelImageInfo info;

  Sky(Ref &r, const SkyTextureNode &from) : r(r), n(from)
  {
    if (n.sky_type == NODE_SKY_PREETHAM) {
      node::sky_texture_precompute_preetham(&s, n.sun_direction, n.turbidity);
      return;
    }
    if (n.sky_type == NODE_SKY_HOSEK) {
      node::sky_texture_precompute_hosek(&s, n.sun_direction, n.turbidity, n.ground_albedo);
      return;
    }
    n.simplify_settings(nullptr);
    const bool multiple = n.sky_type == NODE_SKY_MULTIPLE_SCATTERING;
    node::sky_texture_precompute_nishita(
        &s, multiple, n.sun_disc, n.get_sun_size(), n.sun_intensity, n.sun_elevation, n.sun_rotation, n.altitude, n.air_density, n.aerosol_density, n.ozone_density);
    image.resize(512 * 256);
    (multiple ? SKY_multiple_scattering_precompute_texture : SKY_single_scattering_precompute_texture)(
        &image[0].x, 4, 512, 256, n.sun_elevation, n.altitude, n.air_density, n.aerosol_density, n.ozone_density);
    texture.image_info_id = 0;
    texture.tile_descriptor_offset = UINT_MAX;
    texture.width = info.width = 512;
    texture.height = info.height = 256;
    texture.interpolation = info.interpolation = INTERPOLATION_LINEAR;
    texture.extension = info.extension = EXTENSION_EXTEND;
    info.data = uint64_t(image.data());
    info.data_type = IMAGE_DATA_TYPE_FLOAT4;
  }
  float3 eval(const float3 dir, const uint32_t path_flag)
  {
    if (n.sky_type == NODE_SKY_PREETHAM) {
      return sky_radiance_preetham(r.kg, dir, s.phi, s.theta, s.radiance_x, s.radiance_y, s.radiance_z, s.config_x, s.config_y, s.config_z);
    }
    if (n.sky_type == NODE_SKY_HOSEK) {
      return sky_radiance_hosek(r.kg, dir, s.phi, s.theta, s.radiance_x, s.radiance_y, s.radiance_z, s.config_x, s.config_y, s.config_z);
    }
    r.kg->image_textures.data = &texture;
    r.kg->image_textures.width = 1;
    r.kg->image_info.data = &info;
    r.kg->image_info.width = 1;
    r.kg->data.background.use_sun_guiding = 1;
    const float *d = s.nishita_data;
    return sky_radiance_nishita(r.kg, nullptr, dir, path_flag, make_float3(d[0], d[1], d[2]), make_float3(d[3], d[4], d[5]), d + 6, 0);
  }
};

/* The median, which is what `blood bench` prints. */
template<typename F> void bench(const char *name, const int n, F f)
{
  std::vector<double> times;
  for (int k = 0; k < (n > 1 ? 101 : 9); k++) {
    const auto a = std::chrono::steady_clock::now();
    float sum = 0.0f;
    for (int i = 0; i < n; i++) {
      sum += f(i & 1023);
    }
    const auto b = std::chrono::steady_clock::now();
    volatile float keep = sum;
    times.push_back(std::chrono::duration<double, std::nano>(b - a).count() / n);
  }
  std::sort(times.begin(), times.end());
  printf("%-28s %12.1f ns\n", name, times[times.size() / 2]);
}

void benches(Ref &r)
{
  std::vector<float3> dirs;
  for (int i = 0; i < 1024; i++) {
    dirs.push_back(r.sphere());
  }
  const char *names[] = {"preetham", "hosek", "single", "multiple"};
  const int types[] = {NODE_SKY_PREETHAM, NODE_SKY_HOSEK, NODE_SKY_SINGLE_SCATTERING, NODE_SKY_MULTIPLE_SCATTERING};
  for (int t = 0; t < 4; t++) {
    SkyTextureNode n;
    n.sky_type = types[t];
    n.sun_direction = normalize(make_float3(0.3f, 0.5f, 0.4f));
    bench((std::string("sky_new ") + names[t]).c_str(), t < 2 ? 1000 : 1, [&](int) { return Sky(r, n).s.radiance_x; });
    Sky s(r, n);
    bench((std::string("sky_eval ") + names[t]).c_str(), 1 << 16, [&](int i) { return s.eval(dirs[i], 0).x; });
  }
  bench("blackbody", 1 << 17, [&](int i) { return max(svm_math_blackbody_color_rec709(700.0f + 12.0f * i), zero_float3()).x; });
  bench("wavelength", 1 << 17, [&](int i) {
    return max(xyz_to_rgb(r.kg, svm_math_wavelength_color_xyz(370.0f + 0.4f * i)) * (1.0f / 2.52f), zero_float3()).x;
  });
  std::vector<float> ies{__int_as_float(1), __int_as_float(9), __int_as_float(13)};
  for (int i = 0; i < 9; i++) {
    ies.push_back(i * 45.0f * (M_PI_F / 180.0f));
  }
  for (int i = 0; i < 13; i++) {
    ies.push_back(i * 15.0f * (M_PI_F / 180.0f));
  }
  for (int i = 0; i < 9 * 13; i++) {
    ies.push_back(float((i * 37) % 100));
  }
  r.kg->ies.data = ies.data();
  r.kg->ies.width = ies.size();
  bench("ies", 1 << 16, [&](int i) {
    const float3 v = normalize(dirs[i]);
    return kernel_ies_interp(r.kg, 0, atan2f(v.x, v.y) + M_PI_F, safe_acosf(-v.z));
  });
}

int main(int argc, char **argv)
{
  Ref r;
  /* The matrix of colorspace.blood. */
  r.kg->data.film.xyz_to_r = make_float4(3.2409703731536865f, -1.5373846292495728f, -0.4986114501953125f, 0.0f);
  r.kg->data.film.xyz_to_g = make_float4(-0.9692435264587402f, 1.875967025756836f, 0.04155469685792923f, 0.0f);
  r.kg->data.film.xyz_to_b = make_float4(0.055629879236221313f, -0.20397649705410004f, 1.0569711923599243f, 0.0f);
  if (argc > 1) {
    benches(r);
    return 0;
  }

  Table sun("sky_sun"), exact("sky_exact");
  const float sizes[] = {0.0f, 0.0005f, 0.009512044f, 0.0139f, 0.0150f, 0.05f, 0.5f, 1.5707964f};
  const float elevations[] = {-0.1f, 0.0f, 0.02f, 0.7f, 1.5707964f, 2.5f};
  const float3 fixed[] = {make_float3(0, 0, 1), make_float3(0, 0, -1), make_float3(1, 0, 0), make_float3(-1, 0, 0), make_float3(0, 1, 0), make_float3(0, -1, 0), make_float3(0, 0, 0), make_float3(0.3f, 0.4f, 0), make_float3(3, -4, 12)};
  for (int i = 0; i < 48; i++) {
    SkyTextureNode n;
    const bool multiple = i % 2;
    n.sky_type = multiple ? NODE_SKY_MULTIPLE_SCATTERING : NODE_SKY_SINGLE_SCATTERING;
    n.sun_size = sizes[i / 2 % 8];
    n.sun_elevation = elevations[i / 2 % 6];
    n.sun_rotation = r.uniform(-9.0f, 9.0f);
    n.sun_intensity = r.uniform(0.0f, 3.0f);
    n.altitude = r.uniform(0.0f, 60000.0f);
    n.air_density = r.uniform(0.0f, 3.0f);
    n.aerosol_density = r.uniform(0.0f, 3.0f);
    n.ozone_density = r.uniform(0.0f, 3.0f);
    float row[] = {float(multiple), n.sun_size, n.sun_intensity, n.sun_elevation, n.sun_rotation, n.altitude, n.air_density, n.aerosol_density, n.ozone_density};
    for (const float v : row) {
      sun << v;
    }
    /* scene/light.cpp, device_update_background */
    n.simplify_settings(nullptr);
    const float latitude = n.sun_elevation, longitude = n.sun_rotation + M_PI_2_F;
    const float3 dir = make_float3(cosf(latitude) * cosf(longitude), cosf(latitude) * sinf(longitude), sinf(latitude));
    const float half = n.get_sun_size() * 0.5f;
    sun << dir << half << n.get_sun_average_radiance();
    r.kg->data.background.sun = make_float4(dir, half);
    const float2 rand = r.square();
    float pdf;
    const float3 wo = background_sun_sample(r.kg, rand, &pdf);
    const float3 near = normalize(dir + r.sphere() * half);
    sun << rand << wo << pdf << near << background_sun_pdf(r.kg, near);
    sun.end_row();
    if (i < 6) {
      SkyTextureNode m = n;
      m.sun_elevation = row[3];
      m.sun_rotation = row[4];
      Sky sky(r, m);
      for (int k = 0; k < 14; k++) {
        const float3 d = k < 9 ? fixed[k] : normalize(dir + r.sphere() * half * 0.5f);
        exact << float(i) << d << sky.eval(d, 0) << sky.eval(d, PATH_RAY_IMPORTANCE_BAKE);
        exact.end_row();
      }
    }
  }
  return 0;
}
