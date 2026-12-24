/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * The C library's float functions differ in the last bit from one glibc to the next: Blender's
 * results move with the machine it runs on. These round the double result, which is right in all
 * but a few cases in a billion and what glibc 2.41 and later do for atan2f. With glibc 2.39's own
 * functions one of the 1024 pixels of the `ewa` fixture moves, by 3.7e-5. */
#include <cmath>

extern "C" float atan2f(float y, float x) { return float(atan2(double(y), double(x))); }
extern "C" float cosf(float x) { return float(cos(double(x))); }
extern "C" float sinf(float x) { return float(sin(double(x))); }
