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

for id in $(grep -rhoP '^@core\.IsModifier\(id: "\K\w+' pkg --include='*.blood' --exclude='*_tests.blood' | sort -u); do
    echo "{\"op\": \"object.modifier_add\", \"args\": {\"type\": \"$id\"}}"
done > "$work/steps"
echo "{\"op\": \"wm.save_as_mainfile\", \"args\": {\"filepath\": \"$work/mods.blend\"}}" >> "$work/steps"
out/blood-blender script "$work/steps" > /dev/null
"$BLENDER" -b "$work/mods.blend" -P pkg/blend_ops/tools/modifiers.py 2>&1 | sed -n '/^==/,/^--/p'

echo "{\"op\": \"wm.save_as_mainfile\", \"args\": {\"filepath\": \"$work/new.blend\"}}" | out/blood-blender script - > /dev/null
"$BLENDER" -b --factory-startup --python-expr "import bpy; bpy.ops.wm.save_as_mainfile(filepath='$work/theirs.blend')" > /dev/null 2>&1
facts "$work/theirs.blend" "$work/theirs.json"
facts "$work/new.blend" "$work/new.json"
echo "== the default scene: Blender's, then ours"
python3 pkg/blend_ops/tools/same.py "$work/theirs.json" "$work/new.json"
