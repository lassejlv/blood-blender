# SPDX-License-Identifier: GPL-3.0-or-later
"""Smoke and fire in real domains, frame by frame:
    ~/blender/blender --background --factory-startup --threads 1 --python pkg/sim/tests/oracle/fluid_domain.py
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fluid_scene import STRIDE, Fix, Scene  # noqa: E402

fix = Fix()
GRIDS = ["density", "vel", "flags"]
HEAT = GRIDS + ["heat"]
FIRE = HEAT + ["fuel", "react", "flame"]
COLOR = ["color_r", "color_g", "color_b"]
only = os.environ.get("FLUID_ONLY", "")


def run(s, last, grids, every=1):
    for f in range(1, last + 1):
        steps = s.frame(f)
        fix.add(f"{s.name}.{f}.dt", "f", steps)
        if f % every == 0 or f == last or f == 1:
            for g in grids + ["pressure", "emissionIn"]:
                s.keep(f, g)
    print(s.name, "steps in the last frame", len(steps), "smoke", s.grid("density").sum(), "speed", abs(s.grid("vel")).max())


def plume():
    s = Scene(fix, "plume", domain_type="GAS", resolution_max=24, walls=())
    s.domain()
    s.sphere("flow", 0.3, (0.05, 0.02, 0.4), flow_type="SMOKE", flow_behavior="INFLOW", temperature=2.0)
    run(s, 24, FIRE, 4)


def fire():
    s = Scene(fix, "fire", domain_type="GAS", resolution_max=16, walls=("bottom",), vorticity=0.3, flame_max_temp=4.0,
              flame_smoke_color=(0.2, 0.3, 0.4), alpha=0.5, beta=2.0, use_dissolve_smoke=True, dissolve_speed=30)
    s.domain(size=(1.4, 1.2, 2.0))
    s.sphere("flow", 0.25, (0.03, -0.05, 0.3), flow_type="BOTH", flow_behavior="INFLOW", fuel_amount=1.4,
             smoke_color=(0.9, 0.5, 0.1), use_absolute=False, density=0.6)
    run(s, 16, FIRE + COLOR, 4)


def closed():
    s = Scene(fix, "closed", domain_type="GAS", resolution_max=18, walls=("left", "right", "front", "back", "bottom", "top"),
              use_dissolve_smoke=True, use_dissolve_smoke_log=False, dissolve_speed=40, delete_in_obstacle=True, use_adaptive_timesteps=False)
    s.domain(size=(2.0, 1.5, 1.8), rotation=(0.1, 0.2, 0.3), scale=(1.1, 0.9, 1.2))
    s.sphere("flow", 0.25, (0.2, 0.1, 0.5), flow_type="SMOKE", flow_behavior="INFLOW", temperature=1.0, fuel_amount=0.0,
             use_initial_velocity=True, velocity_normal=0.4, velocity_coord=(0.1, 0.0, 0.7), volume_density=0.5)
    s.cube("block", 0.5, (0.1, 0.0, 1.2), rotation=(0.3, 0.4, 0.5))
    s.sphere("drain", 0.2, (-0.6, 0.2, 1.5), flow_behavior="OUTFLOW", flow_type="SMOKE", fuel_amount=0.0)
    run(s, 16, HEAT, 4)


def moving():
    s = Scene(fix, "moving", fps=12, domain_type="GAS", resolution_max=16, walls=("bottom",), vorticity=0.1, timesteps_min=2, cfl_condition=1.0)
    s.domain()
    a = s.sphere("flow", 0.2, (-0.5, 0, 0.4), flow_type="SMOKE", flow_behavior="INFLOW", fuel_amount=0.0,
                 use_initial_velocity=True, velocity_factor=0.8, subframes=2)
    s.move(a, (-0.5, 0, 0.4), (0.5, 0.2, 0.5), 1, 10)
    b = s.cube("block", 0.5, (0.6, 0.0, 1.4), rotation=(0.3, 0.4, 0.5), subframes=1)
    s.move(b, (0.6, 0, 1.4), (-0.4, 0.1, 1.2), 1, 12)
    bpy.ops.object.effector_add(type="WIND", location=(-2, 0, 1), rotation=(0, 1.2, 0))
    w = bpy.context.object
    w.field.strength = 3.0
    w.field.flow = 0.2
    bpy.ops.object.effector_add(type="TURBULENCE", location=(0.2, 0.1, 1))
    t = bpy.context.object
    t.field.strength = 2.0
    t.field.size = 0.4
    t.field.noise = 0.5
    t.field.seed = 7
    bpy.context.view_layer.update()
    for o, n in ((w, "wind"), (t, "turbulence")):
        fix.add(f"moving.{n}", "f", [x for c in o.matrix_world.transposed() for x in c])
    run(s, 10, HEAT + ["forces"], 2)


def adaptive():
    s = Scene(fix, "adaptive", domain_type="GAS", resolution_max=32, walls=(), use_adaptive_domain=True, adapt_margin=2, additional_res=8, adapt_threshold=0.02)
    d = s.domain()
    s.move(d, (0, 0, 1), (0.4, 0.1, 1.2), 1, 12)
    s.sphere("flow", 0.2, (0.05, 0.02, 0.4), flow_type="SMOKE", flow_behavior="INFLOW", temperature=3.0, fuel_amount=0.0)
    for f in range(1, 17):
        steps = s.frame(f)
        fix.add(f"adaptive.{f}.dt", "f", steps)
        r = s.var("gs")
        fix.add(f"adaptive.{f}.res", "i", [r.x, r.y, r.z])
        if f % 4 == 0:
            for g in HEAT + ["emissionIn"]:
                s.keep(f, g)
    print("adaptive", r, s.grid("density").sum())


for scene in (plume, fire, closed, moving, adaptive):
    if only in scene.__name__:
        scene()
fix.add("stride", "i", [STRIDE])
if not only or STRIDE == 1:
    fix.save("tests/data/fluid_domain.fix")
sys.stdout.flush()
os._exit(0)
