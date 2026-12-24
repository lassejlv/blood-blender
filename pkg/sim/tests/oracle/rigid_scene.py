# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds rigid body scenes in the real Blender, steps them, and writes inputs and poses as one
fixture. Imported by the rigid_*.py scripts; the layout of the arrays is read back by
rigid/tests/scene_tests.blood.

The poses are the f64 transforms read from the memory of the running Blender, before they are rounded
to f32 for the object matrices. The matrices are stored too, for a few scenes.
"""
import ctypes
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix

SHAPES = ["BOX", "SPHERE", "CAPSULE", "CYLINDER", "CONE", "CONVEX_HULL", "MESH", "COMPOUND"]
CONSTRAINTS = ["POINT", "HINGE", "SLIDER", "GENERIC", "GENERIC_SPRING", "FIXED", "PISTON", "MOTOR"]
AXES = ["lin_x", "lin_y", "lin_z", "ang_x", "ang_y", "ang_z"]
SPRINGS = ["x", "y", "z", "ang_x", "ang_y", "ang_z"]


def box(x, y, z):
    """Half sizes."""
    v = [(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    f = [(0, 1, 3, 2), (2, 3, 7, 6), (6, 7, 5, 4), (4, 5, 1, 0), (2, 6, 4, 0), (7, 3, 1, 5)]
    return v, f


def plane(s, z=0.0):
    return [(-s, -s, z), (s, -s, z), (-s, s, z), (s, s, z)], [(0, 1, 3, 2)]


def ico(r, sub=1):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    return mesh_of(bm)


def cone(r1, r2, h, n=12):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r1, radius2=r2, depth=h)
    return mesh_of(bm)


def torus(major, minor, nu=10, nv=6):
    v = []
    f = []
    for i in range(nu):
        a = 2 * math.pi * i / nu
        for j in range(nv):
            b = 2 * math.pi * j / nv
            r = major + minor * math.cos(b)
            v.append((r * math.cos(a), r * math.sin(a), minor * math.sin(b)))
            f.append((i * nv + j, (i + 1) % nu * nv + j, (i + 1) % nu * nv + (j + 1) % nv,
                      i * nv + (j + 1) % nv))
    return v, f


def grid(n, s, height):
    v = [((i / n - 0.5) * s, (j / n - 0.5) * s, height(i / n - 0.5, j / n - 0.5))
         for j in range(n + 1) for i in range(n + 1)]
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i)
         for j in range(n) for i in range(n)]
    return v, f


def swap(geometry):
    """Geometry nodes that give `geometry` for whatever comes in."""
    me = bpy.data.meshes.new("final")
    me.from_pydata(geometry[0], [], geometry[1])
    tree = bpy.data.node_groups.new("swap", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    info = tree.nodes.new("GeometryNodeObjectInfo")
    info.inputs["Object"].default_value = bpy.data.objects.new("final", me)
    tree.links.new(info.outputs["Geometry"], tree.nodes.new("NodeGroupOutput").inputs[0])
    return tree


def mesh_of(bm):
    bm.verts.ensure_lookup_table()
    out = [tuple(v.co) for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return out


class Scene:
    def __init__(self, name, frames=60, gravity=(0, 0, -9.81), fps=24, fps_base=1.0, **world):
        self.name, self.frames = name, frames
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.scene = bpy.context.scene
        self.scene.gravity = gravity
        self.scene.render.fps, self.scene.render.fps_base = fps, fps_base
        self.scene.frame_start, self.scene.frame_end = 1, frames
        bpy.ops.rigidbody.world_add()
        self.rbw = rbw = self.scene.rigidbody_world
        rbw.collection = bpy.data.collections.new("bodies")
        rbw.constraints = bpy.data.collections.new("constraints")
        rbw.point_cache.frame_start, rbw.point_cache.frame_end = 1, frames
        for k, x in world.items():
            setattr(rbw, k, x)
        self.keyed = []
        self.fields = []

    def body(self, geometry, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), kind="ACTIVE",
             shape="CONVEX_HULL", parent=None, lock_location=None, lock_rotation=None, keys=None,
             deform=None, final=None, **settings):
        """`deform`: corners that a shape key moves the mesh to. `final`: a geometry that a modifier
        puts in its place."""
        v, f = geometry
        me = bpy.data.meshes.new("m")
        me.from_pydata(v, [], f)
        ob = bpy.data.objects.new("b%03d" % len(bpy.data.objects), me)
        ob.location, ob.scale = loc, scale
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = rot if len(rot) == 4 else Euler(rot).to_quaternion()
        self.scene.collection.objects.link(ob)
        if parent:
            ob.parent = parent
        if deform:
            ob.shape_key_add(name="Basis")
            key = ob.shape_key_add(name="deform")
            key.data.foreach_set("co", np.array(deform, np.float32).ravel())
            key.value = 1
        if final:
            ob.modifiers.new("final", "NODES").node_group = swap(final)
        self.rbw.collection.objects.link(ob)
        rb = ob.rigid_body
        rb.type, rb.collision_shape = kind, shape
        for k, x in settings.items():
            setattr(rb, k, x)
        if lock_location:
            ob.lock_location = lock_location
        if lock_rotation:
            ob.lock_rotation = lock_rotation
        if keys:
            for frame, l, r, s in keys:
                ob.location, ob.scale = l, s
                ob.rotation_quaternion = Euler(r).to_quaternion()
                for path in ("location", "rotation_quaternion", "scale"):
                    ob.keyframe_insert(path, frame=frame)
        self.keyed.append(bool(keys))
        return ob

    def constraint(self, kind, a, b, loc=(0, 0, 0), rot=(0, 0, 0), **settings):
        ob = bpy.data.objects.new("c%03d" % len(bpy.data.objects), None)
        ob.location = loc
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = Euler(rot).to_quaternion()
        self.scene.collection.objects.link(ob)
        self.rbw.constraints.objects.link(ob)
        c = ob.rigid_body_constraint
        c.type, c.object1, c.object2 = kind, a, b
        for k, x in settings.items():
            setattr(c, k, x)
        return ob

    def state(self, ob):
        """The body's transform inside Bullet: three rows of the rotation, then the origin, as f64.

        `RigidBodyOb.shared` -> `physics_object` -> `rbRigidBody.body` -> `m_worldTransform`."""
        rbo = ob.rigid_body.as_pointer()
        assert ctypes.c_float.from_address(rbo + 16).value == ob.rigid_body.mass
        at = rbo + 80
        for _ in range(3):
            at = ctypes.c_void_p.from_address(at).value
        rows = (ctypes.c_double * 16).from_address(at + 8)
        return [rows[r * 4 + c] for r in range(4) for c in range(3)]

    def run(self, fix, keep=1, matrices=False):
        """Steps the scene and adds it to `fix`. Every `keep`-th frame is stored, and the last."""
        scene, rbw = self.scene, self.rbw
        obs = list(rbw.collection.all_objects)
        cons = list(rbw.constraints.all_objects)
        scene.frame_set(1)
        deps = bpy.context.evaluated_depsgraph_get()
        deps.update()

        def matrix(ob):
            return np.array(ob.evaluated_get(deps).matrix_world, np.float32).T.ravel()

        def source(ob):
            """`rigidbody_get_mesh`, and the box around the final mesh."""
            nodes = [m for m in ob.modifiers if m.type == "NODES"]
            if not nodes:
                return ob.data, None
            final = ob.evaluated_get(deps).data
            box = np.array([v.co for v in final.vertices], np.float32)
            box = [*box.min(0), *box.max(0)]
            if ob.rigid_body.mesh_source == "FINAL":
                return final.copy(), box
            if ob.rigid_body.mesh_source == "BASE":
                return ob.data, box
            for m in nodes:
                m.show_viewport = False
            deps.update()
            me = ob.evaluated_get(deps).data.copy()
            for m in nodes:
                m.show_viewport = True
            deps.update()
            return me, box

        p = self.name + "/"
        fix.add(p + "world_f", "f", [*scene.gravity, scene.render.fps / scene.render.fps_base, rbw.time_scale])
        ints, floats, mats, verts, tris, sizes, locals_ = [], [], [], [], [], [], []
        boxes = []
        meshes = {}
        for ob in obs:
            rb, (me, final_box) = ob.rigid_body, source(ob)
            boxes.append(final_box)
            me.calc_loop_triangles()
            v = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", v)
            t = np.empty(len(me.loop_triangles) * 3, np.int32)
            me.loop_triangles.foreach_get("vertices", t)
            key = (v.tobytes(), t.tobytes())
            if key not in meshes:
                meshes[key] = len(meshes)
                verts.append(v)
                tris.append(t)
                sizes += [len(v) // 3, len(t) // 3]
            flags = (rb.kinematic | (not rb.enabled) << 1 | rb.use_margin << 2 | rb.use_deactivation << 3
                     | rb.use_start_deactivated << 4 | rb.use_deform << 5)
            groups = sum(1 << i for i, on in enumerate(rb.collision_collections) if on)
            locks = sum(1 << i for i, on in enumerate([*ob.lock_location, *ob.lock_rotation]) if on)
            ints += [int(rb.type == "PASSIVE"), SHAPES.index(rb.collision_shape), flags, groups, locks,
                     meshes[key], obs.index(ob.parent) if ob.parent in obs else -1]
            floats += [rb.mass, rb.friction, rb.restitution, rb.collision_margin, rb.linear_damping,
                       rb.angular_damping, rb.deactivate_linear_velocity, rb.deactivate_angular_velocity]
            mats.append(matrix(ob))
            locals_.append(np.array(ob.matrix_local, np.float32).T.ravel())
        fix.add(p + "body_i", "i", ints)
        fix.add(p + "body_f", "f", floats)
        fix.add(p + "body_m", "f", mats)
        if any(ob.parent for ob in obs):
            fix.add(p + "body_local", "f", locals_)
        if any(boxes):
            fix.add(p + "body_has_box", "i", [int(b is not None) for b in boxes])
            fix.add(p + "body_box", "f", [b or [0] * 6 for b in boxes])
        fix.add(p + "mesh_n", "i", sizes)
        fix.add(p + "mesh_v", "f", np.concatenate(verts))
        fix.add(p + "mesh_t", "i", np.concatenate(tris))

        if cons:
            ints, floats, mats = [], [], []
            for ob in cons:
                c = ob.rigid_body_constraint
                flags = (c.enabled | c.disable_collisions << 1 | c.use_breaking << 2
                         | c.use_override_solver_iterations << 3 | c.use_motor_lin << 4 | c.use_motor_ang << 5)
                limits = sum(1 << i for i, a in enumerate(AXES) if getattr(c, "use_limit_" + a))
                springs = sum(1 << i for i, a in enumerate(SPRINGS) if getattr(c, "use_spring_" + a))
                ints += [CONSTRAINTS.index(c.type), flags, limits, springs, int(c.spring_type == "SPRING2"),
                         c.solver_iterations, obs.index(c.object1), obs.index(c.object2)]
                floats += [c.breaking_threshold]
                floats += [getattr(c, "limit_%s_%s" % (a, s)) for a in AXES for s in ("lower", "upper")]
                floats += [getattr(c, "spring_stiffness_" + a) for a in SPRINGS]
                floats += [getattr(c, "spring_damping_" + a) for a in SPRINGS]
                floats += [c.motor_lin_target_velocity, c.motor_lin_max_impulse,
                           c.motor_ang_target_velocity, c.motor_ang_max_impulse]
                mats.append(matrix(ob))
            fix.add(p + "con_i", "i", ints)
            fix.add(p + "con_f", "f", floats)
            fix.add(p + "con_m", "f", mats)

        moving = [i for i, k in enumerate(self.keyed) if k]
        active = [i for i, ob in enumerate(obs) if ob.rigid_body.type == "ACTIVE"
                  and not (ob.parent in obs and ob.parent.rigid_body.collision_shape == "COMPOUND")]
        frames, poses, worlds, keyed, deform = [], [], [], [], []
        soft = [i for i, ob in enumerate(obs) if ob.data.shape_keys or ob.modifiers]
        for frame in range(2, self.frames + 1):
            scene.frame_set(frame)
            keyed += [matrix(obs[i]) for i in moving]
            for i in soft:
                me = obs[i].evaluated_get(deps).data
                v = np.empty(len(me.vertices) * 3, np.float32)
                me.vertices.foreach_get("co", v)
                deform.append(v)
            if (frame - 1) % keep == 0 or frame == self.frames:
                frames.append(frame)
                poses.append([self.state(obs[i]) for i in active])
                worlds.append([matrix(obs[i]) for i in active])
        fix.add(p + "world_i", "i", [rbw.substeps_per_frame, rbw.solver_iterations,
                                     int(rbw.use_split_impulse), self.frames])
        if moving:
            fix.add(p + "keyed", "i", moving)
            fix.add(p + "keyed_m", "f", keyed)
        if soft:
            fix.add(p + "deform", "i", soft)
            fix.add(p + "deform_v", "f", np.concatenate(deform))
        fix.add(p + "active", "i", active)
        fix.add(p + "frames", "i", frames)
        fix.add(p + "poses", "d", poses)
        if matrices:
            fix.add(p + "matrices", "f", worlds)
        poses = np.array(poses)
        moved = np.abs(poses[-1] - poses[0]).max() if len(poses) else 0
        print("scene", self.name, "bodies", len(obs), "frames", len(frames), "moved %.4f" % moved)
        return poses
