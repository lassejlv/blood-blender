# SPDX-License-Identifier: GPL-3.0-or-later
"""Records the columns Blender's spreadsheet shows, which only a window works out.

xvfb-run -a -s "-screen 0 1280x800x24" ~/blender/blender --factory-startup -P sheet.py -- sheet.json
"""
import json
import sys
import bpy

OUT = sys.argv[sys.argv.index("--") + 1]


def instancer():
    tree = bpy.data.node_groups.new("Instances", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    start, end = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    spread, cube = tree.nodes.new("GeometryNodeInstanceOnPoints"), tree.nodes.new("GeometryNodeMeshCube")
    spread.inputs["Rotation"].default_value = (0.3, -0.2, 1.1)
    spread.inputs["Scale"].default_value = (0.5, 1.5, 2.0)
    tree.links.new(start.outputs[0], spread.inputs["Points"])
    tree.links.new(cube.outputs["Mesh"], spread.inputs["Instance"])
    tree.links.new(spread.outputs[0], end.inputs[0])
    return tree


def scenes():
    cube = bpy.data.objects["Cube"]
    group = cube.vertex_groups.new(name="Group")
    group.add([0, 1], 0.5, "REPLACE")
    cube.data.attributes.new("small", "INT8", "POINT")
    cube.data.attributes.new("tint", "FLOAT_COLOR", "CORNER")
    yield "cube", cube, [("MESH", d) for d in ("POINT", "EDGE", "FACE", "CORNER")]
    bpy.ops.mesh.primitive_plane_add()
    plane = bpy.context.object
    plane.modifiers.new("Nodes", "NODES").node_group = instancer()
    yield "instances", plane, [("INSTANCES", "INSTANCE"), ("MESH", "POINT")]
    bpy.ops.curve.primitive_bezier_curve_add()
    yield "curve", bpy.context.object, [("CURVE", "POINT"), ("CURVE", "CURVE")]


def steps():
    window = bpy.context.window_manager.windows[0]
    area = max(window.screen.areas, key=lambda a: a.width * a.height)
    area.ui_type = "SPREADSHEET"
    space = area.spaces.active
    found = []
    for name, ob, tables in scenes():
        bpy.context.view_layer.objects.active = ob
        for component, domain in tables:
            for internal in (False, True):
                space.geometry_component_type = component
                space.attribute_domain = domain
                space.show_internal_attributes = internal
                area.tag_redraw()
                yield
                yield
                table = space.tables.active
                found.append({"scene": name, "component": component, "domain": domain, "internal": internal,
                              "columns": [c.id.name for c in table.columns] if table else []})
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("[\n" + ",\n".join(json.dumps(x) for x in found) + "\n]\n")
    bpy.ops.wm.quit_blender()
    yield


run = steps()


def tick():
    next(run, None)
    return 0.2


bpy.app.timers.register(tick, first_interval=1.0)
