# SPDX-License-Identifier: GPL-3.0-or-later
"""This module provides access to Blender's image manipulation API."""
import sys

import _bpy  # noqa: F401
from _bpy.imbufs import module

sys.modules["imbuf"], sys.modules["imbuf.types"] = module, module.types
