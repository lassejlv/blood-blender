/* SPDX-License-Identifier: GPL-3.0-or-later
 *
 * Takes the place of std::random_device in the Blender that window.py starts, so that Add and Density begin with a
 * known number. It is C because the dynamic linker has to find it under the name of the C++ library's function. */
#include <stdlib.h>

unsigned int _ZNSt13random_device9_M_getvalEv(void *self)
{
  (void)self;
  const char *value = getenv("FIXED_RANDOM");
  return value ? (unsigned int)strtoul(value, NULL, 10) : 1;
}
