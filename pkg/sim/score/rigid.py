# SPDX-License-Identifier: GPL-3.0-or-later
"""How the real Blender answers a case of rigid bodies, for tools/parity. rigid.blood answers for the port.

A case has:
  "bodies": {"NAME": {"mesh": .., "loc", "quat" (w first), "scale", "settings": {RNA properties},
             "lock_location", "lock_rotation",
             "deform": [x, y, z], a shape key that stretches the base mesh,
             "final": a mesh that a modifier puts in its place,
             "path": [loc, ..], where the object's animation has it on each frame from the first,
             "part_of": NAME of a compound; the part is left out when that body has another shape}}
  "joints": {"NAME": {"object1", "object2", "loc", "quat", "settings"}}
  "subject": the body, or in a check of a constraint the joint, that "props" belong to
  "world": {"gravity", "fps", properties of the rigid body world}, "frames"
The answer is the matrix of every body on every frame. Parts of a compound are left out: they only
follow their parent. For animated bodies, Blender's RIGIDBODY_REBUILD races the transform update
at start+1. Use Blender's serial dependency graph so Bullet always starts from the evaluated pose.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import bpy
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "parity" / "oracle"))
import items
import numpy

SHAPE = {"type": "ACTIVE", "collision_shape": "CONVEX_HULL", "mesh_source": "DEFORM"}


def place(ob, spec):
    ob.location = spec.get("loc", (0, 0, 0))
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = spec.get("quat", (1, 0, 0, 0))
    ob.scale = spec.get("scale", (1, 1, 1))


def swap(mesh):
    """Geometry nodes that give `mesh` for whatever comes in."""
    tree = bpy.data.node_groups.new("swap", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    info = tree.nodes.new("GeometryNodeObjectInfo")
    info.inputs["Object"].default_value = bpy.data.objects.new("final", items.make_mesh(mesh))
    tree.links.new(info.outputs["Geometry"], tree.nodes.new("NodeGroupOutput").inputs[0])
    return tree


def add_body(world, name, spec, settings, made):
    me = items.make_mesh(spec["mesh"], name)
    ob = made[name] = bpy.data.objects.new(name, me)
    place(ob, spec)
    ob.lock_location = spec.get("lock_location", (False,) * 3)
    ob.lock_rotation = spec.get("lock_rotation", (False,) * 3)
    bpy.context.scene.collection.objects.link(ob)
    if "part_of" in spec:
        ob.parent = made[spec["part_of"]]
    if "deform" in spec:
        co = numpy.empty(len(me.vertices) * 3, numpy.float32)
        me.vertices.foreach_get("co", co)
        ob.shape_key_add(name="Basis")
        key = ob.shape_key_add(name="deform")
        key.data.foreach_set("co", (co.reshape(-1, 3) * numpy.array(spec["deform"], numpy.float32)).ravel())
        key.value = 1
    if "final" in spec:
        ob.modifiers.new("final", "NODES").node_group = swap(spec["final"])
    for i, loc in enumerate(spec.get("path", [])):
        ob.location = loc
        ob.keyframe_insert("location", frame=1 + i)
    world.collection.objects.link(ob)
    items.set_props(ob.rigid_body, {**SHAPE, **settings})


def run(case, joints):
    scene = bpy.context.scene
    bodies = case["bodies"]
    settings = {name: dict(spec.get("settings", {})) for name, spec in bodies.items()}
    if case["feature"] == "physics.RIGID_BODY":
        settings[case["subject"]].update(case.get("props", {}))
    frames = case["frames"]
    before = [tuple(scene.gravity), scene.render.fps, scene.frame_start, scene.frame_end]
    if scene.rigidbody_world:
        bpy.ops.rigidbody.world_remove()
    bpy.ops.rigidbody.world_add()
    try:
        world = scene.rigidbody_world
        world.collection = bpy.data.collections.new("bodies")
        world.constraints = bpy.data.collections.new("joints")
        more = dict(case.get("world", {}))
        scene.gravity = more.pop("gravity", (0, 0, -9.81))
        scene.render.fps = more.pop("fps", 24)
        items.set_props(world, more)
        scene.frame_start, scene.frame_end = 1, frames
        world.point_cache.frame_start, world.point_cache.frame_end = 1, frames
        made = {}
        for name, spec in bodies.items():
            whole = spec.get("part_of")
            if whole is None or settings[whole].get("collision_shape") == "COMPOUND":
                add_body(world, name, spec, settings[name], made)
        for name, spec in joints.items():
            ob = bpy.data.objects.new(name, None)
            place(ob, spec)
            scene.collection.objects.link(ob)
            world.constraints.objects.link(ob)
            more = dict(spec.get("settings", {}))
            if name == case["subject"]:
                more = {"type": case["feature"].split(".")[1], **more, **case.get("props", {})}
            ob.rigid_body_constraint.object1 = made[spec["object1"]]
            ob.rigid_body_constraint.object2 = made[spec["object2"]]
            items.set_props(ob.rigid_body_constraint, more)
        shown = [name for name in made if "part_of" not in bodies[name]]
        out = {name: [] for name in shown}
        for frame in range(1, frames + 1):
            scene.frame_set(frame)
            deps = bpy.context.evaluated_depsgraph_get()
            for name in shown:
                out[name].append(made[name].evaluated_get(deps).matrix_world.copy())
        return out
    finally:
        bpy.ops.rigidbody.world_remove()
        scene.gravity, scene.render.fps, scene.frame_start, scene.frame_end = before


def serial_animation(case):
    with tempfile.TemporaryDirectory() as folder:
        request = Path(folder, "scene.json")
        answer = Path(folder, "transforms.json")
        request.write_text(json.dumps(case))
        subprocess.run([bpy.app.binary_path, "--background", "--factory-startup",
                        "--debug-depsgraph-no-threads", "--python-exit-code", "1",
                        "--python", __file__, "--", str(request), str(answer)], check=True)
        return json.loads(answer.read_text())


def rigid(case, w):
    joints = case.get("joints", {})
    animated = any(body.get("path") for body in case["bodies"].values())
    out = serial_animation(case) if animated and case["feature"] == "physics.RIGID_BODY" else run(case, joints)
    if case["feature"] == "physics.RIGID_BODY":
        changed = any(m != all_[0] for all_ in out.values() for m in all_)
    else:  # A constraint did something when the bodies go elsewhere without it.
        for name in ("objects", "meshes", "node_groups", "actions", "collections"):
            bpy.data.batch_remove(list(getattr(bpy.data, name)))
        changed = out != run(case, {k: v for k, v in joints.items() if k != case["subject"]})
    return {"out": {"matrix " + name: items.transforms(all_, w) for name, all_ in out.items()}, "changed": changed}


if __name__ == "__main__":
    import drivers
    drivers.start()
    drivers.clean()
    case = json.loads(Path(sys.argv[-2]).read_text())
    result = run(case, case.get("joints", {}))
    Path(sys.argv[-1]).write_text(json.dumps({k: [[list(row) for row in m] for m in matrices]
                                              for k, matrices in result.items()}))
