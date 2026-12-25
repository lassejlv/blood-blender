# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/makesrna/intern/rna_image.cc and rna_image_api.cc.
"""Images: made and loaded by scripts. The document knows where an image comes from. Its pixels are read when a script
first asks for them, and stay here until it saves them."""
import os

from _blood import call

from .data import new_block
from .rna import CollectionSource, bpy_prop_array, class_of, function, getter, make as make_struct, raw_getter, setter, sources, struct

struct("Image").find("pixels").is_array = True
#: What Blender keeps with the pixels, by image: the file format, pixels a metre.
KEPT = {}
#: Images whose file could not be read.
BAD = set()
SIGNS = ((b"\x89PNG", "PNG"), (b"\xff\xd8", "JPEG"), (b"v/1\x01", "OPEN_EXR"), (b"II*\0", "TIFF"), (b"MM\0*", "TIFF"), (b"BM", "BMP"), (b"#?", "HDR"), (b"SDPX", "DPX"), (b"XPDS", "DPX"),
         (b"\x80\x2a\x5f\xd7", "CINEON"), (b"\x01\xda", "IRIS"), (b"\0\0\0\x0cjP", "JPEG2000"))


def format_of(data):
    for sign, name in SIGNS:
        if data.startswith(sign):
            return name
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return "AVIF" if data[4:12] == b"ftypavif" else "TARGA"


def planes_of(data, format):
    """How many channels the file has, for the formats whose reader does not say so."""
    if format == "BMP":
        return 4 if int.from_bytes(data[28:30], "little") == 32 else 3
    if format == "HDR":
        return 4
    if format == "WEBP":
        has = data[20] & 16 if data[12:16] == b"VP8X" else int.from_bytes(data[21:25], "little") >> 28 & 1 if data[12:16] == b"VP8L" else 0
        return 4 if has else 3
    if format == "OPEN_EXR":
        at = data.find(b"channels\0chlist\0") + 20
        names = []
        while data[at]:
            end = data.index(b"\0", at)
            names.append(data[at:end].decode())
            at = end + 17
        return 4 if "A" in names else 3 if len(names) > 1 else 1
    return None


def full_path(image, path=None):
    import bpy
    return bpy.path.abspath(image.filepath if path is None else path)


def field(image, name):
    return call("doc.get", image._id, name)


def ready(image):
    """Reads or makes the pixels when they are not there yet, and says whether there are any."""
    n = image._id
    if call("img.has", False, n):
        return True
    if n in BAD:
        return False
    if image.source == "GENERATED":
        make(image, KEPT.get(n, {}).get("planes", 4))
        return True
    try:
        data = KEPT.get(n, {}).get("packed")
        if data is None:
            with open(full_path(image), "rb") as f:
                data = f.read()
        call("img.read", False, n, data, field(image, "colorspace_settings.name"))
    except (OSError, RuntimeError):
        BAD.add(n)
        return False
    w, h, floats, planes, dirty, space = call("img.info", False, n)
    KEPT[n] = {**KEPT.get(n, {}), "format": format_of(data), "ppm": density(data)}
    planes = planes_of(data, KEPT[n]["format"])
    if planes:
        call("img.planes", False, n, planes)
    if not field(image, "colorspace_settings.name"):
        call("doc.set", n, "colorspace_settings.name", space)
    if KEPT[n]["format"] in ("OPEN_EXR", "HDR"):
        call("doc.set", n, "alpha_mode", "PREMUL")
    return True


def density(data):
    """Pixels a metre, for the formats that say so in a fixed place."""
    if data[:2] == b"BM":
        return [float(int.from_bytes(data[k:k + 4], "little")) for k in (38, 42)]
    return [2834.645751953125] * 2


def info(image):
    return call("img.info", False, image._id) if ready(image) else (0, 0, False, 0, False, "")


def forget(image):
    call("img.free", False, image._id)
    BAD.discard(image._id)


def make(image, planes):
    call("img.new", False, image._id, field(image, "generated_width"), field(image, "generated_height"),
         [float(x) for x in field(image, "generated_color")], bool(field(image, "use_generated_float")), planes)


def create(name, width, height, alpha, float_buffer, is_data, tiled):
    image = new_block("IMAGE", name)
    n = image._id
    for k, v in (("source", "TILED" if tiled else "GENERATED"), ("generated_type", "BLANK"), ("generated_width", width), ("generated_height", height), ("generated_color", [0.0, 0.0, 0.0, 1.0]),
                 ("use_generated_float", float_buffer), ("colorspace_settings.name", "Non-Color" if is_data else "Linear Rec.709" if float_buffer else "sRGB")):
        call("doc.set", n, k, v)
    KEPT[n] = {"format": "PNG", "planes": 4 if alpha else 3}
    make(image, KEPT[n]["planes"])
    return image


def load(collection, path, check_existing):
    import bpy
    full = bpy.path.abspath(path)
    if check_existing:
        for i in collection:
            if i.source != "GENERATED" and bpy.path.abspath(i.filepath) == full:
                return i
    try:
        open(full, "rb").close()
    except OSError as e:
        raise RuntimeError("Error: Cannot read '%s': %s\n" % (path, e.strerror)) from None
    image = new_block("IMAGE", os.path.basename(full))
    call("doc.set", image._id, "filepath", path)
    return image


@getter("Image.size")
def size(self):
    return bpy_prop_array(self, struct("Image").find("size"), list(info(self)[:2]))


@getter("Image.resolution")
def resolution(self):
    from mathutils import Vector
    return Vector(KEPT.get(self._id, {}).get("ppm", [2834.645751953125] * 2) if ready(self) else (0, 0))


@getter("Image.channels")
def channels(self):
    return 4 if ready(self) else 0


@getter("Image.depth")
def depth(self):
    _, _, floats, planes, _, _ = info(self)
    return planes * (32 if floats else 8)


@getter("Image.is_float")
def is_float(self):
    return info(self)[2]


@getter("Image.is_dirty")
def is_dirty(self):
    return call("img.has", False, self._id) and info(self)[4]


@getter("Image.has_data")
def has_data(self):
    return call("img.has", False, self._id)


@getter("Image.type")
def type_of(self):
    return "UV_TEST" if field(self, "source") == "GENERATED" else "IMAGE"


@getter("Image.file_format")
def file_format(self):
    ready(self)
    return KEPT.get(self._id, {}).get("format", "TARGA")


@setter("Image.file_format")
def set_file_format(self, value):
    if value != "FFMPEG":
        KEPT.setdefault(self._id, {})["format"] = value


@raw_getter("Image.pixels")
def pixels_raw(self):
    return memoryview(call("img.get", False, self._id)).cast("f").tolist() if ready(self) else []


@getter("Image.pixels")
def pixels(self):
    n = info(self)[0] * info(self)[1] * 4
    return bpy_prop_array(self, struct("Image").find("pixels"), None, 0, (n,))


@setter("Image.pixels")
def set_pixels(self, value):
    from array import array
    w, h = info(self)[:2]
    if len(value) != w * h * 4:
        raise ValueError("bpy_struct: item.attr = val: Image.pixels: array length cannot be changed to %d (expected %d)" % (len(value), w * h * 4))
    if value:
        call("img.set", False, self._id, memoryview(array("f", value)))


@getter("Image.filepath_raw")
def filepath_raw(self):
    return field(self, "filepath")


@setter("Image.filepath_raw")
def set_filepath_raw(self, value):
    call("doc.set", self._id, "filepath", value)


@setter("Image.filepath")
def set_filepath(self, value):
    call("doc.set", self._id, "filepath", value)
    forget(self)


for _n in ("source", "generated_type", "generated_width", "generated_height", "generated_color", "use_generated_float"):
    def _set(self, value, n=_n):
        call("doc.set", self._id, n, value)
        forget(self)
    setter("Image." + _n)(_set)


def fail(image, path=None):
    raise RuntimeError("Error: Image '%s' could not be saved to '%s'\n" % (image.name, field(image, "filepath") if path is None else path))


def settings_for(format, floats, planes):
    """`BKE_image_format_from_imbuf`"""
    depth = "32" if format in ("OPEN_EXR", "HDR") else "16" if floats and format in ("PNG", "TIFF", "JPEG2000") else "8"
    return {"file_format": format, "color_mode": {1: "BW", 3: "RGB"}.get(planes, "RGBA"), "color_depth": depth}


def written(image, path, quality):
    """Writes the pixels as a file in the format of the image."""
    settings = settings_for(file_format(image), *info(image)[2:4])
    if quality:
        settings["quality"] = max(0, min(100, quality))
    full = full_path(image, path)
    if not path or os.path.isdir(full):
        raise RuntimeError("Error: Could not write image: internal error, see console\nError: Image '%s' could not be saved to '%s'\n" % (image.name, field(image, "filepath")))
    data = call("img.write", False, image._id, settings)
    try:
        os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
        with open(full, "wb") as f:
            f.write(data)
    except OSError as e:
        raise RuntimeError("Error: Could not write image: %s\nError: Image '%s' could not be saved to '%s'\n" % (e.strerror, image.name, field(image, "filepath"))) from None


@function("Image.save")
def save(self, filepath="", quality=0, save_copy=False):
    if not ready(self):
        raise RuntimeError("Error: Image '%s' does not have any image data\n" % self.name)
    path = filepath or field(self, "filepath")
    written(self, path, quality)
    if not save_copy:
        call("img.saved", False, self._id)
        call("doc.set", self._id, "source", "FILE")


@function("Image.save_render")
def save_render(self, filepath, scene=None, quality=0):
    import bpy
    if not ready(self):
        raise RuntimeError("Error: Image '%s' does not have any image data\n" % self.name)
    f = (scene or bpy.context.scene).render.image_settings
    settings = {k: getattr(f, k) for k in ("file_format", "color_mode", "color_depth", "compression", "exr_codec")}
    settings["quality"] = max(0, min(100, quality)) if quality else f.quality
    with open(full_path(self, filepath), "wb") as out:
        out.write(call("img.write", False, self._id, settings))


@function("Image.reload")
def reload(self):
    forget(self)


@function("Image.buffers_free")
def buffers_free(self):
    call("img.free", False, self._id)


@function("Image.update")
def update(self):
    if not ready(self):
        raise RuntimeError("Error: Image '%s' does not have any image data\n" % self.name)


@function("Image.scale")
def scale(self, width, height, frame=0, tile_index=0):
    if not ready(self):
        raise RuntimeError("Error: Image '%s' failed to load image buffer\n" % self.name)
    call("img.scale", False, self._id, width, height, False)


@getter("ColorManagedInputColorspaceSettings.is_data")
def is_data(self):
    return self.name == "Non-Color"


@setter("ColorManagedInputColorspaceSettings.is_data")
def set_is_data(self, v):
    if v:
        self.name = "Non-Color"


def copied(old, new):
    """What is not in the document but belongs to an image."""
    if old._id in KEPT:
        KEPT[new._id] = dict(KEPT[old._id])


def file_bytes(image):
    return call("img.write", False, image._id, settings_for(file_format(image), *info(image)[2:4]))


@function("Image.pack")
def pack(self, data=b"", data_len=0):
    """The pixels as a file inside the document. The document has no place for it, so it is there while the program runs."""
    if data:
        packed = data[:data_len] if data_len else data
        packed = packed.encode("utf-8", "surrogateescape") if isinstance(packed, str) else packed
        forget(self)
    elif not ready(self):
        raise RuntimeError("Error: Image '%s' does not have any image data\n" % self.name)
    elif not info(self)[4] and self.source == "FILE" and os.path.isfile(full_path(self)):
        with open(full_path(self), "rb") as f:
            packed = f.read()
    else:
        packed = file_bytes(self)
    KEPT.setdefault(self._id, {})["packed"] = packed
    call("doc.set", self._id, "source", "FILE")
    if call("img.has", False, self._id):
        call("img.saved", False, self._id)


@function("Image.unpack")
def unpack(self, method="USE_LOCAL"):
    if "packed" not in KEPT.get(self._id, {}):
        raise RuntimeError("Error: Image not packed\n")
    packed = KEPT[self._id].pop("packed")
    if method in ("USE_LOCAL", "USE_ORIGINAL", "WRITE_LOCAL", "WRITE_ORIGINAL"):
        with open(full_path(self), "wb") as f:
            f.write(packed)


def packed_struct(data):
    return make_struct(class_of(struct("PackedFile")), 0, "", {"size": len(data), "data": data.decode("latin-1")})


@getter("Image.packed_file")
def packed_file(self):
    packed = KEPT.get(self._id, {}).get("packed")
    return None if packed is None else packed_struct(packed)


sources["Image.packed_files"] = CollectionSource(
    lambda obj: int("packed" in KEPT.get(obj._id, {})),
    lambda obj, i: make_struct(class_of(struct("ImagePackedFile")), 0, "", {"filepath": field(obj, "filepath"), "view": 0, "tile_number": 1001}))


@function("Image.gl_touch", "Image.gl_load")
def gl_touch(self, *args, **kw):
    return 0


@function("Image.gl_free")
def gl_free(self):
    return None


@function("Image.filepath_from_user")
def filepath_from_user(self, image_user=None):
    return full_path(self)
