# SPDX-License-Identifier: GPL-3.0-or-later
"""Records Camera Solver, Object Solver and Follow Track with a movie clip that Blender really solved:
points in front of a moving camera, and more points on an object that moves by itself."""
import os
import random
import sys
import tempfile

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import dump, flat
from constraint_common import *

random.seed(51)
bpy.ops.wm.read_factory_settings(use_empty=True)
layer, world = bpy.context.view_layer, bpy.context.scene
W, H, LENGTH = 640, 360, 24
folder = tempfile.mkdtemp()
image = bpy.data.images.new("frame", W, H)
image.file_format = "PNG"
for f in range(1, LENGTH + 1):
    image.filepath_raw = os.path.join(folder, "%04d.png" % f)
    image.save()
clip = bpy.data.movieclips.load(os.path.join(folder, "0001.png"))
clip.frame_start = 5
tracking = clip.tracking
tracking.camera.sensor_width, tracking.camera.focal_length = 36, 30
tracking.camera.k1 = tracking.camera.k2 = tracking.camera.k3 = 0


def project(p):
    s = 30 / 36
    return (0.5 + s * p[0] / -p[2], 0.5 + s * p[1] / -p[2] * W / H)


def shoot(tracks, path):
    points = [Vector((u(-2, 2), u(-1, 1), u(-9, -5))) for _ in range(14)]
    names = []
    for i, p in enumerate(points):
        t = tracks.new(name="T%02d" % i, frame=1)
        for f in range(1, LENGTH + 1):
            if i == 2 and f in (9, 10, 11):
                continue
            t.markers.insert_frame(f, co=project(path(f).inverted() @ p))
        names.append(t.name)
    return names


def camera_path(f):
    return Matrix.LocRotScale(Vector((0.12 * f, 0.03 * f, 0.02 * f)), Matrix.Rotation(0.012 * f, 3, "Y"), None)


def object_path(f):
    return Matrix.LocRotScale(Vector((-0.1 * f, 0.02 * f, 0.03 * f)), Matrix.Rotation(-0.02 * f, 3, "Y"), None)


shoot(tracking.tracks, camera_path)
thing = tracking.objects.new("thing")
thing.scale = 1.7
shoot(thing.tracks, object_path)
window = bpy.context.window_manager.windows[0]
area = window.screen.areas[0]
area.type = "CLIP_EDITOR"
space = area.spaces.active
space.clip = clip
for i, ob in enumerate(tracking.objects):
    tracking.objects.active = ob
    ob.keyframe_a, ob.keyframe_b = 1, LENGTH
    with bpy.context.temp_override(window=window, area=area, region=[r for r in area.regions if r.type == "WINDOW"][0]):
        assert bpy.ops.clip.solve_camera() == {"FINISHED"}
    assert ob.reconstruction.is_valid, ob.name
tracking.tracks[1].offset = (0.05, -0.03)
world.active_clip = clip

KEYS = [1, 9, 17, 25, 31]
mother = link("mother")
cams = []
for k, kind in enumerate(["PERSP", "ORTHO"]):
    data = bpy.data.cameras.new(kind)
    data.type = kind
    data.lens, data.ortho_scale, data.sensor_width = u(20, 70), u(3, 8), u(24, 40)
    data.shift_x, data.shift_y = u(-0.2, 0.2), u(-0.2, 0.2)
    cams.append([link(kind + t, data, parent=None) for t in ("", "0")])
    for ob in cams[k]:
        ob.parent, ob.matrix_parent_inverse = mother, cams[k][0].matrix_parent_inverse if ob is not cams[k][0] else Matrix.Translation(vec(-1, 1))
    cams[k][1].matrix_parent_inverse = cams[k][0].matrix_parent_inverse
    animate(cams[k], KEYS, 2.0, (0.8, 1.2))
cams[0][0].constraints.new("CAMERA_SOLVER")
world.camera = cams[0][0]
free = [link("free", mode="YXZ"), link("free0", mode="YXZ")]
hero = rig("hero", [{"name": "root"}], twins=2)
for item in ([mother], free, hero):
    animate(item, KEYS)
animate([ob.pose.bones["root"] for ob in hero], KEYS, 0.7, (0.7, 1.4))
wall = bpy.data.meshes.new("wall")
wall.from_pydata([(-30, -30, u(-1, 1)), (30, -30, u(-1, 1)), (30, 30, u(-1, 1)), (-30, 30, u(-1, 1))], [], [(0, 1, 2, 3)])
wall = link("wall", wall)
animate([wall], KEYS, 2.0)
learn_defaults(mother)


def state(name=""):
    if name:
        return flat(hero[0].evaluated_get(layer.depsgraph).pose.bones[name].matrix)
    return flat(free[0].evaluated_get(layer.depsgraph).matrix_world)


scenes, cases = [], []
SIZES = [(1920, 1080, 1, 1, 1, 1), (800, 1000, 1, 1.5, 1.2, 1), (1000, 300, 1.3, 1, 1, 2)]
for n, frame in enumerate([5.0, 7.0, 14.5, 16.25, 22.0, 30.0, 2.0]):
    w, h, ax, ay, cx, cy = SIZES[n % 3]
    world.render.resolution_x, world.render.resolution_y = w, h
    world.render.pixel_aspect_x, world.render.pixel_aspect_y = ax, ay
    clip.display_aspect = (cx, cy)
    world.frame_set(int(frame), subframe=frame % 1)
    scene = Scene()
    here = {
        "frame": frame, "render": [w, h], "render_aspect": [world.render.pixel_aspect_x, world.render.pixel_aspect_y], "clip_aspect": list(clip.display_aspect),
        "cameras": [{
            "world": flat(c[0].evaluated_get(layer.depsgraph).matrix_world), "own": flat(c[1].evaluated_get(layer.depsgraph).matrix_world), "ortho": c[0].data.type == "ORTHO",
            "lens": c[0].data.lens, "ortho_scale": c[0].data.ortho_scale, "sensor": c[0].data.sensor_width, "shift": [c[0].data.shift_x, c[0].data.shift_y],
        } for c in cams], "wall": scene.target(wall),
    }
    for i in range(26):
        name = ["", "root"][i % 2]
        twin = scene.target(hero[1], name) if name else scene.target(free[1])
        item = hero[0].pose.bones[name] if name else free[0]
        kind = "CAMERA_SOLVER" if i < 2 else "OBJECT_SOLVER" if i < 6 else "FOLLOW_TRACK"
        con = item.constraints.new(kind)
        con.owner_space = random.choice(["WORLD", "LOCAL"])
        case = {"scene": n, "owner": twin, "targets": [[]]}
        k = random.randrange(2)
        if kind == "OBJECT_SOLVER":
            con.object, con.camera = "thing", cams[k][0]
            con.set_inverse_pending = i >= 4
        if kind == "FOLLOW_TRACK":
            con.object = random.choice(["", "thing"])
            con.track = "T%02d" % random.randrange(4)
            con.camera = cams[k][0]
            con.use_3d_position = i % 3 == 0
            con.frame_method = ["STRETCH", "FIT", "CROP"][i // 3 % 3]
            con.use_undistorted_position = i % 7 == 6
            if i % 5 == 4:
                con.depth_object = wall
                case["depth"] = True
        case |= {"camera": k, "stack": [settings(con)]}
        layer.update()
        assert con.is_valid
        case["got"] = state(name)
        if kind == "OBJECT_SOLVER" and i >= 4:
            # The inverse stays for later frames, but Python cannot read it.
            world.frame_set(19)
            later = Scene()
            case["later"] = {"camera": flat(cams[k][0].evaluated_get(layer.depsgraph).matrix_world), "owner": later.target(hero[1], name) if name else later.target(free[1]), "got": state(name)}
            case["later"]["scene"] = later.dump()
            world.frame_set(int(frame), subframe=frame % 1)
        cases.append(case)
        item.constraints.remove(con)
        layer.update()
    scenes.append(scene.dump() | here)
solved = [{
    "name": ob.name, "scale": None if ob.is_camera else ob.scale, "frames": [c.frame for c in ob.reconstruction.cameras],
    "matrices": [flat(c.matrix) for c in ob.reconstruction.cameras],
    "tracks": [{
        "name": t.name, "bundle": list(t.bundle) if t.has_bundle else [], "offset": list(t.offset),
        "frames": [m.frame for m in t.markers], "markers": [list(m.co) for m in t.markers],
    } for t in list(ob.tracks)[:4]],
} for ob in tracking.objects]
mesh = wall.data
mesh.calc_loop_triangles()
rec = {"positions": [list(v.co) for v in mesh.vertices], "corner_verts": [l.vertex_index for l in mesh.loops], "corner_tris": [list(t.loops) for t in mesh.loop_triangles]}
dump("constraint_track.json", {"clip_start": clip.frame_start, "clip_size": list(clip.size), "solved": solved, "wall": rec, "scenes": scenes, "cases": cases})
