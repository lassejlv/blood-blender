# SPDX-License-Identifier: GPL-3.0-or-later
"""Says where two files of facts.py differ: python same.py WANT.json GOT.json"""
import json
import sys


def differ(at, a, b, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a.keys() | b.keys():
            if k not in a or k not in b:
                out.append("%s.%s: only in %s" % (at, k, "the first" if k in a else "the second"))
            else:
                differ("%s.%s" % (at, k), a[k], b[k], out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append("%s: %d items, %d items" % (at, len(a), len(b)))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                differ("%s[%d]" % (at, i), x, y, out)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(a - b) > 1e-6 * max(1, abs(a)):
            out.append("%s: %r, %r" % (at, a, b))
    elif a != b:
        out.append("%s: %r, %r" % (at, a, b))


found = []
differ("", *(json.load(open(p)) for p in sys.argv[1:3]), found)
print("\n".join(sorted(found)[:60]) if found else "SAME")
print(len(found), "differences")
