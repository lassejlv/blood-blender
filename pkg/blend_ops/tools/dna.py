# SPDX-License-Identifier: GPL-3.0-or-later
"""dna.py: the structs and blocks of an uncompressed .blend file."""
import os
import re
import struct

RENAMES = re.findall(r'owner: "(\w*)", old: "(\w+)", new: "(\w+)"', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "blendfile", "renames.blood")).read())
STRUCTS = {old: new for owner, old, new in RENAMES if not owner}
FIELDS = {(owner, old): new for owner, old, new in RENAMES if owner}


class Blend:
    def __init__(s, path):
        d = s.d = open(path, 'rb').read()
        assert d[:7] == b'BLENDER', d[:20]
        at = int(d[7:9])
        s.blocks = []
        while at < len(d):
            code = d[at:at+4]
            sdna, old, size, nr = struct.unpack_from('<iQqq', d, at+4)
            s.blocks.append((code, sdna, old, size, nr, at+32))
            at += 32 + size
            if code == b'ENDB':
                break
        s.dna(next(b for b in s.blocks if b[0] == b'DNA1'))
        s.by_old = {b[2]: b for b in s.blocks}

    def dna(s, b):
        d = s.d
        at = base = b[5]
        assert d[at:at+8] == b'SDNANAME'
        at += 8

        def strings(at):
            n, = struct.unpack_from('<i', d, at)
            at += 4
            out = []
            for _ in range(n):
                e = d.index(b'\0', at)
                out.append(d[at:e].decode())
                at = e+1
            return out, base + ((at-base+3) & ~3)
        s.names, at = strings(at)
        assert d[at:at+4] == b'TYPE'
        s.types, at = strings(at+4)
        # With the names of the source, not those that files keep.
        s.types = [STRUCTS.get(t, t) for t in s.types]
        assert d[at:at+4] == b'TLEN'
        at += 4
        s.lens = struct.unpack_from('<%dh' % len(s.types), d, at)
        at += 2*len(s.types)
        at = base + ((at-base+3) & ~3)
        assert d[at:at+4] == b'STRC'
        n, = struct.unpack_from('<i', d, at+4)
        at += 8
        s.structs, s.struct = [], {}
        for _ in range(n):
            t, k = struct.unpack_from('<hh', d, at)
            at += 4
            off, fields = 0, []
            for _ in range(k):
                ft, fn = struct.unpack_from('<hh', d, at)
                at += 4
                name = s.names[fn]
                ptr = name.startswith('*') or name.startswith('(')
                bare = re.match(r"[*(]*(\w+)", name).group(1)
                name = name.replace(bare, FIELDS.get((s.types[t], bare), bare), 1)
                size, count = (8 if ptr else s.lens[ft]), 1
                for m in re.findall(r'\[(\d+)\]', name):
                    count *= int(m)
                fields.append((off, s.types[ft], name, size, count, ptr))
                off += size*count
            s.structs.append(s.types[t])
            s.struct[s.types[t]] = (off, fields)

    def place(s, st, off):
        """Path, type, size, count, index and the rest of the offset, for what is at an offset of a struct."""
        for o, t, name, size, count, ptr in s.struct[st][1]:
            if o <= off < o + size*count:
                clean = re.sub(r'\[\d+\]', '', name.strip('*()'))
                i = (off - o)//size
                path = clean + ('[%d]' % i if count > 1 else '')
                if not ptr and t in s.struct:
                    p, *rest = s.place(t, (off-o) % size)
                    return (path + '.' + p, *rest)
                return path, ('*' if ptr else '') + t, size, count, i, off - o - i*size
        raise KeyError((st, off))
