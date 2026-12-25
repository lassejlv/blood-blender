# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_utils_previews.cc, the previews of makesrna/intern/rna_ID.cc and
# blenkernel/intern/preview_image.cc.
"""Previews of images that scripts load."""
from _blood import call

from .rna import class_of, function, getter, make, setter, struct

KINDS = ("IMAGE", "MOVIE", "BLEND", "FONT", "OBJECT_IO")
ICON, THUMB = 32, 256
_loaded = {}
SLOTS = {}


class Pixels:
    """One of the two sizes of a preview: its pixels as bytes, from the bottom row up."""
    __slots__ = ("w", "h", "bytes", "custom")

    def __init__(self):
        self.w = self.h = 0
        self.bytes = b""
        self.custom = False


def new(name):
    """Generate a new empty preview."""
    if name not in _loaded:
        cls = class_of(struct("ImagePreview"))
        for k, v in SLOTS.items():
            type.__setattr__(cls, k, v)
        _loaded[name] = make(cls, 0, "", {"icon": Pixels(), "image": Pixels(), "file": None})
    return _loaded[name]


def load(name, filepath, filetype, force_reload=False):
    """Generate a new preview from given file path."""
    if filetype not in KINDS:
        raise ValueError("expected a string in (%s), got '%s'" % (", ".join("'%s'" % k for k in KINDS), filetype))
    if force_reload:
        _loaded.pop(name, None)
    p = new(name)
    p._data["file"] = filepath, filetype
    return p


def release(name):
    """Release (free) a previously created preview."""
    _loaded.pop(name, None)


def ready(self, which):
    """`BKE_previewimg_ensure`: reads the file when somebody looks."""
    x = self._data[which]
    if x.bytes or not self._data.get("file") or self._data["file"][1] != "IMAGE":
        return x
    from .pixels import Own
    try:
        with open(self._data["file"][0], "rb") as f:
            image = Own.read(f.read())
    except (OSError, RuntimeError):
        return x
    planes = image.info()[3]
    w, h = image.size
    if w > THUMB or h > THUMB:
        k = min(THUMB / w, THUMB / h)
        image.scale(max(1, int(w * k)), max(1, int(h * k)))
        w, h = image.size
    image.set_bytes(premultiplied(image.bytes(), planes))
    if which == "icon":
        w, h = (ICON, h * ICON // w + 1) if w > h else (w * ICON // h + 1, ICON) if w < h else (ICON, ICON)
        image.scale(w, h)
    x.w, x.h, x.bytes = w, h, image.bytes()
    return x


def premultiplied(b, planes):
    """`IMB_premultiply_rect`"""
    b = bytearray(b)
    if planes == 3:
        b[3::4] = b"\xff" * (len(b) // 4)
        return b
    alpha = b[3::4]
    if alpha.count(alpha[0]) == len(alpha):
        by = bytes(v * alpha[0] >> 8 for v in range(256))
        for k in range(3):
            b[k::4] = b[k::4].translate(by)
        return b
    for k in range(3):
        b[k::4] = bytes(v * a >> 8 for v, a in zip(b[k::4], alpha))
    return b


for _which in ("icon", "image"):
    def _add(which):
        @getter("ImagePreview.%s_size" % which)
        def size(self):
            x = ready(self, which)
            return array(self, which + "_size", [x.w, x.h])

        @setter("ImagePreview.%s_size" % which)
        def set_size(self, v):
            x = self._data[which]
            x.w, x.h = (v[0], v[1]) if v[0] and v[1] else (0, 0)
            x.bytes = bytes(4 * x.w * x.h)
            x.custom = True

        def pixels(self):
            return array(self, which + "_pixels", memoryview(ready(self, which).bytes).cast("i").tolist())

        def set_pixels(self, v):
            from array import array as numbers
            x = self._data[which]
            whole(self, which + "_pixels", x.w * x.h, v)
            x.bytes = numbers("i", v).tobytes()
            x.custom = True

        def floats(self):
            from mathutils._base import single
            return array(self, which + "_pixels_float", single([b * single([1 / 255])[0] for b in ready(self, which).bytes]))

        def set_floats(self, v):
            x = self._data[which]
            whole(self, which + "_pixels_float", x.w * x.h * 4, v)
            x.bytes = bytes(min(max(int(255.0 * float(y) + 0.5), 0), 255) for y in v)
            x.custom = True

        # Their length is that of the image, which the table of types cannot say.
        SLOTS[which + "_pixels"], SLOTS[which + "_pixels_float"] = property(pixels, set_pixels), property(floats, set_floats)
        getter("ImagePreview.is_%s_custom" % which)(lambda self: self._data[which].custom)

        @setter("ImagePreview.is_%s_custom" % which)
        def set_custom(self, v):
            x = self._data[which]
            if x.custom != v:
                x.w = x.h = 0
                x.bytes = b""
                x.custom = v
    _add(_which)


def array(self, name, values):
    from .rna import bpy_prop_array
    return bpy_prop_array(self, struct("ImagePreview").find(name), values)


def whole(self, name, n, v):
    if len(v) != n:
        raise ValueError("bpy_struct: item.attr = val: sequences of dimension 0 should contain %d items, not %d" % (n, len(v)))


@getter("ImagePreview.icon_id")
def icon_id(self):
    """Without a window there are no icons."""
    import bpy
    if bpy.app.background:
        return 0
    return self._data.setdefault("id", 1000 + len(_loaded))


@function("ImagePreview.reload")
def reload(self):
    if self._data["icon"].custom or self._data["image"].custom:
        return
    self._data["icon"], self._data["image"] = Pixels(), Pixels()
