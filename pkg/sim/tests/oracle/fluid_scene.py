# SPDX-License-Identifier: GPL-3.0-or-later
"""Real fluid domains in Blender, frame by frame. After a frame, `Scene.grid` gives any grid of the
domain's Mantaflow scripts."""
import ctypes
import os
import sys
import tempfile

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix  # noqa: E402

# Every STRIDE-th value of a grid is stored, and a hash of all of them. 1 is for finding differences.
STRIDE = int(os.environ.get("FLUID_STRIDE", "997"))


def fnv(data):
    h = 0xCBF29CE484222325
    for b in data:
        h = ((h ^ b) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def keep(fix, name, a):
    a = np.ascontiguousarray(a)
    fix.add(name, "i" if a.dtype.kind == "i" else "f", a.ravel()[::STRIDE])
    fix.add(name + "#", "b", np.frombuffer(fnv(a.tobytes()).to_bytes(8, "little"), np.uint8))


class Scene:
    def __init__(self, fix, name, fps=24, **settings):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        self.fix, self.name = fix, name
        self.scene = bpy.context.scene
        self.scene.frame_set(0)
        self.scene.render.fps = fps
        self.count = 0
        self.globals = None
        self.id = None
        self.steps = []
        self.settings = settings

    def store(self, tag, o, matrix=True):
        """The mesh and matrix of an object, as the Blood test reads them."""
        me = o.data
        a = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", a)
        p = f"{self.name}.{tag}"
        self.fix.add(p + ".verts", "f", a)
        me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", t)
        self.fix.add(p + ".tris", "i", t)
        self.fix.add(p + ".faces", "i", [x.loop_start for x in me.polygons] + [len(me.loops)])
        self.fix.add(p + ".corners", "i", [x.vertex_index for x in me.loops])
        bpy.context.view_layer.update()
        self.fix.add(p + ".matrix", "f", np.array(o.matrix_world, np.float32).T)
        self.fix.add(p + ".scale", "f", list(o.scale))

    def domain(self, size=(2, 2, 2), location=(0, 0, 1), rotation=(0, 0, 0), scale=(1, 1, 1)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=location, rotation=rotation)
        o = bpy.context.object
        for v in o.data.vertices:
            v.co = [c * s for c, s in zip(v.co, size)]
        o.scale = scale
        self.store("domain", o)
        m = o.modifiers.new("Fluid", "FLUID")
        m.fluid_type = "DOMAIN"
        d = m.domain_settings
        d.cache_directory = tempfile.mkdtemp()
        d.cache_type = "REPLAY"
        for k, v in self.settings.items():
            if k == "walls":
                for s in ("left", "right", "front", "back", "bottom", "top"):
                    setattr(d, "use_collision_border_" + s, s in v)
            else:
                setattr(d, k, v)
        self.d = d
        self.dom = o
        return o

    def add(self, o, kind, tag, **settings):
        self.store(tag, o)
        m = o.modifiers.new("Fluid", "FLUID")
        m.fluid_type = kind
        s = m.flow_settings if kind == "FLOW" else m.effector_settings
        for k, v in settings.items():
            setattr(s, k, v)
        return o

    def sphere(self, tag, radius, location, kind="FLOW", scale=(1, 1, 1), rotation=(0, 0, 0), **settings):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location, segments=12, ring_count=7, scale=scale, rotation=rotation)
        return self.add(bpy.context.object, kind, tag, **settings)

    def cube(self, tag, size, location, kind="EFFECTOR", scale=(1, 1, 1), rotation=(0, 0, 0), **settings):
        bpy.ops.mesh.primitive_cube_add(size=size, location=location, scale=scale, rotation=rotation)
        return self.add(bpy.context.object, kind, tag, **settings)

    def move(self, o, a, b, first, last):
        """`o` goes from `a` to `b` in a straight line."""
        o.animation_data_clear()
        for co, f in ((a, first), (b, last)):
            o.location = co
            o.keyframe_insert("location", frame=f)
        act = o.animation_data.action
        curves = act.fcurves if hasattr(act, "fcurves") else act.layers[0].strips[0].channelbags[0].fcurves
        for c in curves:
            for k in c.keyframe_points:
                k.interpolation = "LINEAR"

    def _watch(self, frame, event, arg):
        n = frame.f_code.co_name
        if frame.f_code.co_filename != "<string>" or "adaptive_step_" not in n:
            return
        self.globals = frame.f_globals
        self.id = n.rsplit("_", 1)[1]
        if event == "call":
            self.steps.append(self.solver().timestep)
            if self.before:
                self.before(self)

    before = None

    def solver(self, kind="s"):
        return self.globals[kind + self.id]

    def var(self, name, kind="s"):
        return self.globals[f"{name}_{kind}{self.id}"]

    def grid(self, name, kind="s"):
        """A copy of a grid, flat, x first."""
        g = self.var(name, kind)
        gs = self.var("gs", kind)
        t = type(g).__name__
        parts = 3 if "MAC" in t or "Vec" in t else 1
        ct = ctypes.c_int if "Flag" in t or "Int" in t or "int" in t else ctypes.c_float
        n = int(gs.x) * int(gs.y) * int(gs.z) * parts
        return np.ctypeslib.as_array(ctypes.cast(int(g.getDataPointer(), 16), ctypes.POINTER(ct)), shape=(n,)).copy()

    def frame(self, f):
        """Simulates frame `f` and returns the lengths of its time steps."""
        self.steps = []
        sys.setprofile(self._watch)
        self.scene.frame_set(f)
        sys.setprofile(None)
        return self.steps

    def keep(self, f, name, kind="s"):
        keep(self.fix, f"{self.name}.{f}.{name}{'' if kind == 's' else '.' + kind}", self.grid(name, kind))
