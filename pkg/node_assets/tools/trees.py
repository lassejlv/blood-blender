# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes trees.blood from the asset files of the real Blender: blender --background --factory-startup --python pkg/node_assets/tools/trees.py

It needs blood and zstd. Blender opens the groups, this program's own reader of .blend files turns them into its trees."""
import base64
import json
import os
import subprocess
import tempfile

import bpy

WANTED = (("geometry_nodes_essentials", "Capture Rest Geometry"), ("geometry_nodes_dynamics_assets", "Hair Dynamics"))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

for file, name in WANTED:
    with bpy.data.libraries.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "assets", "nodes", file + ".blend"), link=False) as (_, into):
        into.node_groups = [name]
for _ in range(4):
    for group in list(bpy.data.node_groups):
        if group.library:
            group.make_local()
assert not any(g.library or g.name[-4:-3] == "." for g in bpy.data.node_groups)
for group in bpy.data.node_groups:
    group.use_fake_user = True
with tempfile.TemporaryDirectory() as folder:
    blend, program = os.path.join(folder, "trees.blend"), os.path.join(folder, "pack")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    subprocess.run(["blood", "build", "pack_nodes.main", "-o", program], cwd=ROOT, check=True)
    text = subprocess.run([program, blend], check=True, stdout=subprocess.PIPE).stdout
trees = json.loads(text)
for name, tree in trees.items():
    # The reader does not know the names of a menu that a node has by itself and a group passes on.
    group = bpy.data.node_groups[name]
    inputs = {x.identifier: x for x in group.interface.items_tree if x.item_type == "SOCKET" and x.in_out == "INPUT"}
    for item in tree["inputs"][1:]:
        if item["type"] == "MENU":
            item["default_value"] = inputs[item["identifier"]].default_value
    for node in tree["nodes"][1:]:
        for item in node["inputs"][1:]:
            if item["type"] == "MENU":
                item["default_value"] = next(x for x in group.nodes[node["name"]].inputs if x.identifier == item["identifier"]).default_value
text = json.dumps(trees, separators=(",", ":"), ensure_ascii=False).encode()
packed = subprocess.run(["zstd", "-19", "--ultra", "-c"], input=text, check=True, stdout=subprocess.PIPE).stdout
with open(os.path.join(ROOT, "pkg", "node_assets", "trees.blood"), "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/trees.py from the asset files of Blender %s: %s, with the groups they use.\n\nnamespace node_assets\n\nconst TREES: str = \"%s\"\n"
            % (bpy.app.version_string, " and ".join(n for _, n in WANTED), base64.b64encode(packed).decode()))
print("trees: %d groups, %d bytes, %d packed" % (len(bpy.data.node_groups), len(text), len(packed)))
