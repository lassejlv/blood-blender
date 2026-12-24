# SPDX-License-Identifier: GPL-3.0-or-later
"""Boids: every rule, the three ways to choose between them, flying, walking, jumping, climbing, fights.

The settings of each case stand twice: here, and in particles/boids_tests.blood.
"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix import Fix
from particles_common import Collider, add_mesh, add_system, clear, drop_systems, get, matrix, run

f = Fix()
scene = clear()
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.2, location=(0.1, -0.2, 3.5), rotation=(0.2, 0.1, 0))
ob = bpy.context.object
add_mesh(f, ob)
f.add("matrix", "f", matrix(ob))

T = [2, 6, 12, 20, 29, 38, 48]
LAST = max(T)
B = dict(count=14, frame_start=1, frame_end=8, lifetime=45, lifetime_random=0.4, time_tweak=2.0, particle_size=0.12, size_random=0.4)


def boids(at, name, rules=None, state=None, boid=None, enemies=(), seed=0, watch=None, keep=True, gravity=1.0, field=None, **settings):
    scene.frame_set(1)
    ps = add_system(at, seed=seed)
    s = ps.settings
    s.physics_type = "BOIDS"
    for k, v in {**B, **settings}.items():
        setattr(s, k, v)
    s.effector_weights.gravity = gravity
    for k, v in (boid or {}).items():
        setattr(s.boids, k, v)
    st = s.boids.states[0]
    with bpy.context.temp_override(object=at, particle_system=ps, particle_settings=s):
        if rules is not None:
            while len(st.rules):
                st.active_boid_rule_index = 0
                bpy.ops.boid.rule_del()
            for kind, props in rules:
                bpy.ops.boid.rule_add(type=kind)
                for k, v in props.items():
                    setattr(st.rules[-1], k, v)
        for target, system, alliance in enemies:
            bpy.ops.particle.new_target()
            t = ps.targets[-1]
            t.object, t.system, t.alliance = target, system, alliance
    for k, v in (state or {}).items():
        setattr(st, k, v)
    if field:
        s.force_field_1.type = "BOID"
        s.force_field_1.strength = field
    s.update_tag()
    if keep:
        run(f, at, name, T, True, watch)
        drop_systems(at)
    return ps


def moved(name, what):
    """The matrices of an object on every frame."""
    out = []
    for frame in range(1, LAST + 1):
        scene.frame_set(frame)
        out.append(matrix(what))
    f.add(name, "f", np.concatenate(out))
    scene.frame_set(1)


def slide(what, to, turn=None):
    what.keyframe_insert("location", frame=1)
    what.keyframe_insert("rotation_euler", frame=1)
    what.location = to
    if turn:
        what.rotation_euler = turn
    what.keyframe_insert("location", frame=LAST)
    what.keyframe_insert("rotation_euler", frame=LAST)
    scene.frame_set(1)


# In the open air.
boids(ob, "plain", seed=1)
boids(ob, "random", [("SEPARATE", {}), ("FLOCK", {}), ("AVERAGE_SPEED", dict(wander=0.4, level=0.3, speed=0.7))],
      dict(ruleset_type="RANDOM"), dict(air_speed_max=4, bank=0.5, pitch=0.6), seed=2)
boids(ob, "average", [("AVERAGE_SPEED", dict(level=0.5)), ("FLOCK", {}), ("AVOID_COLLISION", dict(use_avoid=True, look_ahead=1.0))],
      dict(ruleset_type="AVERAGE"), dict(air_speed_min=0.2, air_acc_max=0.3, air_ave_max=0.2), seed=3, subframes=1,
      mass=1.5, use_multiply_size_mass=True)
boids(ob, "queues", [("FOLLOW_LEADER", dict(queue_count=5, distance=0.4)), ("AVERAGE_SPEED", {})], dict(rule_fuzzy=0.2), seed=4)
boids(ob, "line", [("FOLLOW_LEADER", dict(use_line=True, distance=0.3)), ("AVERAGE_SPEED", dict(wander=0.1))],
      dict(ruleset_type="AVERAGE"), seed=5)

# An empty that moves, first without a field.
mark = bpy.data.objects.new("mark", None)
scene.collection.objects.link(mark)
mark.location = (3, 1, 4)
slide(mark, (-3, 2, 5), (0.5, 0.2, 1.0))
moved("mark.matrices", mark)
# Goal and Avoid read the evaluated target but do not add a transform dependency.
limit = ob.constraints.new("LIMIT_DISTANCE")
limit.target = mark
limit.distance = 1e6
boids(ob, "leader", [("FOLLOW_LEADER", dict(object=mark, distance=0.2)), ("SEPARATE", {})], dict(rule_fuzzy=0.1), seed=6)
boids(ob, "goal", [("GOAL", dict(object=mark, use_predict=True))], None, dict(land_smooth=2.0), seed=7)
boids(ob, "avoid", [("AVOID", dict(object=mark, fear_factor=0.1)), ("AVERAGE_SPEED", dict(speed=0.2))],
      dict(ruleset_type="AVERAGE"), seed=8)

# Boid fields: one draws, one scares, and a wind that turns the boids as well.
objects = []
poses = []
for kind, place, props in (("BOID", (4, 0, 3), dict(strength=0.8, falloff_power=0.5)),
                           ("BOID", (-2, 2, 4), dict(strength=-1.0, falloff_power=1.0)),
                           ("BOID", (0, -4, 5), dict(strength=0.9, falloff_power=0.6)),
                           ("WIND", (0, 0, 0), dict(strength=1.5, noise=1.0))):
    bpy.ops.object.effector_add(type=kind, location=place, rotation=(0.9, 0.3, 0.0))
    o = bpy.context.object
    o.field.seed = 3
    for k, v in props.items():
        setattr(o.field, k, v)
    objects.append(o)
    poses.append(matrix(o))
f.add("fields.matrices", "f", np.concatenate(poses))
boids(ob, "fields", [("AVOID", dict(fear_factor=0.3)), ("GOAL", {}), ("SEPARATE", {})], dict(rule_fuzzy=0.3), seed=9,
      use_dynamic_rotation=True, use_rotations=True)
for o in objects:
    bpy.data.objects.remove(o)

# A floor that ripples and a wall to steer around.
bpy.ops.mesh.primitive_grid_add(x_subdivisions=6, y_subdivisions=6, size=14, location=(0, 0, 0))
floor = Collider(bpy.context.object)
floor.ob.shape_key_add(name="Basis")
key = floor.ob.shape_key_add(name="wave")
for v in floor.ob.data.vertices:
    key.data[v.index].co.z = 0.5 * math.sin(0.9 * v.co.x) * math.cos(0.8 * v.co.y)
for frame, value in ((1, 0.2), (18, 1.0), (LAST, 0.0)):
    key.value = value
    key.keyframe_insert("value", frame=frame)
bpy.ops.mesh.primitive_cube_add(size=1.5, location=(2.6, 0.2, 2.5), rotation=(0.1, 0.4, 0.3))
wall = Collider(bpy.context.object, damping_factor=0.5)


def watch(frame):
    floor.watch(frame)
    wall.watch(frame)


boids(ob, "steer", [("AVOID_COLLISION", dict(use_avoid_collision=True, use_avoid=True, look_ahead=1.5)),
                    ("AVERAGE_SPEED", dict(wander=0.2, speed=0.6))], dict(rule_fuzzy=0.4), seed=10, watch=watch)
floor.save(f, "floor")
wall.save(f, "wall")
W = [("SEPARATE", {}), ("GOAL", dict(object=mark)), ("AVERAGE_SPEED", dict(wander=0.3, level=1.0))]
boids(ob, "walk", W, dict(ruleset_type="AVERAGE"),
      dict(use_flight=False, use_land=True, land_speed_max=3, land_personal_space=1.5, land_stick_force=0.1), seed=11, damping=0.3)
boids(ob, "jump", W, dict(rule_fuzzy=0.6), dict(use_flight=False, use_land=True, land_jump_speed=6, bank=0.0, height=1.3), seed=12)
boids(ob, "both", W, dict(ruleset_type="RANDOM"), dict(use_land=True, land_smooth=1.0, air_ave_max=0.3), seed=13,
      count=20, frame_end=14)

# A ball with a boid field over its surface, which moves: boids climb on it.
bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=1.4, location=(-2.5, 1, 1.5))
ball = bpy.context.object
bpy.ops.object.forcefield_toggle()
ball.field.type = "BOID"
ball.field.shape = "SURFACE"
ball.field.strength = 1.0
ball.field.falloff_power = 0.1
slide(ball, (-1.5, 0.0, 1.8), (0.0, 0.3, 0.8))
moved("ball.matrices", ball)
f.add("ball.positions", "f", get(ball.data.vertices, "co", 3))
ball.data.calc_loop_triangles()
f.add("ball.tris", "i", get(ball.data.loop_triangles, "vertices", 3, "i4"))
boids(ob, "climb", [("GOAL", {}), ("AVERAGE_SPEED", dict(wander=0.4))], dict(ruleset_type="RANDOM"),
      dict(use_land=True, use_climb=True), seed=14)
boids(ob, "climb_all", [("GOAL", dict(object=ball)), ("SEPARATE", {})], None,
      dict(use_land=True, use_climb=True, use_flight=False, land_speed_max=6), seed=15, lifetime=80)
bpy.data.objects.remove(ball)
bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=2.1, location=(0, 0, 1.5))
rock = bpy.context.object
bpy.ops.object.forcefield_toggle()
rock.field.type = "BOID"
rock.field.shape = "SURFACE"
rock.field.strength = -1.0
rock.field.falloff_power = 0.1
moved("rock.matrices", rock)
f.add("rock.positions", "f", get(rock.data.vertices, "co", 3))
rock.data.calc_loop_triangles()
f.add("rock.tris", "i", get(rock.data.loop_triangles, "vertices", 3, "i4"))
boids(ob, "climb_toward", [("GOAL", dict(object=rock)), ("SEPARATE", {})], None,
      dict(use_land=True, use_climb=True, use_flight=False, land_speed_max=6), seed=15, lifetime=80)
for o in (rock, floor.ob, wall.ob):
    bpy.data.objects.remove(o)

# Two flocks that fight. The first does not know of the second.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.8, location=(2.4, 0.3, 3.2))
other = bpy.context.object
add_mesh(f, other, "other")
f.add("other.matrix", "f", matrix(other))
FIGHT = [("FIGHT", dict(distance=6.0, flee_distance=0.5)), ("AVERAGE_SPEED", dict(speed=0.1))]
boids(other, "prey", [("FLOCK", {}), ("AVERAGE_SPEED", dict(speed=0.05))], dict(ruleset_type="RANDOM"),
      dict(strength=0.05, health=0.6), seed=16, count=9, keep=False)
scene.frame_set(1)
boids(ob, "fight", FIGHT, dict(ruleset_type="AVERAGE"),
      dict(strength=2.0, accuracy=0.4, range=1.5, aggression=3.0, air_speed_max=5), [(other, 1, "ENEMY")], seed=17, count=11, keep=False)
out = {}


def both(frame):
    if frame not in T:
        return
    dg = bpy.context.evaluated_depsgraph_get()
    parts = other.evaluated_get(dg).particle_systems[-1].particles
    out.setdefault("location", []).append(get(parts, "location", 3))
    out.setdefault("alive", []).append([p.alive_state == "ALIVE" for p in parts])


run(f, ob, "fight", T, True, both)
f.add("prey.location", "f", np.concatenate(out["location"]))
f.add("prey.alive", "b", np.concatenate(out["alive"]))
drop_systems(ob)
boids(ob, "allies", [("AVOID_COLLISION", dict(use_avoid=True, look_ahead=0.8)), ("SEPARATE", {}), ("FIGHT", dict(distance=5.0))],
      dict(ruleset_type="AVERAGE"), dict(strength=0.01, aggression=0.5), [(other, 1, "FRIEND"), (other, 1, "ENEMY")], seed=18)
f.save("tests/data/particles_boids.fix")
