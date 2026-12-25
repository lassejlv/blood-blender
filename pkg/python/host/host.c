// SPDX-License-Identifier: GPL-3.0-or-later
// CPython in this process. This is C because Blood can neither open a library while it runs, nor
// call a function it finds there, nor give Python a function to call.
//
// - Python is opened when the first script runs, so the program builds and starts without it. Only
//   functions of the stable ABI are used, and no header of Python is needed.
// - Python runs on a stack of its own. When a script asks the program for something, this switches
//   back to the stack of the Blood code that started it, which answers and switches again. To Blood
//   that is a loop over questions, so it keeps the ordinary ownership of the document. An
//   expression that is needed while a question is being answered runs on one more stack.
// - Values cross as bytes: a letter for the type, then the value. `wire.blood` is the other side.

#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>

// The part of Python.h that is used.

typedef struct Obj { intptr_t refs; struct Obj *type; } Obj;
typedef Obj *(*CFunc)(Obj *, Obj *);
typedef struct { const char *name; CFunc f; int flags; const char *doc; } MethodDef;
typedef struct { Obj ob; Obj *(*init)(void); intptr_t index; Obj *copy; const char *name, *doc; intptr_t size;
    MethodDef *methods; void *slots, *traverse, *clear, *free; } ModuleDef;
typedef struct { void *buf; Obj *obj; intptr_t len, itemsize; int readonly, ndim; char *format;
    intptr_t *shape, *strides, *suboffsets; void *internal; } Buffer;

enum { IS_LONG = 1 << 24, IS_LIST = 1 << 25, IS_TUPLE = 1 << 26, IS_BYTES = 1 << 27, IS_STR = 1 << 28, IS_DICT = 1 << 29 };

#define FUNCTIONS(X) \
    X(void, Py_InitializeEx, (int)) X(Obj *, PyEval_SaveThread, (void)) X(void, PyEval_RestoreThread, (Obj *)) \
    X(int, PyImport_AppendInittab, (const char *, Obj *(*)(void))) X(Obj *, PyModule_Create2, (ModuleDef *, int)) \
    X(Obj *, PyImport_ImportModule, (const char *)) X(Obj *, PyObject_GetAttrString, (Obj *, const char *)) \
    X(Obj *, PyObject_CallObject, (Obj *, Obj *)) X(Obj *, PyTuple_New, (intptr_t)) X(int, PyTuple_SetItem, (Obj *, intptr_t, Obj *)) \
    X(Obj *, PyTuple_GetItem, (Obj *, intptr_t)) X(intptr_t, PyTuple_Size, (Obj *)) X(Obj *, PyList_New, (intptr_t)) \
    X(int, PyList_SetItem, (Obj *, intptr_t, Obj *)) X(Obj *, PyList_GetItem, (Obj *, intptr_t)) X(intptr_t, PyList_Size, (Obj *)) \
    X(Obj *, PyDict_New, (void)) X(int, PyDict_SetItem, (Obj *, Obj *, Obj *)) X(int, PyDict_Next, (Obj *, intptr_t *, Obj **, Obj **)) \
    X(intptr_t, PyDict_Size, (Obj *)) X(Obj *, PySet_New, (Obj *)) X(int, PySet_Add, (Obj *, Obj *)) X(intptr_t, PySet_Size, (Obj *)) \
    X(Obj *, PyObject_GetIter, (Obj *)) X(Obj *, PyIter_Next, (Obj *)) X(Obj *, PyLong_FromLongLong, (long long)) \
    X(long long, PyLong_AsLongLong, (Obj *)) X(Obj *, PyFloat_FromDouble, (double)) X(double, PyFloat_AsDouble, (Obj *)) \
    X(Obj *, PyUnicode_DecodeUTF8, (const char *, intptr_t, const char *)) X(Obj *, PyUnicode_AsEncodedString, (Obj *, const char *, const char *)) \
    X(Obj *, PyBytes_FromStringAndSize, (const char *, intptr_t)) X(int, PyBytes_AsStringAndSize, (Obj *, char **, intptr_t *)) \
    X(int, PyObject_GetBuffer, (Obj *, Buffer *, int)) X(void, PyBuffer_Release, (Buffer *)) \
    X(Obj *, PyErr_Occurred, (void)) X(void, PyErr_SetString, (Obj *, const char *)) X(void, PyErr_Print, (void)) \
    X(void, Py_IncRef, (Obj *)) X(void, Py_DecRef, (Obj *)) X(unsigned long, PyType_GetFlags, (Obj *)) X(int, PyType_IsSubtype, (Obj *, Obj *))

#define DATA(X) X(_Py_NoneStruct) X(_Py_TrueStruct) X(_Py_FalseStruct) X(PyFloat_Type) X(PySet_Type) X(PyFrozenSet_Type) X(PyMemoryView_Type)
#define ERRORS(X) X(RuntimeError) X(TypeError) X(ValueError) X(KeyError) X(IndexError) X(AttributeError) X(ReferenceError) X(OSError) X(NotImplementedError)

#define X(r, n, a) static r (*n) a;
FUNCTIONS(X)
#undef X
#define X(n) static Obj *n;
DATA(X)
#undef X
#define X(n) E_##n,
enum { ERRORS(X) ERROR_COUNT };
#undef X
static Obj **errors[ERROR_COUNT];

static char error[1024];
static Obj *hook;     // Python's function for objects this file does not know
static Obj *pointer;  // and the one that makes a data-block out of its number

// Bytes.

typedef struct { uint8_t *at; size_t len, cap; } Bytes;

static void put(Bytes *b, const void *from, size_t n) {
    if (b->len + n > b->cap) {
        b->cap = (b->len + n) * 2 + 64;
        b->at = realloc(b->at, b->cap);
        if (!b->at) abort();
    }
    if (n) memcpy(b->at + b->len, from, n);
    b->len += n;
}
static void put_tag(Bytes *b, char c) { put(b, &c, 1); }
static void put_sized(Bytes *b, char tag, const void *from, size_t n) { uint64_t len = n; put_tag(b, tag); put(b, &len, 8); put(b, from, n); }
static void put_count(Bytes *b, char tag, size_t n) { put_sized(b, tag, NULL, 0); uint64_t len = n; memcpy(b->at + b->len - 8, &len, 8); }

static int encode(Bytes *out, Obj *o, int depth);

static int encode_all(Bytes *out, Obj *items, int depth) {
    Obj *it = PyObject_GetIter(items), *x;
    if (!it) return -1;
    int bad = 0;
    while (!bad && (x = PyIter_Next(it))) { bad = encode(out, x, depth); Py_DecRef(x); }
    Py_DecRef(it);
    return bad || PyErr_Occurred() ? -1 : 0;
}

static int encode(Bytes *out, Obj *o, int depth) {
    if (depth > 64) { PyErr_SetString(*errors[E_ValueError], "the value is nested too deeply"); return -1; }
    if (o == _Py_NoneStruct) { put_tag(out, 'N'); return 0; }
    if (o == _Py_TrueStruct) { put_tag(out, 'T'); return 0; }
    if (o == _Py_FalseStruct) { put_tag(out, 'F'); return 0; }
    unsigned long flags = PyType_GetFlags(o->type);
    if (flags & IS_LONG) {
        long long n = PyLong_AsLongLong(o);
        if (n == -1 && PyErr_Occurred()) return -1;
        put_tag(out, 'i'); put(out, &n, 8);
        return 0;
    }
    if (o->type == PyFloat_Type || PyType_IsSubtype(o->type, PyFloat_Type)) {
        double x = PyFloat_AsDouble(o);
        put_tag(out, 'f'); put(out, &x, 8);
        return 0;
    }
    if (flags & (IS_STR | IS_BYTES)) {
        Obj *bytes = flags & IS_STR ? PyUnicode_AsEncodedString(o, "utf-8", "surrogateescape") : o;
        char *at; intptr_t n;
        if (!bytes || PyBytes_AsStringAndSize(bytes, &at, &n)) return -1;
        put_sized(out, flags & IS_STR ? 's' : 'b', at, n);
        if (bytes != o) Py_DecRef(bytes);
        return 0;
    }
    if (flags & (IS_TUPLE | IS_LIST)) {
        intptr_t n = flags & IS_TUPLE ? PyTuple_Size(o) : PyList_Size(o);
        put_count(out, 'l', n);
        for (intptr_t i = 0; i < n; i++) if (encode(out, flags & IS_TUPLE ? PyTuple_GetItem(o, i) : PyList_GetItem(o, i), depth + 1)) return -1;
        return 0;
    }
    if (flags & IS_DICT) {
        put_count(out, 'd', PyDict_Size(o));
        intptr_t at = 0; Obj *k, *v;
        while (PyDict_Next(o, &at, &k, &v)) if (encode(out, k, depth + 1) || encode(out, v, depth + 1)) return -1;
        return 0;
    }
    if (o->type == PySet_Type || o->type == PyFrozenSet_Type) { put_count(out, 'S', PySet_Size(o)); return encode_all(out, o, depth + 1); }
    if (o->type == PyMemoryView_Type) {
        Buffer view;
        if (PyObject_GetBuffer(o, &view, 0)) return -1;
        put_sized(out, 'b', view.buf, view.len);
        PyBuffer_Release(&view);
        return 0;
    }
    if (!hook) { PyErr_SetString(*errors[E_TypeError], "this kind of object cannot be given to the program"); return -1; }
    // The hook answers a value of the types above, or a number in a list of one for a data-block.
    Obj *args = PyTuple_New(1);
    Py_IncRef(o); PyTuple_SetItem(args, 0, o);
    Obj *plain = PyObject_CallObject(hook, args);
    Py_DecRef(args);
    if (!plain) return -1;
    int bad;
    if (PyType_GetFlags(plain->type) & IS_LONG) {
        long long n = PyLong_AsLongLong(plain);
        put_tag(out, 'p'); put(out, &n, 8);
        bad = 0;
    } else bad = encode(out, plain, depth + 1);
    Py_DecRef(plain);
    return bad;
}

typedef struct { const uint8_t *at, *end; } Reader;

static uint64_t take_u64(Reader *r) { uint64_t n = 0; if (r->end - r->at >= 8) { memcpy(&n, r->at, 8); r->at += 8; } return n; }

static Obj *decode(Reader *r) {
    if (r->at >= r->end) { PyErr_SetString(*errors[E_RuntimeError], "the answer of the program breaks off"); return NULL; }
    char tag = *r->at++;
    Obj *o;
    switch (tag) {
        case 'N': o = _Py_NoneStruct; Py_IncRef(o); return o;
        case 'T': o = _Py_TrueStruct; Py_IncRef(o); return o;
        case 'F': o = _Py_FalseStruct; Py_IncRef(o); return o;
        case 'i': return PyLong_FromLongLong((long long)take_u64(r));
        case 'f': { uint64_t n = take_u64(r); double x; memcpy(&x, &n, 8); return PyFloat_FromDouble(x); }
        case 'p': {
            uint64_t n = take_u64(r);
            if (n == 0) { Py_IncRef(_Py_NoneStruct); return _Py_NoneStruct; }
            Obj *args = PyTuple_New(1);
            PyTuple_SetItem(args, 0, PyLong_FromLongLong((long long)n));
            o = PyObject_CallObject(pointer, args);
            Py_DecRef(args);
            return o;
        }
        case 's': case 'b': {
            uint64_t n = take_u64(r);
            const char *at = (const char *)r->at;
            r->at += n;
            return tag == 's' ? PyUnicode_DecodeUTF8(at, n, "surrogateescape") : PyBytes_FromStringAndSize(at, n);
        }
        case 'l': {
            uint64_t n = take_u64(r);
            o = PyList_New(n);
            for (uint64_t i = 0; o && i < n; i++) {
                Obj *x = decode(r);
                if (!x) { Py_DecRef(o); return NULL; }
                PyList_SetItem(o, i, x);
            }
            return o;
        }
        case 'S': {
            uint64_t n = take_u64(r);
            o = PySet_New(NULL);
            for (uint64_t i = 0; o && i < n; i++) {
                Obj *x = decode(r);
                if (!x || PySet_Add(o, x)) { Py_DecRef(o); return NULL; }
                Py_DecRef(x);
            }
            return o;
        }
        case 'd': {
            uint64_t n = take_u64(r);
            o = PyDict_New();
            for (uint64_t i = 0; o && i < n; i++) {
                Obj *k = decode(r), *v = k ? decode(r) : NULL;
                if (!v || PyDict_SetItem(o, k, v)) { Py_DecRef(o); return NULL; }
                Py_DecRef(k); Py_DecRef(v);
            }
            return o;
        }
        case 'E': {
            uint8_t kind = *r->at++;
            Obj *text = decode(r);
            if (!text) return NULL;
            Obj *bytes = PyUnicode_AsEncodedString(text, "utf-8", "surrogateescape");
            char *at; intptr_t n;
            if (bytes && !PyBytes_AsStringAndSize(bytes, &at, &n)) PyErr_SetString(*errors[kind < ERROR_COUNT ? kind : 0], at);
            Py_DecRef(text);
            return NULL;
        }
    }
    PyErr_SetString(*errors[E_RuntimeError], "the answer of the program makes no sense");
    return NULL;
}

// Stacks. `bpyc_switch` stores where this one is, and goes on where the other one stopped.

void bpyc_switch(void **from, void *to);

#ifdef __APPLE__
#define SYMBOL "_bpyc_switch"
#else
#define SYMBOL "bpyc_switch"
#endif
__asm__(
    ".text\n.p2align 4\n.globl " SYMBOL "\n" SYMBOL ":\n"
#if defined(__x86_64__)
    "pushq %rbp\npushq %rbx\npushq %r12\npushq %r13\npushq %r14\npushq %r15\n"
    "subq $8,%rsp\nstmxcsr (%rsp)\nfnstcw 4(%rsp)\n"
    "movq %rsp,(%rdi)\nmovq %rsi,%rsp\n"
    "ldmxcsr (%rsp)\nfldcw 4(%rsp)\naddq $8,%rsp\n"
    "popq %r15\npopq %r14\npopq %r13\npopq %r12\npopq %rbx\npopq %rbp\nretq\n"
#elif defined(__aarch64__)
    "sub sp,sp,#160\n"
    "stp x19,x20,[sp,#0]\nstp x21,x22,[sp,#16]\nstp x23,x24,[sp,#32]\nstp x25,x26,[sp,#48]\nstp x27,x28,[sp,#64]\nstp x29,x30,[sp,#80]\n"
    "stp d8,d9,[sp,#96]\nstp d10,d11,[sp,#112]\nstp d12,d13,[sp,#128]\nstp d14,d15,[sp,#144]\n"
    "mov x9,sp\nstr x9,[x0]\nmov sp,x1\n"
    "ldp x19,x20,[sp,#0]\nldp x21,x22,[sp,#16]\nldp x23,x24,[sp,#32]\nldp x25,x26,[sp,#48]\nldp x27,x28,[sp,#64]\nldp x29,x30,[sp,#80]\n"
    "ldp d8,d9,[sp,#96]\nldp d10,d11,[sp,#112]\nldp d12,d13,[sp,#128]\nldp d14,d15,[sp,#144]\n"
    "add sp,sp,#160\nret\n"
#else
#error "bpyc_switch is missing for this processor"
#endif
);

enum { DEPTH = 16 };
static const size_t STACK = 64u << 20;  // only what is touched takes memory

typedef struct { void *stack, *here, *host; Bytes in, out; int calling; } Level;
static Level levels[DEPTH];
static int depth;  // how many jobs are running
static int ready;
static Obj *thread, *run;
static char *home, *path;

static Obj *blood_call(Obj *self, Obj *args) {
    (void)self;
    Level *l = &levels[depth - 1];
    l->out.len = 0;
    if (encode(&l->out, args, 0)) return NULL;
    l->calling = 1;
    bpyc_switch(&l->here, l->host);
    Reader r = {l->in.at, l->in.at + l->in.len};
    return decode(&r);
}

static Obj *blood_hooks(Obj *self, Obj *args) {
    (void)self;
    if (PyTuple_Size(args) != 2) { PyErr_SetString(*errors[E_TypeError], "hooks takes two functions"); return NULL; }
    hook = PyTuple_GetItem(args, 0); pointer = PyTuple_GetItem(args, 1);
    Py_IncRef(hook); Py_IncRef(pointer);
    Py_IncRef(_Py_NoneStruct);
    return _Py_NoneStruct;
}

static MethodDef methods[] = {
    {"call", blood_call, 1, "Asks the program for something: the name of a function, then its arguments."},
    {"hooks", blood_hooks, 1, "Sets the functions that turn an object into a plain value, and a number into a data-block."},
    {0}};
static ModuleDef module = {{1, 0}, 0, 0, 0, "_blood", "The program that runs this script.", -1, methods, 0, 0, 0, 0};
static Obj *make_module(void) { return PyModule_Create2(&module, 1013); }

static void initialize(void) {
    static const char *const names[] = {"PYTHONHOME", "PYTHONPATH", "PYTHONNOUSERSITE", "PYTHONDONTWRITEBYTECODE", "PYTHONSTARTUP", "PYTHONUTF8"};
    const char *values[] = {home, path, "1", getenv("PYTHONDONTWRITEBYTECODE"), NULL, "1"};
    char *old[6];
    for (int i = 0; i < 6; i++) {
        const char *was = getenv(names[i]);
        old[i] = was ? strdup(was) : NULL;
        if (values[i]) setenv(names[i], values[i], 1); else unsetenv(names[i]);
    }
    PyImport_AppendInittab("_blood", make_module);
    Py_InitializeEx(0);
    for (int i = 0; i < 6; i++) {
        if (old[i]) setenv(names[i], old[i], 1); else unsetenv(names[i]);
        free(old[i]);
    }
    Obj *m = PyImport_ImportModule("blood_host");
    run = m ? PyObject_GetAttrString(m, "run") : NULL;
    if (m) Py_DecRef(m);
    ready = 1;
}

static void body(void) {
    for (;;) {
        Level *l = &levels[depth - 1];
        if (!ready) initialize();
        else if (depth == 1) PyEval_RestoreThread(thread);
        Reader r = {l->in.at, l->in.at + l->in.len};
        Obj *args = run ? decode(&r) : NULL, *tuple = args ? PyTuple_New(1) : NULL;
        if (tuple) PyTuple_SetItem(tuple, 0, args);
        Obj *answer = tuple ? PyObject_CallObject(run, tuple) : NULL;
        if (tuple) Py_DecRef(tuple);
        l->out.len = 0;
        if (!answer || encode(&l->out, answer, 0)) { PyErr_Print(); l->out.len = 0; put_tag(&l->out, 'N'); }
        if (answer) Py_DecRef(answer);
        if (depth == 1) thread = PyEval_SaveThread();
        l->calling = 0;
        bpyc_switch(&l->here, l->host);
    }
}

// What Blood calls.

/// Opens the library. Answers how long the text of the error is, 0 when it worked.
uint64_t bpyc_open(const char *library, const char *home_at, const char *path_at) {
    if (home) return 0;
    void *lib = dlopen(library, RTLD_NOW | RTLD_GLOBAL);
    if (!lib) { snprintf(error, sizeof error, "%s", dlerror()); return strlen(error); }
    const char *missing = NULL;
#define X(r, n, a) if (!(*(void **)&n = dlsym(lib, #n))) missing = #n;
    FUNCTIONS(X)
#undef X
#define X(n) if (!(n = dlsym(lib, #n))) missing = #n;
    DATA(X)
#undef X
#define X(n) if (!(errors[E_##n] = dlsym(lib, "PyExc_" #n))) missing = #n;
    ERRORS(X)
#undef X
    if (missing) { snprintf(error, sizeof error, "%s has no %s", library, missing); return strlen(error); }
    home = strdup(home_at); path = strdup(path_at);
    return 0;
}

void bpyc_error(uint8_t *into, uint64_t len) { memcpy(into, error, len); }

/// Starts a job: Python's `blood_host.run` gets the value. Answers 0 when too many are running.
uint32_t bpyc_start(const uint8_t *at, uint64_t len) {
    if (depth == DEPTH) return 0;
    Level *l = &levels[depth];
    if (!l->stack) {
        l->stack = mmap(NULL, STACK, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
        if (l->stack == MAP_FAILED) { l->stack = NULL; return 0; }
        mprotect(l->stack, 16384, PROT_NONE);
        uintptr_t top = ((uintptr_t)l->stack + STACK) & ~(uintptr_t)15;
#if defined(__x86_64__)
        void **s = (void **)top;
        *--s = 0;
        *--s = (void *)body;
        for (int i = 0; i < 6; i++) *--s = 0;
        *--s = 0;
        ((uint32_t *)s)[0] = 0x1f80; ((uint32_t *)s)[1] = 0x37f;
#else
        void **s = (void **)(top - 160);
        s[11] = (void *)body;
#endif
        l->here = s;
    }
    depth++;
    l->in.len = 0;
    put(&l->in, at, len);
    return 1;
}

/// Lets Python go on. Answers 1 when it asks for something, 0 when the job is done.
uint32_t bpyc_resume(void) {
    Level *l = &levels[depth - 1];
    bpyc_switch(&l->host, l->here);
    if (!l->calling) depth--;
    return l->calling;
}

/// The question, or the answer of the job that just ended.
uint64_t bpyc_len(uint32_t calling) { return levels[calling ? depth - 1 : depth].out.len; }
void bpyc_take(uint32_t calling, uint8_t *into, uint64_t len) { memcpy(into, levels[calling ? depth - 1 : depth].out.at, len); }

void bpyc_reply(const uint8_t *at, uint64_t len) {
    Level *l = &levels[depth - 1];
    l->in.len = 0;
    put(&l->in, at, len);
}
