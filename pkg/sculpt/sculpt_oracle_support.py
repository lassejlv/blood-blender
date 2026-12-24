# SPDX-License-Identifier: GPL-3.0-or-later
"""Find Blender's official DNA reader for both crew and status machines."""
from pathlib import Path
import sys


def blender_dna():
    for root in ("blender-src", "blender"):
        folder = Path.home() / root / "tools/modules"
        if (folder / "blendfile.py").is_file():
            sys.path.insert(0, str(folder))
            import blendfile
            return blendfile
    raise RuntimeError("Need Blender v5.3.1 tools/modules/blendfile.py in ~/blender-src or ~/blender; "
                       "run the setup script with --source or the status workflow's verified download")
