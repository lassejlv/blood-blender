# SPDX-License-Identifier: GPL-3.0-or-later
# Stands for intern/cycles/blender/python.cc.
"""What the Cycles add-on asks of its engine. The engine here is the path tracer of this program, which `render.render`
runs: the add-on only brings the settings, the same as in Blender."""
with_osl = with_openimagedenoise = with_dlss = with_embree_gpu = with_debug = with_path_guiding = False
version_string = "blood"


def init(path, user_path, headless):
    pass


def exit():
    pass


def get_device_types():
    return False, False, False, False, False, False


def available_devices(type):
    return ()


def set_device_override(device):
    return device == "CPU"


def enable_print_stats():
    pass


def debug_flags_update(scene):
    pass


def system_info():
    return ""
