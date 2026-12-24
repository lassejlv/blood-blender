# SPDX-License-Identifier: GPL-3.0-or-later
"""comp.Cases that keeps one channel of an output of floats, which File Output writes as a gray RGBA."""
import os

import comp
import pxf


class Cases(comp.Cases):
    def __init__(self):
        super().__init__()
        self.channels = {}

    def want(self, name, output, kind=None):
        super().want(name, output, kind)
        self.channels[name] = {"VALUE": 1, "INT": 1, "BOOLEAN": 1}.get(output.type, 4)

    def run(self, folder, save=True):
        found = super().run(folder, save=False)
        for name, a in found.items():
            found[name] = a = a[..., :self.channels[name]]
            if save:
                pxf.save(os.path.join(folder, name), a)
        return found
