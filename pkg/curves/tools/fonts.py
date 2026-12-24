# SPDX-License-Identifier: GPL-3.0-or-later
"""fixtures/fonts: small fonts for the tests, cut out of the free fonts that come with Blender, and made up
where those have no example.

    python3 -m venv v && v/bin/pip install fonttools brotli
    v/bin/python pkg/curves/tools/fonts.py ~/blender/5.3/datafiles/fonts

Inter and the Noto fonts are under the SIL Open Font License, which fixtures/fonts/OFL.txt repeats.
"""
import copy
import os
import sys

from fontTools import subset
from fontTools.cffLib.CFFToCFF2 import convertCFFToCFF2
from fontTools.designspaceLib import AxisDescriptor, DesignSpaceDocument, SourceDescriptor
from fontTools.fontBuilder import FontBuilder
from fontTools.misc import eexec
from fontTools.misc.psCharStrings import T1CharString
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.qu2cuPen import Qu2CuPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent, GlyphCoordinates
from fontTools.varLib import build
from fontTools.varLib.instancer import instantiateVariableFont

SOURCE = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "fonts")
os.makedirs(OUT, exist_ok=True)


def cut(font, text, **options):
    o = subset.Options(layout_features=[], hinting=False, notdef_outline=True, name_IDs=[1, 2], glyph_names=False,
                       drop_tables=["GSUB", "GPOS", "GDEF", "STAT", "MVAR", "meta", "BASE", "VORG", "vhea", "vmtx"], **options)
    s = subset.Subsetter(o)
    s.populate(unicodes=[ord(c) for c in text])
    s.subset(font)
    return font


def save(font, name):
    font["head"].created = font["head"].modified = 0
    font.recalcTimestamp = False
    font.save(os.path.join(OUT, name), reorderTables=None)
    print(name, os.path.getsize(os.path.join(OUT, name)))


def inter():
    return TTFont(os.path.join(SOURCE, "Inter.woff2"))


def plain(weight, text):
    font = instantiateVariableFont(inter(), {"wght": weight, "opsz": 14})
    font.flavor = None
    font["OS/2"].usWeightClass = weight
    return cut(font, text)


ASCII = "".join(map(chr, range(32, 127)))
LATIN = ASCII + "éåøüÅØÆßñçÉœŒŸÿ–“”…\u00a0\u0301\u0308\u0323\u0327\u0302"
save(plain(400, LATIN), "plain.ttf")
save(plain(700, ASCII), "bold.ttf")
FEW = "abcABCéÅgQ&@ß1 "
font = plain(400, FEW)
font.flavor = "woff"
save(font, "packed.woff")

font = cut(inter(), FEW)
font.flavor = None
save(font, "varying.ttf")
# axes that cannot reach what the font says it is, so that Blender imitates the style, and no HVAR
font["OS/2"].usWeightClass = 1000
font["OS/2"].usWidthClass = 7
font["post"].italicAngle = -12
del font["HVAR"]
save(font, "beyond.ttf")
for tag, name in (("slnt", "slanted.ttf"), ("spac", "spaced.ttf"), ("wdth", "wide.ttf")):
    odd = copy.deepcopy(font)
    odd["OS/2"].usWeightClass = 400
    odd["post"].italicAngle = 0 if tag != "slnt" else 9
    axis = next(a for a in odd["fvar"].axes if a.axisTag == "opsz")
    axis.axisTag, odd["fvar"].instances = tag, []
    for rows in odd["gvar"].variations.values():
        for row in rows:
            if "opsz" in row.axes:
                row.axes[tag] = row.axes.pop("opsz")
    odd["avar"].segments[tag] = odd["avar"].segments.pop("opsz")
    save(odd, name)


def cff(font, name, matrix=None):
    """The same outlines as cubic curves in a CFF table."""
    order, glyphs = font.getGlyphOrder(), font.getGlyphSet()
    strings = {}
    for g in order:
        pen = T2CharStringPen(font["hmtx"][g][0] if g != order[1] else 0, glyphs)
        record = DecomposingRecordingPen(glyphs)
        glyphs[g].draw(record)
        record.replay(Qu2CuPen(pen, 0.5, all_cubic=True))
        strings[g] = pen.getCharString()
    b = FontBuilder(font["head"].unitsPerEm, isTTF=False)
    b.setupGlyphOrder(order)
    b.setupCharacterMap(font.getBestCmap())
    b.setupCFF(name, {"FullName": name} | ({"FontMatrix": matrix} if matrix else {}), strings, {})
    b.setupHorizontalMetrics({g: font["hmtx"][g] for g in order})
    b.setupHorizontalHeader(ascent=font["hhea"].ascent, descent=font["hhea"].descent)
    b.setupNameTable({"familyName": name, "styleName": "Regular"})
    b.setupOS2(sTypoAscender=font["OS/2"].sTypoAscender, sTypoDescender=font["OS/2"].sTypoDescender,
               usWinAscent=1984, usWinDescent=494)
    b.setupPost(keepGlyphNames=False)
    b.font["head"].xMin, b.font["head"].yMin = font["head"].xMin, font["head"].yMin
    b.font["head"].xMax, b.font["head"].yMax = font["head"].xMax, font["head"].yMax
    return b.font


save(cff(plain(400, FEW), "Names", [1 / 2048, 0, 0, 1 / 2048, 0, 0]), "names.otf")
save(cff(plain(400, "abAg "), "Leaning", [1 / 2048, 0, 0.0001, 0.0006, 10 / 2048, -20 / 2048]), "leaning.otf")
font = TTFont(os.path.join(SOURCE, "Noto Sans CJK Regular.woff2"))
font.flavor = None
save(cut(font, "Ag永愛あ한1가 "), "keyed.otf")

# CFF2 from two weights
FEWER = "abAg1 "
light, heavy = cff(plain(400, FEWER), "Two"), cff(plain(700, FEWER), "Two")


def compatible(a, b):
    """Keeps the glyphs whose curves match one to one."""
    from fontTools.pens.recordingPen import RecordingPen
    good = []
    for g in a.getGlyphOrder():
        r, s = RecordingPen(), RecordingPen()
        a.getGlyphSet()[g].draw(r)
        b.getGlyphSet()[g].draw(s)
        if [(o, len(p)) for o, p in r.value] == [(o, len(p)) for o, p in s.value]:
            good.append(g)
    return good


# straight from the quadratic outlines, whose points do match: one cubic for each
def cubic(font, name):
    order, glyphs = font.getGlyphOrder(), font.getGlyphSet()
    out = cff(font, name)
    from fontTools.pens.recordingPen import RecordingPen
    for g in order:
        record = DecomposingRecordingPen(glyphs)
        glyphs[g].draw(record)
        pen, at = T2CharStringPen(None, glyphs), None
        for op, points in record.value:
            if op == "qCurveTo":
                off = list(points[:-1])
                for i, c in enumerate(off):
                    end = points[-1] if i == len(off) - 1 else ((c[0] + off[i + 1][0]) / 2, (c[1] + off[i + 1][1]) / 2)
                    pen.curveTo(*[tuple(round(v) for v in p) for p in (
                        (at[0] + 2 / 3 * (c[0] - at[0]), at[1] + 2 / 3 * (c[1] - at[1])),
                        (end[0] + 2 / 3 * (c[0] - end[0]), end[1] + 2 / 3 * (c[1] - end[1])), end)])
                    at = end
            else:
                getattr(pen, op)(*points)
                if points:
                    at = points[-1]
        top = out["CFF "].cff.topDictIndex[0]
        top.CharStrings[g] = pen.getCharString(private=top.Private, globalSubrs=top.GlobalSubrs)
    return out


light, heavy = cubic(plain(400, FEWER), "Two"), cubic(plain(700, FEWER), "Two")
doc = DesignSpaceDocument()
axis = AxisDescriptor()
axis.name, axis.tag, axis.minimum, axis.default, axis.maximum = "Weight", "wght", 300, 300, 700
doc.addAxis(axis)
for font, at in ((light, 300), (heavy, 700)):
    source = SourceDescriptor()
    source.font, source.location, source.familyName = font, {"Weight": at}, "Two"
    doc.addSource(source)
two, _, _ = build(doc)
save(two, "second.otf")


# composite glyphs with everything a part can have
def square(x, y, w, h, curve=False):
    pen = TTGlyphPen(None)
    pen.moveTo((x, y))
    pen.lineTo((x, y + h))
    if curve:
        pen.qCurveTo((x + w // 2, y + h + h // 2), (x + w, y + h + 7), (x + w, y + h // 3))
    else:
        pen.lineTo((x + w, y + h))
    pen.lineTo((x + w, y))
    pen.closePath()
    return pen.glyph()


def part(name, x=0, y=0, flags=0x0002, scale=None, points=None):
    c = GlyphComponent()
    c.glyphName, c.flags = name, flags
    if points:
        c.firstPt, c.secondPt = points
    else:
        c.x, c.y = x, y
    if scale:
        c.transform = scale
    return c


def composite(*parts):
    g = Glyph()
    g.numberOfContours = -1
    g.components = list(parts)
    return g


b = FontBuilder(1000)
order = [".notdef", "box", "round", "offsets", "scaled", "scaledoffset", "turned", "points", "nested", "metrics", "empty", "far"]
b.setupGlyphOrder(order)
table = {ord("a") + i: g for i, g in enumerate(order[1:])}
b.setupCharacterMap(table)
b.setupGlyf({
    ".notdef": square(50, 0, 300, 700), "box": square(30, 0, 200, 300), "round": square(-40, -10, 333, 401, True),
    "offsets": composite(part("box", 13, -77), part("round", 412, 3)),
    "scaled": composite(part("box", 10, 20, 0x0002, [[0.7, 0], [0, 0.7]]), part("round", 300, 1, 0x1002, [[1.3, 0], [0, -0.41]])),
    "scaledoffset": composite(part("round", 311, 177, 0x0802, [[0.61, 0.13], [-0.27, 0.93]]), part("box", -55, 200, 0x0802, [[0.5, 0], [0, 0.25]])),
    "turned": composite(part("round", 5, -9, 0x0002, [[0.866, 0.5], [-0.5, 0.866]])),
    "points": composite(part("box", 9, 9), part("round", flags=0, points=(2, 1)), part("box", flags=0, points=(5, 0), scale=[[0.33, 0], [0, 0.33]])),
    "nested": composite(part("scaled", 100, 0), part("offsets", 0, 400, 0x0002, [[0.5, 0], [0, 0.5]])),
    "metrics": composite(part("round", 0, 0, 0x0202), part("box", 500, 0)),
    "empty": Glyph(), "far": composite(part("empty", 3, 3), part("box", 1000, -900)),
})
b.setupHorizontalMetrics({g: (411 + 37 * i, [50, 30, -40, 0, 17, 25, -11, 4, 60, -3, 0, 90][i]) for i, g in enumerate(order)})
b.setupHorizontalHeader(ascent=0, descent=0)
b.setupNameTable({"familyName": "Parts", "styleName": "Regular"})
b.setupOS2(sTypoAscender=0, sTypoDescender=0, usWinAscent=901, usWinDescent=233)
b.setupPost()
save(b.font, "parts.ttf")

# character maps of other kinds, in the same font
parts = os.path.join(OUT, "parts.ttf")


def maps(name, tables, post=3.0):
    f = TTFont(parts)
    t = newTable("cmap")
    t.tableVersion, t.tables = 0, []
    for platform, encoding, form, codes in tables:
        s = CmapSubtable.newSubtable(form)
        s.platformID, s.platEncID, s.language, s.format, s.reserved, s.nGroups = platform, encoding, 0, form, 0, 0
        s.cmap = codes
        t.tables.append(s)
    f["cmap"] = t
    f["post"].formatType = post
    if post == 2.0:
        f["post"].extraNames, f["post"].mapping = [], {}
    save(f, name)


roman = {c: g for c, g in table.items()}
maps("map_mac.ttf", [(1, 0, 6, roman)])
maps("map_symbol.ttf", [(3, 0, 4, {0xF000 + c: g for c, g in roman.items()} | {0x61: "round"})])
maps("map_wide.ttf", [(3, 1, 4, {0x61: "box"}), (3, 10, 12, {0x62: "box", 0x1F600: "round"}), (0, 3, 4, {0x63: "round"})])

f = TTFont(parts)
names = ["A", "eacute", "uni0416", "u1F600", "Delta", "B.alt", "hyphen", "germandbls", "C", "D", "E"]
f.setGlyphOrder([".notdef"] + names)
new = TTFont(parts)
swap = dict(zip(order[1:], names))
swap[".notdef"] = ".notdef"
g2 = {swap[k]: new["glyf"][k] for k in order}
for g in g2.values():
    if g.isComposite():
        for c in g.components:
            c.glyphName = swap[c.glyphName]
f["glyf"].glyphs = g2
f["glyf"].glyphOrder = f.getGlyphOrder()
f["hmtx"].metrics = {swap[k]: new["hmtx"].metrics[k] for k in order}
t = newTable("cmap")
t.tableVersion, t.tables = 0, []
s = CmapSubtable.newSubtable(0)
s.platformID, s.platEncID, s.language, s.cmap = 1, 0, 0, {c: ".notdef" for c in range(256)} | {0x7A: "A"}
t.tables.append(s)
f["cmap"] = t
f["post"].formatType, f["post"].extraNames, f["post"].mapping = 2.0, [], {}
save(f, "map_names.ttf")

# Type 1, with what Blender's own font does not use
SUBRS = [[3, 0, "callothersubr", "pop", "pop", "setcurrentpoint", "return"], [0, 1, "callothersubr", "return"],
         [0, 2, "callothersubr", "return"], ["return"], [1, 3, "callothersubr", "pop", "callsubr", "return"],
         [100, "hlineto", "return"]]
CHARS = {
    "A": [40, 700, "hsbw", 0, 50, "hstem", 0, 60, "vstem", 0, 0, "rmoveto", 200, 600, "rlineto", 200, -600, "rlineto",
          "closepath", 150, 100, "rmoveto", 5, "callsubr", 80, "vlineto", -100, "hlineto", "closepath", "endchar"],
    # a flat curve, new hints on the way, and a fraction
    "B": [30, 650, "hsbw", 0, 40, "hstem", 10, "hmoveto", 1, "callsubr", 100, -5, "rmoveto", 2, "callsubr", -70, 2, "rmoveto", 2, "callsubr",
          40, 3, "rmoveto", 2, "callsubr", 30, 0, "rmoveto", 2, "callsubr", 30, 0, "rmoveto", 2, "callsubr", 40, -3, "rmoveto", 2, "callsubr",
          30, -2, "rmoveto", 2, "callsubr", 50, 210, -5, 0, "callsubr", 3, 4, "callsubr", 20, 50, "vstem", 0, 400, "rlineto", 301, 3, "div", 77, 7, "div", "rlineto",
          -100, 20, -40, 30, -50, -10, "rrcurveto", -20, 5, 30, 60, "vhcurveto", 44, 33, 22, -11, "hvcurveto", "closepath", "endchar"],
    "acute": [20, 5, 333, 0, "sbw", 100, 500, "rmoveto", 50, 100, "rlineto", 60, "hlineto", -70, -100, "rlineto", "closepath", "endchar"],
    "a": [55, 500, "hsbw", 70, "vmoveto", 300, "hlineto", 300, "vlineto", -300, "hlineto", "closepath", "endchar"],
    "aacute": [55, 500, "hsbw", 33, 120, 70, 97, 194, "seac"],
    "adieresis": [10, 480, "hsbw", "dotsection", 0, 10, 100, 10, 200, 10, "vstem3", 0, 10, 100, 10, 200, 10, "hstem3", 100, "hmoveto",
                  60000, 1200, "div", 50, "rlineto", 100, "vlineto", "closepath", "endchar"],
    ".notdef": [0, 250, "hsbw", "endchar"], "space": [0, 250, "hsbw", "endchar"],
    "uni0416": [-30, 900, "hsbw", 10, 10, "rmoveto", 800, "hlineto", 700, "vlineto", -800, "hlineto", "closepath", "endchar"],
    "C.swash": [0, 600, "hsbw", 500, "vlineto", 500, "hlineto", "closepath", "endchar"],
}


def type1(path, matrix, box, hexadecimal, lenIV):
    def packed(program):
        s = T1CharString(program=list(program))
        s.compile()
        return eexec.encrypt(b"\0" * lenIV + s.bytecode, 4330)[0]

    lines = [b"dup /Private 9 dict dup begin", b"/RD {string currentfile exch readstring pop} executeonly def",
             b"/ND {noaccess def} executeonly def", b"/NP {noaccess put} executeonly def", b"/BlueValues [] def",
             b"/lenIV %d def" % lenIV, b"/password 5839 def", b"/Subrs %d array" % len(SUBRS)]
    for i, s in enumerate(SUBRS):
        d = packed(s)
        lines.append(b"dup %d %d RD " % (i, len(d)) + d + b" NP")
    lines += [b"ND", b"2 index /CharStrings %d dict dup begin" % len(CHARS)]
    for name, s in CHARS.items():
        d = packed(s)
        lines.append(b"/%s %d RD " % (name.encode(), len(d)) + d + b" ND")
    lines += [b"end", b"end", b"readonly put", b"noaccess put", b"dup/FontName get exch definefont pop", b"mark currentfile closefile", b""]
    clear = ("%%!PS-AdobeFont-1.0: Made 1.0\n%% a comment (with /FontBBox [9 9 9 9])\n12 dict begin\n/FontInfo 3 dict dup begin\n"
             "/FullName (Made \\(for\\) tests) readonly def\n/isFixedPitch false def\nend readonly def\n/FontName /Made def\n"
             "/PaintType 0 def\n/FontType 1 def\n/FontMatrix %s readonly def\n/Encoding 256 array\n"
             "0 1 255 {1 index exch /.notdef put} for\ndup 65 /A put\ndup 97 /a put\nreadonly def\n%scurrentdict end\n"
             "currentfile eexec\n" % (matrix, "/FontBBox %s readonly def\n" % box if box else "")).encode()
    secret = eexec.encrypt(b"\x01\x02\x03\x04" + b"\n".join(lines), 55665)[0]
    zeros = b"\n" + (b"0" * 64 + b"\n") * 8 + b"cleartomark\n"
    if hexadecimal:
        h = secret.hex().encode()
        secret = b"\n".join(h[i:i + 64] for i in range(0, len(h), 64))
        data = clear + secret + zeros
    else:
        def segment(kind, d):
            return bytes([128, kind]) + len(d).to_bytes(4, "little") + d
        data = segment(1, clear) + segment(2, secret) + segment(1, zeros) + bytes([128, 3])
    with open(os.path.join(OUT, path), "wb") as out:
        out.write(data)
    print(path, len(data))


type1("made.pfa", "[0.001 0 0 0.001 0 0]", "{-100 -210.5 1000 888.25}", True, 4)
type1("made.pfb", "[0.0005 0 0.0001 0.0004 0.01 0]", "[-100 -200 1000 900]", False, 0)
