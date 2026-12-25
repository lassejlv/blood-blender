# SPDX-License-Identifier: GPL-3.0-or-later
import os

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "imbuf_module.py"), encoding="utf-8").read())
SETUP += "import copy\nfrom imbuf.types import *\n"
CASES = {
    "ImBuf": """
i = fill(imbuf.new((7, 5))); repr(i).split(",", 1)[1], hash(i) != 0, i == i, i != i.copy(), t(ImBuf), type(i) is ImBuf, ImBuf.__name__
i.resize((4, 9)); i.size, shown(i)
i.resize(size=(9, 3), method="BILINEAR"); i.size, shown(i)
t(i.resize, (0, 1)), t(i.resize, (1, 1), method="X"), t(i.resize), t(i.resize, 3), t(i.resize, (1, 1), "FAST")
i.crop((1, 0), (4, 1)); i.size, shown(i), t(i.crop, (3, 0), (1, 1)), t(i.crop, (0, 0), (9, 9)), t(i.crop, (0, 0))
i.ppm = (100, 200); i.quality = 300; i.compress = -4; i.filepath = "/tmp/q"; i.file_type = "BMP"; about(i), about(i.copy()), about(copy.copy(i)), about(copy.deepcopy(i))
t(setattr, i, "ppm", (0, 1)), t(setattr, i, "ppm", (1,)), t(setattr, i, "ppm", 3), t(setattr, i, "quality", "x"), t(setattr, i, "file_type", "X"), t(setattr, i, "file_type", 3), t(setattr, i, "filepath", 3), t(setattr, i, "nope", 3), t(setattr, i, "size", (1, 1))
j = fill(imbuf.new((4, 3)), 128); j.convert_buffer_type("FLOAT"); j.buffer_type, shown(j)
j.convert_buffer_type("BYTE"); j.buffer_type, shown(j), t(j.convert_buffer_type, "X"), t(j.convert_buffer_type), j.convert_buffer_type(buffer_type="BYTE")
j.free(), repr(j), t(lambda: j.size), t(j.copy), t(j.resize, (1, 1)), j.free(), t(j.with_buffer)
""",
    "ImBufBuffer": """
i = fill(imbuf.new((6, 4))); c = i.with_buffer(); repr(c), type(c) is ImBufBuffer, t(ImBufBuffer), t(hash, c)
m = c.__enter__(); m.shape, m.strides, m.format, m.itemsize, m.readonly, m.ndim, m.nbytes, m.contiguous, repr(c), t(c.__enter__), t(i.resize, (1, 1)), t(i.crop, (0, 0), (1, 1)), t(i.free), t(m.__setitem__, (0, 0, 0), 1)
m.release(); c.__exit__(None, None, None), repr(c), i.resize((3, 4)), i.size
r = i.with_buffer(write=True, region=((1, 1), (3, 3))); m = r.__enter__(); m.shape, m.strides, m.contiguous, m.readonly, m.tolist()
m[0, 0, 0] = 77; m[1, 1, 3] = 5; r.__exit__(None, None, None); shown(i)
f = imbuf.new((2, 2), buffer_type="FLOAT").with_buffer(); m = f.__enter__(); m.shape, m.format, m.strides, m.tolist(); f.__exit__(None, None, None)
t(i.with_buffer, True), t(i.with_buffer, region=((0, 0), (99, 99))) and None, i.with_buffer(region=((-5, -5), (99, 99))).__enter__().shape
""",
    "ImBufFileType": """
x = imbuf.file_types["PNG"]; repr(x), x.id, x.file_extensions, x == imbuf.file_types["PNG"], hash(x), t(ImBufFileType), t(setattr, x, "id", 3)
""",
}
