# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/python/intern/bpy_path.cc, with the lists of util_ftype / filetype names.
"""What `bpy.path` takes from the program."""
import os

extensions_image = frozenset((".avif", ".bmp", ".cin", ".dds", ".dpx", ".exr", ".hdr", ".j2c", ".jp2", ".jpeg", ".jpg", ".pdd", ".png", ".psb", ".psd", ".rgb", ".rgba", ".sgi",
                              ".tga", ".tif", ".tiff", ".tx", ".webp"))
extensions_movie = frozenset((".avi", ".avs", ".divx", ".dv", ".flc", ".flv", ".gif", ".m2t", ".m2ts", ".m2v", ".m4v", ".mkv", ".mov", ".movie", ".mp4", ".mpeg", ".mpg", ".mpg2",
                              ".mts", ".mv", ".mxf", ".ogg", ".ogv", ".r3d", ".ts", ".vob", ".webm", ".wmv", ".xvid"))
extensions_audio = frozenset((".aac", ".ac3", ".aif", ".aiff", ".eac3", ".flac", ".m4a", ".mka", ".mp2", ".mp3", ".oga", ".ogg", ".opus", ".wav", ".wma"))


def is_autoexec(path, *more, skip_overrides=False, canonicalize=False, strip_filename=False):
    """Return false when a directory is excluded from running scripts automatically."""
    if more:
        raise TypeError("is_autoexec() takes exactly 1 positional argument (%d given)" % (1 + len(more)))
    if not isinstance(path, (str, bytes)) and not hasattr(path, "__fspath__"):
        raise TypeError("bad argument type for built-in operation")
    path = os.fsdecode(path)
    if not path:
        raise ValueError("is_autoexec: path must not be empty")
    # The preference to run scripts by themselves is off, and nothing here turns it on.
    return bool(skip_overrides)
