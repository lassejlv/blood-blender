/* SPDX-License-Identifier: GPL-3.0-or-later
 * Oracle only: calls Blender 5.3.1 imbuf/intern/{scaling,rotate,transform,filter}.cc.
 * Blood cannot call the non-exported IMB functions of the Blender executable. */
#include "common.hh"
#include "BLI_math_matrix.hh"
#include "BLI_rect.hh"
#include "BLI_task.hh"
#include "CLG_log.h"
#include "IMB_imbuf.hh"
#include "IMB_imbuf_types.hh"
#include "MEM_guardedalloc.h"

using namespace blender;

void CLG_logref_register(CLG_LogRef *) {}

namespace blender {
void threading::detail::parallel_for_impl(IndexRange range, int64_t,
                                         FunctionRef<void(IndexRange)> fn, const TaskSizeHints &)
{
  fn(range);
}
/* Only called on images holding both buffers. None of the fixtures do. */
void IMB_byte_from_float(ImBuf *) { abort(); }
}

void put_hash(const std::string &name, const Hash &h)
{
  printf("%s %llu %016llx\n", name.c_str(), (unsigned long long)h.n, (unsigned long long)h.h);
}

static void fill(ImBuf &im, int w, int h, int c, bool bytes, uint64_t seed)
{
  im.x = w;
  im.y = h;
  im.channels = c;
  Rng r(seed);
  int n = w * h * c;
  if (bytes) {
    auto *p = MEM_new_array_uninitialized<uint8_t>(n, "bytes");
    for (int i = 0; i < n; i++) p[i] = r.byte();
    im.assign_byte_data(p);
  }
  else {
    auto *p = MEM_new_array_uninitialized<float>(n, "floats");
    for (int i = 0; i < n; i++) p[i] = r.range(-0.25f, 1.5f);
    im.assign_float_data(p);
  }
}

static void add(Hash &hash, const ImBuf &im)
{
  const int n = im.x * im.y * im.channels;
  hash.word(im.x);
  hash.word(im.y);
  if (im.byte_data()) hash.bytes(im.byte_data(), n);
  else hash.floats(im.float_data(), n);
}

static void resize_cases(int c, bool bytes, std::string tag)
{
  for (auto filter : {IMBScaleFilter::Nearest, IMBScaleFilter::Bilinear, IMBScaleFilter::Box}) {
    Hash hash;
    for (auto [w, h, x, y] : {std::array{9, 5, 3, 2}, {9, 5, 17, 11}, {2, 2, 9, 5},
                              {1, 7, 3, 2}, {8, 1, 2, 8}, {4, 5, 4, 3}, {7, 8, 7, 8},
                              {3, 6, 5, 6}, {29, 13, 1, 1}, {39, 21, 17, 35}}) {
      ImBuf im;
      fill(im, w, h, c, bytes, 17);
      hash.word(IMB_scale(&im, x, y, filter, false));
      add(hash, im);
    }
    put_hash("scale" + tag + std::to_string(int(filter)), hash);
  }
  ImBuf im;
  fill(im, 12, 6, c, bytes, 23);
  Hash stride;
  if (bytes) {
    std::vector<uint8_t> dst(4 * 9 * c);
    IMB_scale_box(im.byte_data(), {8, 6}, c, dst.data(), {4, 9}, false, 12);
    stride.bytes(dst.data(), dst.size());
  }
  else {
    std::vector<float> dst(4 * 9 * c);
    IMB_scale_box(im.float_data(), {8, 6}, c, dst.data(), {4, 9}, false, 12);
    stride.floats(dst.data(), dst.size());
  }
  put_hash("stride" + tag, stride);
  Hash rotate;
  for (int angle : {90, 180, 270, 45}) {
    rotate.word(IMB_rotate_orthogonal(&im, angle));
    add(rotate, im);
  }
  if (c == 4) {
    IMB_flipx(&im);
    add(rotate, im);
    IMB_flipy(&im);
    add(rotate, im);
  }
  put_hash("rotate" + tag, rotate);
}

static float3x3 matrix(int i)
{
  float3x3 m = float3x3::identity();
  if (i == 1) {
    m[0] = {0.73f, -0.24f, 0};
    m[1] = {0.29f, 0.88f, 0};
    m[2] = {-2.3f, 1.1f, 1};
  }
  if (i == 2) {
    m[0] = {-3.1f, 0.3f, 0};
    m[1] = {0.4f, 4.6f, 0};
    m[2] = {13.4f, -5.2f, 1};
  }
  if (i == 3) m[2] = {-0.25f, 2.85f, 1};
  if (i == 4) m[1] = {0, 0, 0};
  if (i == 5) m[0] = {102.3f, 0.2f, 0};
  return m;
}

static void transform_cases(int c, bool bytes, std::string tag)
{
  ImBuf src;
  fill(src, 9, 7, c, bytes, 42);
  for (int filter = 0; filter <= IMB_FILTER_BOX; filter++) {
    /* transform.cc accumulates all four lanes of a partially initialized array for
     * Box on 1-3 channels. Expand with Blender's nearest first to avoid undefined
     * reads. Only the original channels have defined reference values at borders. */
    const bool expand = filter == IMB_FILTER_BOX && c != 4;
    ImBuf rgba;
    if (expand) {
      fill(rgba, 9, 7, 4, false, 80);
      IMB_transform(&src, &rgba, IMB_TRANSFORM_MODE_REGULAR, IMB_FILTER_NEAREST, matrix(0), nullptr);
    }
    for (int mode = 0; mode <= 2; mode++) {
      Hash hash;
      for (int i = 0; i < 6; i++) {
        ImBuf dst;
        fill(dst, 13, 9, 4, bytes, 80);
        rctf crop{1.2f, 8.5f, 0.4f, 6.1f};
        IMB_transform(expand ? &rgba : &src, &dst, eIMBTransformMode(mode), eIMBInterpolationFilterMode(filter),
                      matrix(i), mode == 1 ? &crop : nullptr);
        if (expand && mode != IMB_TRANSFORM_MODE_WRAP_REPEAT) {
          for (int j = 0; j < dst.x * dst.y; j++) hash.floats(dst.float_data() + 4 * j, c);
        }
        else add(hash, dst);
      }
      put_hash("transform" + tag + std::to_string(filter) + std::to_string(mode), hash);
    }
  }
}

static void filters(bool bytes, std::string tag)
{
  Hash columns, alpha, margin, clear;
  for (auto [w, h] : {std::array{9, 7}, {1, 6}, {13, 1}, {5, 2}}) {
    for (auto mode : {ImColorMode::RGBA, ImColorMode::RGB, ImColorMode::BW_A, ImColorMode::BW}) {
      ImBuf im;
      fill(im, w, h, 4, bytes, 71);
      im.color_mode = mode;
      IMB_filtery(&im);
      add(columns, im);
      for (int i = 3; i < w * h * 4; i += 12) {
        if (bytes) im.byte_data_for_write()[i] = 0;
        else im.float_data_for_write()[i] = 0.0f;
      }
      IMB_unpremultiply_alpha(&im);
      add(alpha, im);
      IMB_premultiply_alpha(&im);
      add(alpha, im);
    }
    auto *mask = MEM_new_array_uninitialized<char>(w * h, "mask");
    for (int passes : {0, 1, 2, 12}) {
      for (bool masked : {false, true}) {
        ImBuf im;
        fill(im, w, h, 4, bytes, 99);
        for (int i = 0; i < w * h; i++) {
          mask[i] = i % 13 == 0 ? FILTER_MASK_USED : 0;
          if (i % 7 != 0) {
            if (bytes) im.byte_data_for_write()[4 * i + 3] = 0;
            else im.float_data_for_write()[4 * i + 3] = 0;
          }
        }
        IMB_filter_extend(&im, masked ? mask : nullptr, passes);
        add(margin, im);
        margin.bytes(reinterpret_cast<uint8_t *>(mask), w * h);
        IMB_mask_clear(&im, mask, masked ? FILTER_MASK_MARGIN : FILTER_MASK_NULL);
        add(clear, im);
      }
    }
    MEM_delete(mask);
  }
  put_hash("filtery" + tag, columns);
  put_hash("alpha" + tag, alpha);
  put_hash("extend" + tag, margin);
  put_hash("clear" + tag, clear);
}

static void mask_cases()
{
  Hash hash;
  auto *mask = MEM_new_array_zeroed<char>(77, "mask");
  for (int i : {2, 23, 42, 55, 76}) mask[i] = FILTER_MASK_USED;
  for (int i = 0; i < 3; i++) {
    IMB_mask_filter_extend(mask, 11, 7);
    hash.bytes(reinterpret_cast<uint8_t *>(mask), 77);
  }
  MEM_delete(mask);
  put_hash("mask", hash);
}

static void benches()
{
  ImBuf src, dst;
  fill(src, 256, 256, 4, false, 42);
  fill(dst, 512, 512, 4, false, 80);
  float *input = src.float_data_for_write();
  for (int i = 0; i < 256 * 256 * 4; i++) input[i] = float(i * 7919 % 1009) / 1009.0f;
  for (auto filter : {IMB_FILTER_BILINEAR, IMB_FILTER_CUBIC_MITCHELL, IMB_FILTER_BOX}) {
    std::array<double, 25> ms;
    for (double &elapsed : ms) {
      auto start = std::chrono::steady_clock::now();
      IMB_transform(&src, &dst, IMB_TRANSFORM_MODE_REGULAR, filter, matrix(1), nullptr);
      elapsed = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
    }
    std::sort(ms.begin(), ms.end());
    printf("transform %d median %.3f ms\n", int(filter), ms[12]);
  }
}

int main(int argc, char **)
{
  if (argc > 1) { benches(); return 0; }
  for (int c = 1; c <= 5; c++) {
    std::string tag = c == 5 ? "_b_" : "_f" + std::to_string(c) + "_";
    resize_cases(std::min(c, 4), c == 5, tag);
    transform_cases(std::min(c, 4), c == 5, tag);
    if (c >= 4) filters(c == 5, tag);
  }
  mask_cases();
}
