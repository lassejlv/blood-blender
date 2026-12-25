#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Has the real Blender read what this program saves, and says where the two scenes differ. Needs
# out/blood-blender and `blood` in PATH. Prints what differs; the comments say what may.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
BLENDER="${BLENDER:-$HOME/blender/blender}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export PYTHONDONTWRITEBYTECODE=1
facts() { "$BLENDER" -b "$1" -P pkg/blend_ops/fixtures/facts.py -- "$2" > "$work/log" 2>&1 && [ -f "$2" ] || { tail -5 "$work/log"; echo "Blender cannot open $1"; exit 1; }; }

cp pkg/blend_ops/fixtures/scene.blend "$work/scene.blend"
cat > "$work/steps" <<S
{"op": "wm.open_mainfile", "args": {"filepath": "$work/scene.blend"}}
{"op": "data.set", "args": {"on": "Cube", "values": {"location": [1, 2, 3]}}}
{"op": "data.set", "args": {"on": "Mesh/Cube", "values": {"remesh_voxel_size": 0.5}}}
{"op": "wm.save_as_mainfile", "args": {"filepath": "$work/edited.blend"}}
S
out/blood-blender script "$work/steps" > /dev/null
facts "$work/edited.blend" "$work/edited.json"
echo "== an edited file: only what was edited, and what follows from it"
python3 pkg/blend_ops/tools/same.py pkg/blend_ops/fixtures/scene.json "$work/edited.json"

blood build blend_ops.anew.main -o "$work/anew" > /dev/null 2>&1
"$work/anew" "$work/scene.blend" "$work/anew.blend"
facts "$work/anew.blend" "$work/anew.json"
echo "== every data-block written into a new file: nothing"
python3 pkg/blend_ops/tools/same.py pkg/blend_ops/fixtures/scene.json "$work/anew.json"

cat > "$work/append.py" <<S
import bpy
for kind, name in (("Object", "Follower"), ("Collection", "Deep"), ("Material", "Red")):
    bpy.ops.wm.append(directory="$work/scene.blend/%s/" % kind, filename=name)
bpy.ops.wm.save_as_mainfile(filepath="$work/theirs.blend")
S
"$BLENDER" -b --factory-startup -P "$work/append.py" > /dev/null 2>&1
cat > "$work/steps" <<S
{"op": "wm.append", "args": {"filepath": "$work/scene.blend/Object/Follower"}}
{"op": "wm.append", "args": {"filepath": "$work/scene.blend/Collection/Deep"}}
{"op": "wm.append", "args": {"filepath": "$work/scene.blend/Material/Red"}}
{"op": "wm.save_as_mainfile", "args": {"filepath": "$work/ours.blend"}}
S
out/blood-blender script "$work/steps" > /dev/null
facts "$work/theirs.blend" "$work/theirs.json"
facts "$work/ours.blend" "$work/ours.json"
echo "== appended to the default scene, Blender and ours: nothing"
python3 pkg/blend_ops/tools/same.py "$work/theirs.json" "$work/ours.json"

cat > "$work/link.py" <<S
import bpy
for kind, name in (("Object", "Follower"), ("Collection", "Deep")):
    bpy.ops.wm.link(directory="$work/scene.blend/%s/" % kind, filename=name)
bpy.ops.wm.save_as_mainfile(filepath="$work/theirs.blend")
S
"$BLENDER" -b --factory-startup -P "$work/link.py" > /dev/null 2>&1
cat > "$work/steps" <<S
{"op": "wm.link", "args": {"filepath": "$work/scene.blend/Object/Follower"}}
{"op": "wm.link", "args": {"filepath": "$work/scene.blend/Collection/Deep"}}
{"op": "wm.save_as_mainfile", "args": {"filepath": "$work/ours.blend"}}
S
out/blood-blender script "$work/steps" > /dev/null
cat > "$work/linked.py" <<S
import bpy
bpy.context.view_layer.update()
for what in ("libraries", "objects", "collections", "meshes", "materials"):
    for x in sorted(getattr(bpy.data, what), key=lambda x: (x.name, bool(x.library))):
        print("LINKED", what, x.name, x.library.name if x.library else "-", x.users, len(x.vertices) if what == "meshes" else [round(v, 4) for r in x.matrix_world for v in r] if what == "objects" else "")
S
for file in theirs ours; do "$BLENDER" -b "$work/$file.blend" -P "$work/linked.py" 2>&1 | grep -E '^LINKED|Error|Warning' > "$work/$file.linked"; done
echo "== linked into the default scene, by Blender and here, and opened by Blender: nothing"
[ -s "$work/theirs.linked" ] || echo "BLENDER DID NOT LINK"
diff "$work/theirs.linked" "$work/ours.linked" || true

for id in $(grep -rhoP '^@core\.IsModifier\(id: "\K\w+' pkg --include='*.blood' --exclude='*_tests.blood' | sort -u); do
    # Each on a cube of its own: all of them on one would make a mesh of many gigabytes.
    echo '{"op": "mesh.primitive_cube_add"}'
    echo "{\"op\": \"object.modifier_add\", \"args\": {\"type\": \"$id\"}}"
done > "$work/steps"
echo "{\"op\": \"wm.save_as_mainfile\", \"args\": {\"filepath\": \"$work/mods.blend\"}}" >> "$work/steps"
out/blood-blender script "$work/steps" > /dev/null
"$BLENDER" -b "$work/mods.blend" -P pkg/blend_ops/tools/modifiers.py 2>&1 | sed -n '/^==/,/^--/p'

cat > "$work/steps" <<S
{"op": "object.select_pattern", "args": {"pattern": "Cube"}}
{"op": "object.modifier_add", "args": {"type": "COLLISION"}}
{"op": "mesh.primitive_grid_add", "args": {"x_subdivisions": 8, "y_subdivisions": 8, "size": 3, "location": [0, 0, 2]}}
{"op": "object.modifier_add", "args": {"type": "CLOTH"}}
{"op": "mesh.primitive_ico_sphere_add", "args": {"subdivisions": 2, "location": [5, 0, 2]}}
{"op": "object.modifier_add", "args": {"type": "SOFT_BODY"}}
{"op": "mesh.primitive_plane_add", "args": {"size": 2, "location": [-5, 0, 0]}}
{"op": "object.particle_system_add"}
{"op": "object.effector_add", "args": {"type": "WIND", "location": [-7, 0, 0]}}
{"op": "mesh.primitive_cube_add", "args": {"size": 1, "location": [0, 6, 3]}}
{"op": "rigidbody.object_add", "args": {"type": "ACTIVE"}}
{"op": "mesh.primitive_plane_add", "args": {"size": 4, "location": [0, 6, 0]}}
{"op": "rigidbody.object_add", "args": {"type": "PASSIVE"}}
{"op": "wm.save_as_mainfile", "args": {"filepath": "$work/simulated.blend"}}
S
out/blood-blender script "$work/steps" > /dev/null
for file in --factory-startup "$work/simulated.blend"; do
    "$BLENDER" -b "$file" -P pkg/blend_ops/tools/simulations.py 2>&1 | sed -n '/^==/,/^--/p' > "$work/run$([ -f "$file" ] && echo ours || echo theirs)"
done
echo "== 20 frames of cloth, soft body, particles in wind and rigid bodies, set up in Blender and here: nothing"
[ -s "$work/runtheirs" ] || echo "BLENDER DID NOT RUN THEM"
diff "$work/runtheirs" "$work/runours" || true

images=pkg/blend_ops/tools/check_images.py
"$BLENDER" -b --factory-startup -P "$images" -- make "$work/images.blend" > /dev/null 2>&1
"$work/anew" "$work/images.blend" "$work/kept.blend"
"$work/anew" "$work/images.blend" "$work/repacked.blend" --repack
for name in images kept repacked; do "$BLENDER" -b "$work/$name.blend" -P "$images" -- tell "$work/$name.json" > /dev/null 2>&1; done
echo "== images in a new file: nothing"
python3 "$images" same "$work/images.json" "$work/kept.json"
echo "== and packed again: the sizes of the files, and no pixels"
python3 "$images" same "$work/images.json" "$work/repacked.json"

mkdir "$work/changed"
SAVING_OUTPUT="$work/changed" BLOOD_NO_VERDICT_CACHE=1 blood test app/saving_tests.blood > "$work/log" 2>&1 || { tail -40 "$work/log"; exit 1; }
echo "== every setting of every modifier, changed: nothing"
for file in "$work"/changed/*.blend; do
    "$BLENDER" -b "$file" -P pkg/blend_ops/tools/changed.py -- "${file%.blend}.json" > "$work/log" 2>&1 || true
    grep -o 'DIFFERS .*' "$work/log" || true
    grep -q '^READ' "$work/log" || echo "BLENDER CRASHES on $(basename "$file" .blend)"
done
echo "$(ls "$work"/changed/*.blend | wc -l) modifiers"

echo "{\"op\": \"wm.save_as_mainfile\", \"args\": {\"filepath\": \"$work/new.blend\"}}" | out/blood-blender script - > /dev/null
"$BLENDER" -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_as_mainfile(filepath='$work/theirs.blend')" > /dev/null 2>&1
facts "$work/theirs.blend" "$work/theirs.json"
facts "$work/new.blend" "$work/new.json"
echo "== the default scene: nothing"
python3 pkg/blend_ops/tools/same.py "$work/theirs.json" "$work/new.json"

pkg/blend_ops/tools/check_nodes.sh
