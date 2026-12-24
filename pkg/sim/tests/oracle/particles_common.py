# SPDX-License-Identifier: GPL-3.0-or-later
"""What the particle oracles share: an empty scene, an emitter, and runs that keep every particle.

`particles/common_tests.blood` reads what `Run` writes.
"""
import bpy
import numpy as np

ALIVE = {"DEAD": 0, "UNBORN": 1, "ALIVE": 2, "DYING": 3}


def get(coll, attr, n, kind="f4"):
    a = np.empty(len(coll) * n, kind)
    coll.foreach_get(attr, a)
    return a


def clear():
    scene = bpy.context.scene
    scene.frame_end = 500
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    return scene


def matrix(ob):
    """`object_to_world` as Blender has it now, column after column."""
    dg = bpy.context.evaluated_depsgraph_get()
    return np.array(ob.evaluated_get(dg).matrix_world, "f4").T.ravel()


def add_mesh(f, ob, name="mesh"):
    me = ob.data
    f.add(f"{name}.positions", "f", get(me.vertices, "co", 3))
    f.add(f"{name}.offsets", "i", list(get(me.polygons, "loop_start", 1, "i4")) + [len(me.loops)])
    f.add(f"{name}.corners", "i", get(me.loops, "vertex_index", 1, "i4"))
    f.add(f"{name}.sharp", "i", [not p.use_smooth for p in me.polygons])
    f.add(f"{name}.uv", "f", get(me.uv_layers[0].data, "uv", 2) if me.uv_layers else [])


def add_system(ob, seed=0, **settings):
    """Make it on frame 1 and evaluate it before stepping, see particles_emit.py."""
    ob.modifiers.new("p", "PARTICLE_SYSTEM")
    ps = ob.particle_systems[-1]
    for k, v in settings.items():
        setattr(ps.settings, k, v)
    ps.seed = seed
    return ps


def drop_systems(ob):
    for m in list(ob.modifiers):
        if m.type == "PARTICLE_SYSTEM":
            ob.modifiers.remove(m)


FULL = ("rotation", "angular_velocity")
WIDTH = {"location": 3, "velocity": 3, "rotation": 4, "angular_velocity": 3}


def run(f, ob, name, frames, full=False, watch=None, system=-1):
    """Steps every frame up to the last and keeps `frames`. `watch(frame)` runs on every frame."""
    scene = bpy.context.scene
    keep = ("location", "velocity") + (FULL if full else ())
    out = {k: [] for k in keep}
    alive = []
    die = []
    bpy.context.view_layer.update()
    for frame in range(1, max(frames) + 1):
        scene.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        parts = ob.evaluated_get(dg).particle_systems[system].particles
        if watch:
            watch(frame)
        if frame not in frames:
            continue
        for k in keep:
            out[k].append(get(parts, k, WIDTH[k]))
        alive.append([ALIVE[p.alive_state] for p in parts])
        die.append(get(parts, "die_time", 1))
        if frame == max(frames):
            f.add(f"{name}.birth", "f", get(parts, "birth_time", 1))
            f.add(f"{name}.size", "f", get(parts, "size", 1))
    f.add(f"{name}.frames", "i", frames)
    for k in keep:
        f.add(f"{name}.{k}", "f", np.concatenate(out[k]))
    f.add(f"{name}.alive", "b", np.concatenate(alive))
    f.add(f"{name}.die", "f", np.concatenate(die))


class Collider:
    """An object others bounce off, with its place and shape on every frame."""

    def __init__(self, ob, **settings):
        self.ob = ob
        ob.modifiers.new("c", "COLLISION")
        self.set(**settings)
        self.poses = []
        self.shapes = []

    def set(self, **settings):
        c = self.ob.collision
        base = dict(damping_factor=0, damping_random=0, friction_factor=0, friction_random=0, permeability=0,
                    stickiness=0, use_particle_kill=False)
        for k, v in {**base, **settings}.items():
            setattr(c, k, v)

    def watch(self, frame):
        dg = bpy.context.evaluated_depsgraph_get()
        ev = self.ob.evaluated_get(dg)
        me = ev.to_mesh()
        self.shapes.append(get(me.vertices, "co", 3))
        ev.to_mesh_clear()
        self.poses.append(matrix(self.ob))

    def save(self, f, name):
        """The local shape is stored once when it never changes."""
        me = self.ob.data
        me.calc_loop_triangles()
        still = all(np.array_equal(self.shapes[0], s) for s in self.shapes)
        f.add(f"{name}.tris", "i", get(me.loop_triangles, "vertices", 3, "i4"))
        f.add(f"{name}.shapes", "f", self.shapes[0] if still else np.concatenate(self.shapes))
        f.add(f"{name}.poses", "f", np.concatenate(self.poses))
