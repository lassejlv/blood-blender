# SPDX-License-Identifier: GPL-3.0-or-later
"""font/names.blood: Adobe's list of glyph names, and the standard encoding.

    python3 pkg/curves/tools/glyph_names.py FOLDER       (with fonttools installed)

FOLDER holds glyphlist.txt and zapfdingbats.txt from https://github.com/adobe-type-tools/agl-aglfn.
FreeType puts both in one table and leaves out the names of more than one character.
"""
import os
import sys

from fontTools.ttLib.standardGlyphOrder import standardGlyphOrder

STANDARD = """space exclam quotedbl numbersign dollar percent ampersand quoteright parenleft parenright asterisk plus
comma hyphen period slash zero one two three four five six seven eight nine colon semicolon less equal greater question
at A B C D E F G H I J K L M N O P Q R S T U V W X Y Z bracketleft backslash bracketright asciicircum underscore
quoteleft a b c d e f g h i j k l m n o p q r s t u v w x y z braceleft bar braceright asciitilde""".split()
HIGH = """161 exclamdown cent sterling fraction yen florin section currency quotesingle quotedblleft guillemotleft
guilsinglleft guilsinglright fi fl 177 endash dagger daggerdbl periodcentered 182 paragraph bullet quotesinglbase
quotedblbase quotedblright guillemotright ellipsis perthousand 191 questiondown 193 grave acute circumflex tilde macron
breve dotaccent dieresis 202 ring cedilla 205 hungarumlaut ogonek caron emdash 225 AE 227 ordfeminine 232 Lslash Oslash
OE ordmasculine 241 ae 245 dotlessi 248 lslash oslash oe germandbls""".split()

names, notice = {}, []
for file in ("zapfdingbats.txt", "glyphlist.txt"):
    for line in open(os.path.join(sys.argv[1], file)):
        line = line.strip()
        if line.startswith("#"):
            if file == "glyphlist.txt" and len(notice) < 34:
                notice.append(line[1:].strip())
        elif line:
            name, value = line.split(";")
            if " " not in value:
                names[name] = value
standard, code = {32 + i: n for i, n in enumerate(STANDARD)}, 0
for word in HIGH:
    if word.isdigit():
        code = int(word)
    else:
        standard[code] = word
        code += 1
assert len(standard) == 149 and standard[251] == "germandbls" and standard[126] == "asciitilde"

out = ["// SPDX-License-Identifier: GPL-3.0-or-later AND BSD-3-Clause",
       "// Written by tools/glyph_names.py from the Adobe Glyph List, whose notice follows.", "//"]
out += [("// " + n).rstrip() for n in notice if not n.startswith("---")]
out += ["", "namespace curves.font", "",
        "/// `name;code` for every glyph name, in the order of the bytes of the name.",
        'const GLYPHS: str = " %s "' % " ".join("%s;%s" % (n, names[n]) for n in sorted(names)), "",
        "/// The glyph names of Adobe's standard encoding in the order of their codes, which is also the order of",
        "/// the first 149 strings that every CFF font shares.",
        'const STANDARD_NAMES: str = "%s"' % " ".join(standard[c] for c in sorted(standard)), "",
        "/// The 258 names that a `post` table knows by number.",
        'const MAC_NAMES: str = "%s"' % " ".join(standardGlyphOrder), "",
        "const STANDARD_CODES: [u8; 149] = [%s]" % ", ".join(str(c) for c in sorted(standard)), ""]
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "font", "names.blood")
open(path, "w").write("\n".join(out))
print(len(names), "names,", os.path.getsize(path), "bytes")
