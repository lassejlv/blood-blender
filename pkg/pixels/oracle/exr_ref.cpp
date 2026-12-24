// SPDX-License-Identifier: GPL-3.0-or-later
// The reference for pkg/pixels/exr: writes test files with OpenEXR's C++ library and prints what the
// library reads from a file, so that both can be compared with pixels.exr.
//
//   exr_ref gen DIR              every test file
//   exr_ref gen DIR small        the smaller ones that are committed as fixtures
//   exr_ref dump FILE OUT        the samples of all parts and levels, in a fixed order
//   exr_ref hash FILE...         "FILE fnv1a64" of that dump
//   exr_ref copy FILE OUT CODEC  reads the file and writes it with another codec
//   exr_ref time FILE THREADS    milliseconds to read and to write the file, the best of several
//
// Build against OpenEXR 3.4.10 (the version Blender 5.3.1 has): see exr.py.
#include <ImfArray.h>
#include <ImfChannelList.h>
#include <ImfDeepFrameBuffer.h>
#include <ImfDeepScanLineInputPart.h>
#include <ImfDeepScanLineOutputPart.h>
#include <ImfDeepTiledInputPart.h>
#include <ImfDeepTiledOutputPart.h>
#include <ImfFrameBuffer.h>
#include <ImfHeader.h>
#include <ImfInputPart.h>
#include <ImfMultiPartInputFile.h>
#include <ImfMultiPartOutputFile.h>
#include <ImfMultiView.h>
#include <ImfOutputPart.h>
#include <ImfPartType.h>
#include <ImfPreviewImage.h>
#include <ImfStandardAttributes.h>
#include <ImfBytesAttribute.h>
#include <ImfCompressionAttribute.h>
#include <ImfDeepImageStateAttribute.h>
#include <ImfDoubleAttribute.h>
#include <ImfLineOrderAttribute.h>
#include <ImfTileDescriptionAttribute.h>
#include <ImfFloatVectorAttribute.h>
#include <ImfOpaqueAttribute.h>
#include <ImfRationalAttribute.h>
#include <ImfStringVectorAttribute.h>
#include <ImfThreading.h>
#include <ImfTiledInputPart.h>
#include <ImfTiledOutputPart.h>
#include <half.h>

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

using namespace Imf;
using namespace Imath;
typedef std::vector<char> Bytes;

// OpenEXR 3.4.10 fills these tables when it packs, or unpacks B44, but not when it unpacks B44A: a
// program that starts with a B44A file whose channels are pLinear reads zeros.
extern "C" void exrcore_ensure_b44_tables ();

static const char *CODECS[] = {"none", "rle", "zips", "zip", "piz", "pxr24", "b44", "b44a", "dwaa", "dwab", "htj2k256", "htj2k32"};

static size_t size_of (PixelType t) { return t == HALF ? 2 : 4; }

/// A plane of samples of one channel in one level.
struct Plane { std::string name; PixelType type; int xs, ys, w, h; Bytes data; };
struct Level { int lx, ly, w, h; std::vector<Plane> planes; std::vector<unsigned> counts; };
struct Part { Header header; std::vector<Level> levels; };

static uint32_t rnd (uint32_t &s) { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }

/// Smooth ramps with a flat corner, a noisy band and, when asked for, every kind of odd value.
static double sample (int kind, int x, int y, int w, int h, int c, uint32_t &seed)
{
    double u = (x + 0.5) / w, v = (y + 0.5) / h;
    if (kind == 1) return (rnd (seed) % 100000) / 50000.0 - 0.5;
    if (u < 0.3 && v < 0.4) return 0.25 * c;
    double s = 0.6 + 0.5 * std::sin (5 * u + 3 * v + c) * std::cos (4 * v - c) + 0.2 * u * v;
    if (v > 0.7) s += (rnd (seed) % 1000) / 4000.0;
    if (u > 0.8 && v < 0.3) s *= 30;
    return s;
}

static void put (Plane &p, size_t i, double s, int kind, uint32_t &seed)
{
    char *to = p.data.data () + i * size_of (p.type);
    if (p.type == HALF) {
        half v = float (s);
        uint16_t b = v.bits ();
        if (kind == 2 && rnd (seed) % 5 == 0) b = uint16_t (rnd (seed) >> 7);
        memcpy (to, &b, 2);
    } else if (p.type == FLOAT) {
        float v = float (s);
        uint32_t b;
        memcpy (&b, &v, 4);
        if (kind == 2 && rnd (seed) % 5 == 0) b = rnd (seed) * 2654435761u;
        memcpy (to, &b, 4);
    } else {
        uint32_t b = uint32_t (std::fabs (s) * 1000);
        if (kind == 2 && rnd (seed) % 5 == 0) b = rnd (seed) * 2654435761u;
        memcpy (to, &b, 4);
    }
}

static void fill_level (Level &l, const Header &h, int kind, uint32_t seed)
{
    int c = 0;
    for (auto i = h.channels ().begin (); i != h.channels ().end (); ++i, ++c) {
        Plane p;
        p.name = i.name ();
        p.type = i.channel ().type;
        p.xs = i.channel ().xSampling;
        p.ys = i.channel ().ySampling;
        p.w = l.w / p.xs;
        p.h = l.h / p.ys;
        size_t n = size_t (p.w) * p.h;
        if (!l.counts.empty ()) {
            n = 0;
            for (unsigned k : l.counts) n += k;
        }
        p.data.resize (n * size_of (p.type));
        for (size_t k = 0; k < n; k++)
            put (p, k, l.counts.empty () ? sample (kind, k % p.w, k / p.w, p.w, p.h, c, seed) : sample (kind, k % 31, k / 31, 31, 40, c, seed), kind, seed);
        l.planes.push_back (p);
    }
}

static bool is_deep (const Header &h) { return h.hasType () && isDeepData (h.type ()); }
static bool is_tiled (const Header &h) { return h.hasTileDescription () && (!h.hasType () || isTiled (h.type ())); }

static FrameBuffer buffer_of (Level &l, const Box2i &dw)
{
    FrameBuffer fb;
    for (auto &p : l.planes) {
        size_t b = size_of (p.type);
        fb.insert (p.name, Slice::Make (p.type, p.data.data (), dw.min, l.w, l.h, b, b * p.w, p.xs, p.ys));
    }
    return fb;
}

struct DeepPointers { std::vector<std::vector<char *>> p; };

static DeepFrameBuffer deep_buffer_of (Level &l, const Box2i &dw, DeepPointers &ptrs)
{
    DeepFrameBuffer fb;
    fb.insertSampleCountSlice (Slice::Make (UINT, l.counts.data (), dw.min, l.w, l.h));
    ptrs.p.resize (l.planes.size ());
    for (size_t c = 0; c < l.planes.size (); c++) {
        auto &p = l.planes[c];
        size_t b = size_of (p.type), at = 0;
        ptrs.p[c].resize (l.counts.size ());
        for (size_t i = 0; i < l.counts.size (); i++) {
            ptrs.p[c][i] = p.data.data () + at * b;
            at += l.counts[i];
        }
        char *base = (char *) ptrs.p[c].data () - sizeof (char *) * (ptrdiff_t (dw.min.x) + ptrdiff_t (dw.min.y) * l.w);
        fb.insert (p.name, DeepSlice (p.type, base, sizeof (char *), sizeof (char *) * l.w, b));
    }
    return fb;
}

static void write_parts (std::vector<Part> &parts, const std::string &path)
{
    std::vector<Header> headers;
    for (auto &p : parts) headers.push_back (p.header);
    MultiPartOutputFile out (path.c_str (), headers.data (), int (headers.size ()), false);
    for (int i = 0; i < int (parts.size ()); i++) {
        Part &p = parts[i];
        const Header &h = out.header (i);
        Box2i dw = h.dataWindow ();
        if (is_deep (h) && is_tiled (h)) {
            DeepTiledOutputPart o (out, i);
            for (auto &l : p.levels) {
                DeepPointers ptrs;
                Box2i lw = o.dataWindowForLevel (l.lx, l.ly);
                o.setFrameBuffer (deep_buffer_of (l, lw, ptrs));
                o.writeTiles (0, o.numXTiles (l.lx) - 1, 0, o.numYTiles (l.ly) - 1, l.lx, l.ly);
            }
        } else if (is_deep (h)) {
            DeepScanLineOutputPart o (out, i);
            DeepPointers ptrs;
            o.setFrameBuffer (deep_buffer_of (p.levels[0], dw, ptrs));
            o.writePixels (p.levels[0].h);
        } else if (is_tiled (h)) {
            TiledOutputPart o (out, i);
            for (auto &l : p.levels) {
                o.setFrameBuffer (buffer_of (l, o.dataWindowForLevel (l.lx, l.ly)));
                o.writeTiles (0, o.numXTiles (l.lx) - 1, 0, o.numYTiles (l.ly) - 1, l.lx, l.ly);
            }
        } else {
            OutputPart o (out, i);
            o.setFrameBuffer (buffer_of (p.levels[0], dw));
            o.writePixels (p.levels[0].h);
        }
    }
}

template <class T> static void levels_of (T &in, std::vector<Level> &out)
{
    auto add = [&] (int lx, int ly) {
        Level l;
        l.lx = lx;
        l.ly = ly;
        l.w = in.levelWidth (lx);
        l.h = in.levelHeight (ly);
        out.push_back (l);
    };
    if (in.levelMode () == RIPMAP_LEVELS) {
        for (int ly = 0; ly < in.numYLevels (); ly++)
            for (int lx = 0; lx < in.numXLevels (); lx++) add (lx, ly);
    } else
        for (int l = 0; l < in.numLevels (); l++) add (l, l);
}

static void empty_planes (Level &l, const Header &h, bool deep)
{
    size_t total = 0;
    for (unsigned k : l.counts) total += k;
    for (auto i = h.channels ().begin (); i != h.channels ().end (); ++i) {
        Plane p;
        p.name = i.name ();
        p.type = i.channel ().type;
        p.xs = i.channel ().xSampling;
        p.ys = i.channel ().ySampling;
        p.w = l.w / p.xs;
        p.h = l.h / p.ys;
        p.data.resize ((deep ? total : size_t (p.w) * p.h) * size_of (p.type));
        l.planes.push_back (std::move (p));
    }
}

static std::vector<Part> read_parts (const std::string &path)
{
    MultiPartInputFile in (path.c_str ());
    std::vector<Part> out;
    for (int i = 0; i < in.parts (); i++) {
        Part p;
        p.header = in.header (i);
        const Header &h = p.header;
        Box2i dw = h.dataWindow ();
        if (is_tiled (h) && is_deep (h)) {
            DeepTiledInputPart f (in, i);
            levels_of (f, p.levels);
            for (auto &l : p.levels) {
                l.counts.resize (size_t (l.w) * l.h);
                Box2i lw = f.dataWindowForLevel (l.lx, l.ly);
                DeepPointers none;
                f.setFrameBuffer (deep_buffer_of (l, lw, none));
                f.readPixelSampleCounts (0, f.numXTiles (l.lx) - 1, 0, f.numYTiles (l.ly) - 1, l.lx, l.ly);
                empty_planes (l, h, true);
                DeepPointers ptrs;
                f.setFrameBuffer (deep_buffer_of (l, lw, ptrs));
                f.readPixelSampleCounts (0, f.numXTiles (l.lx) - 1, 0, f.numYTiles (l.ly) - 1, l.lx, l.ly);
                f.readTiles (0, f.numXTiles (l.lx) - 1, 0, f.numYTiles (l.ly) - 1, l.lx, l.ly);
            }
        } else if (is_deep (h)) {
            DeepScanLineInputPart f (in, i);
            Level l;
            l.lx = l.ly = 0;
            l.w = dw.max.x - dw.min.x + 1;
            l.h = dw.max.y - dw.min.y + 1;
            l.counts.resize (size_t (l.w) * l.h);
            DeepPointers none;
            f.setFrameBuffer (deep_buffer_of (l, dw, none));
            f.readPixelSampleCounts (dw.min.y, dw.max.y);
            empty_planes (l, h, true);
            DeepPointers ptrs;
            f.setFrameBuffer (deep_buffer_of (l, dw, ptrs));
            f.readPixelSampleCounts (dw.min.y, dw.max.y);
            f.readPixels (dw.min.y, dw.max.y);
            p.levels.push_back (std::move (l));
        } else if (is_tiled (h)) {
            TiledInputPart f (in, i);
            levels_of (f, p.levels);
            for (auto &l : p.levels) {
                empty_planes (l, h, false);
                f.setFrameBuffer (buffer_of (l, f.dataWindowForLevel (l.lx, l.ly)));
                f.readTiles (0, f.numXTiles (l.lx) - 1, 0, f.numYTiles (l.ly) - 1, l.lx, l.ly);
            }
        } else {
            InputPart f (in, i);
            Level l;
            l.lx = l.ly = 0;
            l.w = dw.max.x - dw.min.x + 1;
            l.h = dw.max.y - dw.min.y + 1;
            empty_planes (l, h, false);
            f.setFrameBuffer (buffer_of (l, dw));
            f.readPixels (dw.min.y, dw.max.y);
            p.levels.push_back (std::move (l));
        }
        out.push_back (std::move (p));
    }
    return out;
}

static void word (Bytes &out, uint32_t v) { for (int i = 0; i < 4; i++) out.push_back (char (v >> (8 * i))); }

static Bytes dump (const std::vector<Part> &parts)
{
    Bytes out;
    word (out, uint32_t (parts.size ()));
    for (auto &p : parts) {
        word (out, uint32_t (p.levels.size ()));
        for (auto &l : p.levels) {
            for (uint32_t v : {l.lx, l.ly, l.w, l.h}) word (out, v);
            for (unsigned k : l.counts) word (out, k);
            for (auto &c : l.planes) {
                out.insert (out.end (), c.name.begin (), c.name.end ());
                out.push_back (0);
                out.push_back (char (c.type));
                out.insert (out.end (), c.data.begin (), c.data.end ());
            }
        }
    }
    return out;
}

static uint64_t fnv (const Bytes &b)
{
    uint64_t h = 0xcbf29ce484222325ull;
    for (char c : b) h = (h ^ uint8_t (c)) * 0x100000001b3ull;
    return h;
}

struct Chan { const char *name; PixelType type; int xs = 1, ys = 1; bool linear = false; };

static const std::vector<Chan> MIXED = {{"A", HALF}, {"B", HALF}, {"G", HALF}, {"R", HALF}, {"Z", FLOAT}, {"id", UINT}};
static const std::vector<Chan> LUMA = {{"BY", HALF, 2, 2}, {"RY", HALF, 2, 2}, {"Y", HALF}, {"depth", FLOAT, 1, 2}, {"n", UINT, 2, 1}};
static const std::vector<Chan> SPARSE = {{"BY", HALF, 4, 4}, {"RY", FLOAT, 4, 4}, {"Y", HALF}};

static Header header (int w, int h, int x, int y, const std::vector<Chan> &ch, int codec, LineOrder order)
{
    Header out (Box2i (V2i (0, 0), V2i (99, 59)), Box2i (V2i (x, y), V2i (x + w - 1, y + h - 1)), 1, V2f (0, 0), 1, order, Compression (codec));
    for (auto &c : ch) out.channels ().insert (c.name, Channel (c.type, c.xs, c.ys, c.linear));
    return out;
}

static std::vector<unsigned> counts (int n, uint32_t seed)
{
    std::vector<unsigned> out;
    for (int i = 0; i < n; i++) {
        uint32_t r = rnd (seed);
        out.push_back (r % 3 == 0 ? 0 : r / 7 % 6);
    }
    return out;
}

static Part scanline (Header h, int kind, uint32_t seed)
{
    Part p;
    Box2i dw = h.dataWindow ();
    Level l;
    l.lx = l.ly = 0;
    l.w = dw.max.x - dw.min.x + 1;
    l.h = dw.max.y - dw.min.y + 1;
    if (is_deep (h)) l.counts = counts (l.w * l.h, seed);
    fill_level (l, h, kind, seed);
    p.header = h;
    p.levels.push_back (l);
    return p;
}

static int levels (int n, LevelRoundingMode r)
{
    int out = 1;
    while ((r == ROUND_UP ? (1 << (out - 1)) < n : (n >> out) > 0)) out++;
    return out;
}

static int level_size (int n, int l, LevelRoundingMode r)
{
    int s = r == ROUND_UP ? (n + (1 << l) - 1) >> l : n >> l;
    return s < 1 ? 1 : s;
}

static Part tiled (Header h, TileDescription t, int kind, uint32_t seed)
{
    Part p;
    h.setTileDescription (t);
    Box2i dw = h.dataWindow ();
    int w = dw.max.x - dw.min.x + 1, rows = dw.max.y - dw.min.y + 1;
    auto add = [&] (int lx, int ly) {
        Level l;
        l.lx = lx;
        l.ly = ly;
        l.w = level_size (w, lx, t.roundingMode);
        l.h = level_size (rows, ly, t.roundingMode);
        if (is_deep (h)) l.counts = counts (l.w * l.h, seed + lx * 77 + ly);
        fill_level (l, h, kind, seed + lx * 13 + ly);
        p.levels.push_back (l);
    };
    if (t.mode == ONE_LEVEL) add (0, 0);
    if (t.mode == MIPMAP_LEVELS)
        for (int i = 0; i < levels (std::max (w, rows), t.roundingMode); i++) add (i, i);
    if (t.mode == RIPMAP_LEVELS)
        for (int y = 0; y < levels (rows, t.roundingMode); y++)
            for (int x = 0; x < levels (w, t.roundingMode); x++) add (x, y);
    p.header = h;
    return p;
}

static void write_one (Part p, const std::string &path)
{
    if (is_tiled (p.header) && !p.header.hasType ()) p.header.setType (TILEDIMAGE);
    if (!p.header.hasType ()) p.header.setType (SCANLINEIMAGE);
    std::vector<Part> v = {p};
    write_parts (v, path);
    std::cout << path << std::endl;
}

static void all_attributes (Header &h)
{
    h.insert ("a_box2f", Box2fAttribute (Box2f (V2f (0.5f, -1), V2f (2, 3.25f))));
    h.insert ("a_box2i", Box2iAttribute (Box2i (V2i (-1, 2), V2i (3, 4))));
    const unsigned char raw[5] = {1, 2, 0, 255, 7};
    h.insert ("a_bytes", BytesAttribute (5, raw, "hint"));
    Chromaticities c (V2f (0.7347f, 0.2653f), V2f (0, 1), V2f (0.0001f, -0.077f), V2f (0.32168f, 0.33767f));
    addChromaticities (h, c);
    h.insert ("a_compression", CompressionAttribute (PIZ_COMPRESSION));
    h.insert ("a_deep", DeepImageStateAttribute (DIS_TIDY));
    h.insert ("a_double", DoubleAttribute (1.0 / 3));
    addEnvmap (h, ENVMAP_CUBE);
    h.insert ("a_floats", FloatVectorAttribute (std::vector<float>{1, 0.1f, -3e30f}));
    h.insert ("a_int", IntAttribute (-12345));
    addKeyCode (h, KeyCode (1, 2, 3, 4, 5, 6, 20));
    h.insert ("a_lineOrder", LineOrderAttribute (RANDOM_Y));
    M33f m3;
    M44f m4;
    M33d d3;
    M44d d4;
    for (int i = 0; i < 9; i++) { m3[i / 3][i % 3] = i / 7.0f; d3[i / 3][i % 3] = i / 7.0; }
    for (int i = 0; i < 16; i++) { m4[i / 4][i % 4] = i / 9.0f; d4[i / 4][i % 4] = i / 9.0; }
    h.insert ("a_m33f", M33fAttribute (m3));
    h.insert ("a_m33d", M33dAttribute (d3));
    addWorldToCamera (h, m4);
    h.insert ("a_m44d", M44dAttribute (d4));
    PreviewRgba px[6];
    for (int i = 0; i < 6; i++) px[i] = PreviewRgba (i, 50 + i, 100 + i, 255 - i);
    h.setPreviewImage (PreviewImage (3, 2, px));
    addFramesPerSecond (h, Rational (24000, 1001));
    addOwner (h, "Ægir & co");
    addMultiView (h, StringVector{"left", "right", ""});
    h.insert ("a_tiledesc", TileDescriptionAttribute (TileDescription (64, 32, MIPMAP_LEVELS, ROUND_UP)));
    addTimeCode (h, TimeCode (1, 2, 3, 4, true));
    h.insert ("a_v2i", V2iAttribute (V2i (1, -2)));
    h.insert ("a_v2f", V2fAttribute (V2f (1.5f, -2)));
    h.insert ("a_v2d", V2dAttribute (V2d (1.5, -2)));
    h.insert ("a_v3i", V3iAttribute (V3i (1, -2, 3)));
    h.insert ("a_v3f", V3fAttribute (V3f (1.5f, -2, 3)));
    h.insert ("a_v3d", V3dAttribute (V3d (1.5, -2, 3)));
    h.insert ("a_unknown", OpaqueAttribute ("madeup", 6, "\1\2\3\0\4"));
}

static void deep_files (const std::string &n, int c, bool small, uint32_t &seed)
{
    for (int order = 0; order < 2; order++) {
        Header h = header (small ? 17 : 31, small ? 11 : 23, -5, 7, MIXED, c, LineOrder (order));
        h.setType (DEEPSCANLINE);
        write_one (scanline (h, 0, ++seed), n + (order ? "_deep_dec.exr" : "_deep.exr"));
        h.setType (DEEPTILE);
        write_one (tiled (h, TileDescription (8, 9, order ? MIPMAP_LEVELS : ONE_LEVEL), 0, ++seed), n + (order ? "_deeptile_mip.exr" : "_deeptile.exr"));
    }
}

static void gen (const std::string &dir, bool small)
{
    uint32_t seed = 1;
    const int W = small ? 35 : 67, H = small ? 34 : 45;
    for (int c = 0; c < 12; c++) {
        std::string n = dir + "/" + CODECS[c];
        // Levels and parts do not depend on the codec: the small set has them for four.
        const bool layouts = !small || c == 0 || c == 4 || c == 7 || c == 8;
        for (int order = 0; order < (layouts ? 2 : 1); order++) {
            const char *o = order ? "_dec" : "";
            write_one (scanline (header (W, H, -5, 7, MIXED, c, LineOrder (order)), 0, ++seed), n + "_mixed" + o + ".exr");
        }
        write_one (scanline (header (W, H, 0, 0, MIXED, c, INCREASING_Y), 2, ++seed), n + "_odd.exr");
        write_one (scanline (header (small ? 17 : 40, H - 1, 0, 0, MIXED, c, INCREASING_Y), 1, ++seed), n + "_noise.exr");
        write_one (scanline (header (1, 1, 3, 4, MIXED, c, INCREASING_Y), 0, ++seed), n + "_one.exr");
        write_one (scanline (header (3, small ? 35 : 70, 0, 0, MIXED, c, INCREASING_Y), 0, ++seed), n + "_thin.exr");
        if (c < 10) {
            write_one (scanline (header (small ? 32 : 64, small ? 36 : 48, -4, 6, LUMA, c, INCREASING_Y), 0, ++seed), n + "_luma.exr");
            write_one (scanline (header (small ? 32 : 64, small ? 36 : 48, 4, -8, SPARSE, c, INCREASING_Y), 0, ++seed), n + "_sparse.exr");
        }
        const PixelType types[] = {UINT, HALF, FLOAT};
        for (PixelType t : types) {
            const char *tn = t == UINT ? "uint" : t == HALF ? "half" : "float";
            write_one (scanline (header (small ? 50 : 130, small ? 18 : 33, 0, 0, {{"V", t}}, c, INCREASING_Y), 0, ++seed), n + "_" + tn + ".exr");
        }
        write_one (scanline (header (small ? 30 : 61, small ? 33 : 40, 0, 0, {{"B", HALF, 1, 1, true}, {"G", HALF, 1, 1, true}, {"R", HALF, 1, 1, true}}, c, INCREASING_Y), 0, ++seed), n + "_linear.exr");
        write_one (tiled (header (W, H, -5, 7, MIXED, c, INCREASING_Y), TileDescription (20, 13), 0, ++seed), n + "_tiled.exr");
        if (c < 3) deep_files (n, c, small, seed);
        if (!layouts) continue;
        write_one (tiled (header (W, H, 0, 0, MIXED, c, DECREASING_Y), TileDescription (16, 16, MIPMAP_LEVELS, ROUND_DOWN), 0, ++seed), n + "_mipdown.exr");
        write_one (tiled (header (W, H, 0, 0, MIXED, c, RANDOM_Y), TileDescription (32, 32, MIPMAP_LEVELS, ROUND_UP), 0, ++seed), n + "_mipup.exr");
        write_one (tiled (header (small ? 21 : 37, small ? 11 : 21, 0, 0, MIXED, c, INCREASING_Y), TileDescription (small ? 8 : 16, 8, RIPMAP_LEVELS, ROUND_DOWN), 0, ++seed), n + "_ripdown.exr");
        write_one (tiled (header (small ? 21 : 37, small ? 11 : 21, 0, 0, MIXED, c, DECREASING_Y), TileDescription (small ? 8 : 16, 8, RIPMAP_LEVELS, ROUND_UP), 0, ++seed), n + "_ripup.exr");
        // Parts of different kinds, codecs and sizes in one file.
        std::vector<Part> parts;
        Header a = header (small ? 20 : 50, small ? 17 : 30, 0, 0, MIXED, c, INCREASING_Y);
        a.setName ("beauty");
        a.setView ("left");
        a.setType (SCANLINEIMAGE);
        parts.push_back (scanline (a, 0, ++seed));
        Header b = header (small ? 13 : 33, small ? 20 : 40, 5, -3, {{"Z", FLOAT}}, ZIP_COMPRESSION, DECREASING_Y);
        b.setName ("depth");
        b.setType (SCANLINEIMAGE);
        parts.push_back (scanline (b, 0, ++seed));
        Header t = header (small ? 18 : 40, small ? 18 : 40, 0, 0, MIXED, c, INCREASING_Y);
        t.setName ("tiles");
        t.setType (TILEDIMAGE);
        parts.push_back (tiled (t, TileDescription (16, 16, MIPMAP_LEVELS), 0, ++seed));
        Header d = header (12, 9, 0, 0, MIXED, c < 3 ? c : 2, INCREASING_Y);
        d.setName ("deep");
        d.setType (DEEPSCANLINE);
        parts.push_back (scanline (d, 0, ++seed));
        write_parts (parts, n + "_parts.exr");
        std::cout << n + "_parts.exr" << std::endl;
    }
    Header h = header (5, 4, 0, 0, {{"a channel with a name that is longer than thirty one bytes.R", HALF}, {"b", UINT}}, 0, INCREASING_Y);
    all_attributes (h);
    write_one (scanline (h, 0, ++seed), dir + "/attributes.exr");
}

int main (int argc, char **argv)
try {
    exrcore_ensure_b44_tables ();
    std::string verb = argc > 2 ? argv[1] : "";
    if (verb == "gen") {
        gen (argv[2], argc > 3 && !strcmp (argv[3], "small"));
    } else if (verb == "dump" && argc == 4) {
        Bytes b = dump (read_parts (argv[2]));
        std::ofstream (argv[3], std::ios::binary).write (b.data (), b.size ());
    } else if (verb == "hash") {
        int bad = 0;
        for (int i = 2; i < argc; i++) {
            std::string name = argv[i];
            try {
                printf ("%s %016llx\n", name.substr (name.rfind ('/') + 1).c_str (), (unsigned long long) fnv (dump (read_parts (name))));
            } catch (const std::exception &e) {
                printf ("%s FAILED %s\n", name.substr (name.rfind ('/') + 1).c_str (), e.what ());
                bad = 1;
            }
        }
        return bad;
    } else if (verb == "copy" && argc == 5) {
        std::vector<Part> parts = read_parts (argv[2]);
        for (int c = 0; c < 12; c++)
            for (auto &p : parts)
                if (!strcmp (argv[4], CODECS[c]) && !is_deep (p.header)) p.header.compression () = Compression (c);
        write_parts (parts, argv[3]);
    } else if (verb == "time" && argc == 4) {
        setGlobalThreadCount (atoi (argv[3]));
        double r = 1e9, w = 1e9;
        std::vector<Part> parts;
        for (int i = 0; i < 7; i++) {
            auto t0 = std::chrono::steady_clock::now ();
            parts = read_parts (argv[2]);
            auto t1 = std::chrono::steady_clock::now ();
            write_parts (parts, "/dev/shm/exr_ref_time.exr");
            auto t2 = std::chrono::steady_clock::now ();
            r = std::min (r, std::chrono::duration<double, std::milli> (t1 - t0).count ());
            w = std::min (w, std::chrono::duration<double, std::milli> (t2 - t1).count ());
        }
        printf ("read %.2f ms, write %.2f ms\n", r, w);
    } else {
        fprintf (stderr, "usage: exr_ref gen DIR [small] | dump FILE OUT | hash FILE... | copy FILE OUT CODEC | time FILE THREADS\n");
        return 2;
    }
    return 0;
} catch (const std::exception &e) {
    fprintf (stderr, "exr_ref: %s\n", e.what ());
    return 1;
}
