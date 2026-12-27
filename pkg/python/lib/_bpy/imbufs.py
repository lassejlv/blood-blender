# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/generic/imbuf_py_api.cc.
"""`imbuf`: images that are not data-blocks."""
import ctypes
import os
import sys
import types

from _blood import call

from .images import density, planes_of
from .native import fixed, takes
from .pixels import Own

#: What Blender answers for `imbuf.file_types`: extensions, then whether it reads and writes files and memory.
FILES = {"NONE": ((), 0, 0, 0, 0), "PNG": ((".png",), 1, 1, 1, 1), "TGA": ((".tga", ".tpic"), 1, 1, 1, 1), "JPEG": ((".jpg", ".jpeg"), 1, 1, 1, 0), "BMP": ((".bmp", ".dib"), 1, 1, 1, 1),
         "OPEN_EXR": ((".exr",), 1, 1, 1, 1), "IRIS": ((".sgi", ".rgb", ".rgba", ".bw"), 1, 1, 1, 1), "PSD": ((".psd", ".pdd", ".psb"), 1, 0, 1, 0), "JPEG2000": ((".jp2", ".j2c"), 1, 1, 1, 0),
         "HDR": ((".hdr",), 1, 1, 1, 1), "TIFF": ((".tif", ".tiff", ".tx"), 1, 1, 1, 1), "CINEON": ((".cin",), 1, 1, 1, 0), "DPX": ((".dpx",), 1, 1, 1, 1), "DDS": ((".dds",), 1, 0, 1, 0),
         "WEBP": ((".webp",), 1, 1, 1, 1), "AVIF": ((".avif",), 1, 1, 1, 1)}
#: How the image formats of scenes call them.
FORMATS = {"TGA": "TARGA"}


class ImBufFileType:
    """File type information."""
    __slots__ = ("_id",)

    def __new__(cls, *args, **kw):
        raise TypeError("cannot create 'ImBufFileType' instances")

    id = fixed(lambda self: self._id)
    file_extensions = fixed(lambda self: FILES[self._id][0])
    has_read_file = fixed(lambda self: bool(FILES[self._id][1]))
    has_write_file = fixed(lambda self: bool(FILES[self._id][2]))
    has_read_memory = fixed(lambda self: bool(FILES[self._id][3]))
    has_write_memory = fixed(lambda self: bool(FILES[self._id][4]))

    def __repr__(self):
        return "<ImBufFileType: id='%s'>" % self._id

    def __hash__(self):
        return list(FILES).index(self._id)


ImBufFileType.__module__ = "builtins"


def file_type(name):
    self = object.__new__(ImBufFileType)
    self._id = name
    return self


file_types = types.MappingProxyType({n: file_type(n) for n in FILES})


class Buffer(ctypes.Structure):
    """`Py_buffer`"""
    _fields_ = [("buf", ctypes.c_void_p), ("obj", ctypes.c_void_p), ("len", ctypes.c_ssize_t), ("itemsize", ctypes.c_ssize_t), ("readonly", ctypes.c_int), ("ndim", ctypes.c_int),
                ("format", ctypes.c_char_p), ("shape", ctypes.POINTER(ctypes.c_ssize_t)), ("strides", ctypes.POINTER(ctypes.c_ssize_t)), ("suboffsets", ctypes.POINTER(ctypes.c_ssize_t)),
                ("internal", ctypes.c_void_p)]


class ImBufBuffer:
    """Context manager for pixel buffer access."""
    __slots__ = ("_image", "_write", "_region", "_entered", "_memory")
    __hash__ = None

    def __new__(cls, *args, **kw):
        raise TypeError("cannot create 'ImBufBuffer' instances")

    def __repr__(self):
        if self._image._own is None:
            return "<ImBufBuffer: invalid>"
        return "<ImBufBuffer: size=(%d, %d), entered=%d>" % (*self._image.size, self._entered)

    def __enter__(self):
        if self._entered:
            raise RuntimeError("ImBufBuffer context is already entered")
        image = self._image
        w, h, floats = image._info()[:3]
        size = 4 if floats else 1
        data = bytearray(image._own.floats() if floats else image._own.bytes())
        self._memory = (ctypes.c_char * len(data)).from_buffer(data), data
        x0, y0, x1, y1 = (0, 0, w, h) if self._region is None else clamped(self._region, w, h)
        shape = (ctypes.c_ssize_t * 3)(y1 - y0, x1 - x0, 4)
        strides = (ctypes.c_ssize_t * 3)(w * 4 * size, 4 * size, size)
        b = Buffer()
        b.buf = ctypes.addressof(self._memory[0]) + (y0 * w + x0) * 4 * size
        b.len, b.itemsize, b.readonly, b.ndim = shape[0] * shape[1] * 4 * size, size, not self._write, 3
        b.format, b.shape, b.strides = b"f" if floats else b"B", shape, strides
        make = ctypes.pythonapi.PyMemoryView_FromBuffer
        make.restype, make.argtypes = ctypes.py_object, [ctypes.POINTER(Buffer)]
        view = make(ctypes.byref(b))
        self._memory += (b, shape, strides, view)
        KEPT[id(view)] = self._memory[:2]
        self._entered = True
        image._users += 1
        return view

    def __exit__(self, *args):
        if self._entered:
            self._entered = False
            self._image._users -= 1
            self._put()
            KEPT.pop(id(self._memory[-1]), None)
            self._memory = None

    def _put(self):
        if self._write and self._image._own is not None:
            data = self._memory[1]
            if self._image._info()[2]:
                self._image._own.set_floats(memoryview(bytes(data)).cast("f"))
            else:
                self._image._own.set_bytes(data)


ImBufBuffer.__module__ = "builtins"
KEPT = {}


def clamped(region, w, h):
    (x0, y0), (x1, y1) = region
    x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    return min(max(x0, 0), w), min(max(y0, 0), h), min(max(x1, 0), w), min(max(y1, 0), h)


def pair(name, v, at, word="int"):
    if not isinstance(v, (tuple, list)):
        raise TypeError("%s() argument %d must be 2-item sequence, not %s" % (name, at, type(v).__name__))
    if len(v) != 2:
        raise TypeError("%s() argument %d must be sequence of length 2, not %d" % (name, at, len(v)))
    for x in v:
        if not hasattr(x, "__index__"):
            raise TypeError("'%s' object cannot be interpreted as an integer" % type(x).__name__)
    return int(v[0]), int(v[1])


def choice(v, among):
    if not isinstance(v, str):
        raise TypeError("expected a string, got %s" % type(v).__name__)
    if v not in among:
        raise ValueError("expected a string in (%s), got '%s'" % (", ".join("'%s'" % x for x in among), v))
    return v


class ImBuf:
    """An image buffer."""
    __slots__ = ("_own", "_users", "_path", "_type", "_ppm", "_quality", "_compress")

    def __new__(cls, *args, **kw):
        raise TypeError("cannot create 'ImBuf' instances")

    def _live(self, modify=False):
        if modify and self._users > 0 and self._own is not None:
            raise BufferError("ImBuf cannot be modified while pixel buffers are exported")
        if self._own is None:
            raise ReferenceError("ImBuf data of type ImBuf has been freed")

    def _info(self):
        self._live()
        return self._own.info()

    def resize(self, *args, **kw):
        """Resize the image in-place."""
        self._live(True)
        resize(self, args, kw)

    def crop(self, *args, **kw):
        """Crop the image in-place."""
        self._live(True)
        crop(self, args, kw)

    def with_buffer(self, *args, **kw):
        """Return a context manager for direct access to the pixel buffer."""
        self._live()
        return with_buffer(self, args, kw)

    def convert_buffer_type(self, *args, **kw):
        """Convert the pixel buffer type in-place."""
        self._live(True)
        convert(self, args, kw)

    def free(self):
        """Clear image data immediately."""
        if self._users > 0:
            raise BufferError("ImBuf cannot be modified while pixel buffers are exported")
        self._own = None

    def copy(self):
        """Create a copy of the image."""
        self._live()
        new = image(self._own.copy(), self._path, self._type)
        new._ppm, new._quality, new._compress = self._ppm, self._quality, self._compress
        return new

    __copy__ = copy

    def __deepcopy__(self, memo):
        return self.copy()

    size = fixed(lambda self: tuple(self._info()[:2]))
    planes = fixed(lambda self: self._info()[3] * 8)
    channels = fixed(lambda self: self._live() or 4)
    buffer_type = fixed(lambda self: "FLOAT" if self._info()[2] else "BYTE")

    @property
    def ppm(self):
        self._live()
        return self._ppm

    @ppm.setter
    def ppm(self, v):
        self._live()
        try:
            v = tuple(v)
        except TypeError:
            raise TypeError("ppm") from None
        if len(v) != 2:
            raise TypeError("ppm: invalid sequence length. expected 2, got %d" % len(v))
        v = float(v[0]), float(v[1])
        if v[0] <= 0 or v[1] <= 0:
            raise ValueError("invalid ppm value")
        self._ppm = v

    @property
    def filepath(self):
        self._live()
        return self._path

    @filepath.setter
    def filepath(self, v):
        self._live()
        self._path = path_of(v)

    @property
    def file_type(self):
        self._live()
        return self._type

    @file_type.setter
    def file_type(self, v):
        self._live()
        if not isinstance(v, str):
            raise TypeError("bad argument type for built-in operation")
        if v not in FILES:
            raise ValueError("unknown file type: '%s'" % v)
        self._type = v

    def __repr__(self):
        if self._own is None:
            return "<imbuf: address=0x0>"
        return "<imbuf: address=0x%x, filepath='%s', size=(%d, %d)>" % (id(self._own), self._path, *self.size)

    def __hash__(self):
        return id(self._own)


def percent(name):
    slot = "_" + name

    def read(self):
        self._live()
        return getattr(self, slot)

    def write(self, v):
        self._live()
        if not hasattr(v, "__index__"):
            raise TypeError("'%s' object cannot be interpreted as an integer" % type(v).__name__)
        setattr(self, slot, min(max(int(v), 0), 100))
    return property(read, write)


ImBuf.quality, ImBuf.compress = percent("quality"), percent("compress")
ImBuf.__module__ = "builtins"


def image(own, path="", type="PNG"):
    self = object.__new__(ImBuf)
    self._own, self._users, self._path, self._type = own, 0, path, type
    self._ppm, self._quality, self._compress = (2834.645751953125, 2834.645751953125), 90, 15
    return self


def resize(self, args, kw):
    @takes("resize", "size", "method")
    def run(size, method="FAST"):
        size = pair("resize", size, 1)
        choice(method, ("FAST", "BILINEAR"))
        if size[0] <= 0 or size[1] <= 0:
            raise ValueError("resize: Image size cannot be below 1 (%d, %d)" % size)
        self._own.scale(*size, method == "FAST")
    run(*args, **kw)


def crop(self, args, kw):
    @takes("crop", "min max")
    def run(min, max):
        (x0, y0), (x1, y1) = pair("crop", min, 1), pair("crop", max, 2)
        w, h = self.size
        if not (0 <= x0 <= x1 < w and 0 <= y0 <= y1 < h):
            raise ValueError("ImBuf crop min/max not in range")
        self._own.crop(x0, y0, x1, y1)
    run(*args, **kw)


def with_buffer(self, args, kw):
    @takes("with_buffer", "", "write region")
    def run(write=False, region=None):
        b = object.__new__(ImBufBuffer)
        b._image, b._write, b._region, b._entered, b._memory = self, bool(write), region, False, None
        return b
    return run(*args, **kw)


def convert(self, args, kw):
    @takes("convert_buffer_type", "buffer_type")
    def run(buffer_type):
        choice(buffer_type, ("BYTE", "FLOAT"))
        if (buffer_type == "FLOAT") != self._info()[2]:
            self._own.convert(buffer_type == "FLOAT")
    run(*args, **kw)


def path_of(v):
    try:
        v = os.fspath(v)
    except TypeError:
        raise TypeError("bad argument type for built-in operation") from None
    return os.fsdecode(v)


@takes("new", "size", "planes buffer_type")
def new(size, planes=32, buffer_type="BYTE"):
    """Create a new image."""
    size = pair("new", size, 1)
    choice(buffer_type, ("BYTE", "FLOAT"))
    if size[0] <= 0 or size[1] <= 0:
        raise ValueError("new: Image size cannot be below 1 (%d, %d)" % size)
    if planes not in (8, 16, 24, 32):
        raise ValueError("new: planes must be 8, 16, 24 or 32, got %d" % planes)
    return image(Own.new(*size, planes // 8, buffer_type == "FLOAT"))


def decoded(data, path):
    """An image from the bytes of a file, or nothing."""
    kind = call("img.kind", data)
    if not kind:
        return None
    try:
        own = Own.read(data)
    except RuntimeError:
        return None
    planes = planes_of(data, FORMATS.get(kind, kind))
    if planes:
        own.planes(planes)
    new = image(own, path, kind)
    new._ppm = tuple(density(data))
    return new


@takes("load", "filepath")
def load(filepath):
    """Load an image from a file."""
    path = path_of(filepath)
    try:
        with open(path, "rb") as f:
            data = f.read()
    except IsADirectoryError:
        data = b""
    except OSError as e:
        raise OSError("load: %s, failed to open file '%s'" % (e.strerror, path)) from None
    new = decoded(data, path)
    if new is None:
        raise ValueError("load: Unable to recognize image format for file '%s'" % path)
    return new


@takes("load_from_buffer", "buffer")
def load_from_buffer(buffer):
    """Load an image from a buffer."""
    try:
        data = bytes(memoryview(buffer))
    except TypeError:
        raise TypeError("load_from_buffer: expected a buffer, unsupported type %s" % type(buffer).__name__) from None
    new = decoded(data, "")
    if new is None:
        raise ValueError("load_from_buffer: Unable to load image from memory")
    return new


@takes("file_type_from_buffer", "buffer")
def file_type_from_buffer(buffer):
    """Detect the file type from a buffer."""
    try:
        data = bytes(memoryview(buffer))
    except TypeError:
        raise TypeError("file_type_from_buffer: expected a buffer, unsupported type %s" % type(buffer).__name__) from None
    return file_types.get(call("img.kind", data))


def an_image(name, v):
    if not isinstance(v, ImBuf):
        raise TypeError("%s() argument 1 must be ImBuf, not %s" % (name, type(v).__name__))
    return v


def encoded(im, kind):
    from .images import settings_for
    w, h, floats, planes = im._info()[:4]
    settings = settings_for(FORMATS.get(kind, kind), floats, planes)
    if kind in ("JPEG", "WEBP", "AVIF", "JPEG2000"):
        settings["quality"] = im._quality
    if kind == "PNG":
        settings["compression"] = im._compress
    return im._own.write(settings)


@takes("write", "image", "filepath")
def write(image, filepath=None):
    """Write an image."""
    an_image("write", image)._live()
    if not FILES[image._type][2]:
        raise ValueError("write: file type '%s' does not support writing to a file" % image._type)
    path = image._path if filepath is None else path_of(filepath)
    try:
        data = encoded(image, image._type)
        with open(path, "wb") as f:
            f.write(data)
    except (OSError, RuntimeError):
        raise OSError("write: Unable to write image file (Success) '%s'" % path) from None


@takes("write_to_buffer", "image file")
def write_to_buffer(image, file):
    """Write an image to a file object."""
    an_image("write_to_buffer", image)._live()
    if image._type != "NONE" and not FILES[image._type][4]:
        raise ValueError("write_to_buffer: file type '%s' does not support writing to memory" % image._type)
    if image._type == "NONE":
        image._type = "PNG"
    file.write(memoryview(encoded(image, image._type)))


module = types.ModuleType("imbuf", "This module provides access to Blender's image manipulation API.")
module.types = types.ModuleType("imbuf.types", "This module provides access to image buffer types.")
module.types.ImBuf, module.types.ImBufBuffer, module.types.ImBufFileType = ImBuf, ImBufBuffer, ImBufFileType
for _f in (new, load, load_from_buffer, file_type_from_buffer, write, write_to_buffer):
    setattr(module, _f.__name__, _f)
module.file_types = file_types
