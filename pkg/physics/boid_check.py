# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender particle_boids.cc: state and rule lists, and boids.cc: resulting motion."""
import bpy
import drivers
import items


def add(placement=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(location=placement)
    ob = bpy.context.object
    bpy.ops.object.particle_system_add()
    ps = ob.particle_systems.active
    ps.settings.physics_type = "BOIDS"
    return ob, ps


def snapshot(b):
    labels, numbers = [], [b.active_boid_state_index, len(b.states)]
    for state in b.states:
        labels.append(state.name)
        numbers.extend([state.active_boid_rule_index, state.rule_fuzzy, len(state.rules)])
        for rule in state.rules:
            labels.append(rule.name)
            numbers.extend([rule.use_in_air, rule.use_on_land, getattr(rule, "distance", 0),
                            getattr(rule, "fear_factor", 0), getattr(rule, "speed", 0.5),
                            getattr(rule, "flee_distance", 100), getattr(rule, "look_ahead", 2)])
    return labels, numbers


def operation(case, w):
    ob, ps = add()
    b = ps.settings.boids
    op = case["feature"].split(".")[-1]
    with bpy.context.temp_override(object=ob, particle_system=ps, particle_settings=ps.settings):
        if op.startswith("state_") and op != "state_add":
            bpy.ops.boid.state_add()
            if op == "state_move_down":
                bpy.ops.boid.state_move_up()
        if op.startswith("rule_") and op != "rule_add":
            bpy.ops.boid.rule_add(type="GOAL")
            if op == "rule_move_down":
                bpy.ops.boid.rule_move_up()
        before = snapshot(b)
        assert "FINISHED" in getattr(bpy.ops.boid, op)(**case.get("props", {}))
    labels, numbers = snapshot(b)
    return {"changed": before != (labels, numbers), "out": {"order": items.text(labels), "states": items.values(numbers, w)}}


def setup(ob, ps, kind, target, enabled=True):
    settings = ps.settings
    ps.seed = 4
    settings.count, settings.frame_end, settings.particle_size, settings.time_tweak = 14, 1, 0.14, 1.4
    settings.boids.air_personal_space = 3
    state = settings.boids.states[0]
    with bpy.context.temp_override(object=ob, particle_system=ps, particle_settings=settings):
        while state.rules:
            state.active_boid_rule_index = 0
            bpy.ops.boid.rule_del()
        if kind not in ("AVERAGE_SPEED",) and enabled:
            bpy.ops.boid.rule_add(type="GOAL" if kind == "BOID" else kind)
            rule = state.rules[-1]
            if kind in ("GOAL", "AVOID", "FOLLOW_LEADER"):
                rule.object = target
            if kind == "AVOID_COLLISION":
                rule.use_avoid = True
            if kind == "FIGHT":
                bpy.ops.particle.new_target()
                ps.targets[-1].object = target
                ps.targets[-1].alliance = "ENEMY"
        if kind != "AVERAGE_SPEED" or enabled:
            bpy.ops.boid.rule_add(type="AVERAGE_SPEED")
            state.rules[-1].wander, state.rules[-1].speed = 0.55, 0.3
    state.ruleset_type = "AVERAGE"
    settings.update_tag()


def run(kind, enabled):
    drivers.clean()
    ob, ps = add()
    at = (2.5, 1, 2)
    if kind == "FIGHT":
        target, enemy = add(at)
        setup(target, enemy, "FLOCK", None)
    elif kind == "BOID":
        bpy.ops.object.effector_add(type="BOID", location=at)
        target = bpy.context.object
        target.field.strength = -1 if enabled else 0
    else:
        bpy.ops.object.empty_add(location=at)
        target = bpy.context.object
    setup(ob, ps, kind, target, enabled or kind == "BOID")
    bpy.context.view_layer.update()
    out = {}
    for t in range(1, 13):
        bpy.context.scene.frame_set(t)
        if t in (2, 6, 12):
            particles = drivers.evaluated(ob).particle_systems[0].particles
            out[f"frame {t}"] = [[*p.location, *p.velocity, *p.rotation, *p.angular_velocity, p.size] for p in particles]
    return out


def motion(case, w):
    kind = case["feature"].split(".")[-1]
    if kind == "BOIDS":
        kind = "FLOCK"
    result = run(kind, True)
    return {"changed": result != run(kind, False), "out": {k: items.values(v, w, 14) for k, v in result.items()}}
