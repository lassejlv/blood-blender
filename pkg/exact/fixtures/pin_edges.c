// SPDX-License-Identifier: GPL-3.0-or-later
//
// A test tool, not part of the package: makes Blender's Float solver repeat itself.
//
// BM_mesh_intersect splits edges in the order of a hash table keyed by where they lie in memory, so
// the order of its results, and now and then their shape, changes from run to run. This library is
// loaded into an unmodified Blender and answers malloc for exactly the size of one chunk of BMesh's
// edge pool (131056 bytes, the same in object and edit mode) with fixed addresses: the lowest free
// slot of 0x100000000000 + i * 0x20000. pkg/exact/float uses the same addresses (EDGE_POOL). All
// other memory comes from the usual allocator. It is C because it has to stand in for malloc.
//
//   gcc -O2 -shared -fPIC -o pin_edges.so pin_edges.c -ldl
//   LD_PRELOAD=$PWD/pin_edges.so blender --background --factory-startup --python float.py -- ...
#define _GNU_SOURCE
#include <dlfcn.h>
#include <malloc.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>

#define CHUNK 131056ul
#define STRIDE 0x20000ul
#define SLOTS 65536
static const uintptr_t BASE = 0x100000000000ul;

static char used[SLOTS];
static int lock, ready;
static void *(*real_malloc)(size_t);
static void (*real_free)(void *);
static size_t (*real_size)(void *);
static void *(*real_realloc)(void *, size_t);

static void init(void)
{
  if (!real_malloc) {
    real_free = dlsym(RTLD_NEXT, "free");
    real_size = dlsym(RTLD_NEXT, "malloc_usable_size");
    real_realloc = dlsym(RTLD_NEXT, "realloc");
    real_malloc = dlsym(RTLD_NEXT, "malloc");
  }
}

static int mine(void *p) { return (uintptr_t)p >= BASE && (uintptr_t)p < BASE + STRIDE * SLOTS; }
static void take(void) { while (__sync_lock_test_and_set(&lock, 1)) {} }
static void give(void) { __sync_lock_release(&lock); }

void *malloc(size_t n)
{
  init();
  if (n == CHUNK) {
    take();
    if (!ready) {
      void *p = mmap((void *)BASE, STRIDE * SLOTS, PROT_READ | PROT_WRITE,
                     MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_FIXED_NOREPLACE, -1, 0);
      ready = p == (void *)BASE ? 1 : -1;
    }
    int i = 0;
    while (ready == 1 && i < SLOTS && used[i]) i++;
    int ok = ready == 1 && i < SLOTS;
    if (ok) used[i] = 1;
    give();
    if (ok) return (void *)(BASE + STRIDE * i);
  }
  return real_malloc(n);
}

void free(void *p)
{
  if (p && mine(p)) {
    take();
    used[((uintptr_t)p - BASE) / STRIDE] = 0;
    give();
    return;
  }
  init();
  real_free(p);
}

size_t malloc_usable_size(void *p)
{
  if (p && mine(p)) return CHUNK;
  init();
  return real_size(p);
}

void *realloc(void *p, size_t n)
{
  init();
  if (!p || !mine(p)) return real_realloc(p, n);
  void *q = malloc(n);
  if (q) {
    memcpy(q, p, n < CHUNK ? n : CHUNK);
    free(p);
  }
  return q;
}
