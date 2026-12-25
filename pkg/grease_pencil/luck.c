// SPDX-License-Identifier: GPL-3.0-or-later
// For checks only. Loaded into Blender before the C++ library, so that `std::random_device` counts up from a known number instead of
// asking the system. It is C because the dynamic linker has to find the symbol of the C++ library in it.

static unsigned next;

void start_luck(unsigned from) { __atomic_store_n(&next, from, __ATOMIC_SEQ_CST); }

unsigned _ZNSt13random_device9_M_getvalEv(void *self) {
    (void)self;
    return __atomic_fetch_add(&next, 1u, __ATOMIC_SEQ_CST);
}
