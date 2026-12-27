# SPDX-License-Identifier: GPL-3.0-or-later
"""Pixels that belong to no data-block: those of previews and of `imbuf`."""
from _blood import call

_free = []
_count = 0


class Own:
    """An image of the program that goes when nobody holds it."""
    __slots__ = ("n",)

    def __init__(self):
        global _count
        if _free:
            self.n = _free.pop()
        else:
            self.n, _count = _count, _count + 1

    def __del__(self):
        try:
            call("img.free", True, self.n)
            _free.append(self.n)
        except Exception:
            pass

    @classmethod
    def read(cls, data, space=""):
        self = cls()
        call("img.read", True, self.n, data, space)
        return self

    @classmethod
    def new(cls, w, h, planes=4, floats=False):
        self = cls()
        call("img.new", True, self.n, w, h, [0.0, 0.0, 0.0, 0.0], floats, planes)
        return self

    def info(self):
        return call("img.info", True, self.n)

    @property
    def size(self):
        return tuple(self.info()[:2])

    def scale(self, w, h, fast=False):
        call("img.scale", True, self.n, w, h, fast)

    def crop(self, *box):
        call("img.crop", True, self.n, *box)

    def bytes(self):
        return bytes(call("img.raw", True, self.n))

    def planes(self, n):
        call("img.planes", True, self.n, n)

    def convert(self, to_floats):
        call("img.convert", True, self.n, to_floats)

    def write(self, settings):
        return call("img.write", True, self.n, settings)

    def set_bytes(self, v):
        call("img.put_raw", True, self.n, bytes(v))

    def floats(self):
        return memoryview(call("img.raw", True, self.n)).cast("f")

    def set_floats(self, v):
        call("img.put_raw", True, self.n, v)

    def copy(self):
        new = Own()
        call("img.copy", True, self.n, True, new.n)
        return new
