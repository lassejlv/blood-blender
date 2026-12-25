#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Compares node trees with the real Blender: one file with every node type there is, each setting changed. How this
# program reads it, what Blender reads of a new file it writes, and of the same file written over. Prints what differs;
# the comments say what may.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
BLENDER="${BLENDER:-$HOME/blender/blender}"
T=pkg/blend_ops/tools
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export PYTHONDONTWRITEBYTECODE=1
facts() { "$BLENDER" -b "$1" -P $T/node_facts.py -- "$2" > "$work/log" 2>&1; [ -f "$2" ] || { tail -5 "$work/log"; echo "Blender cannot open $1"; exit 1; }; }

"$BLENDER" -b --factory-startup -P $T/make_nodes.py -- "$work/nodes.blend" > "$work/log" 2>&1 || { tail -5 "$work/log"; exit 1; }
facts "$work/nodes.blend" "$work/theirs.json"
blood build blend_ops.trees.main -o "$work/trees" > "$work/log" 2>&1 || { tail -20 "$work/log"; exit 1; }
"$work/trees" "$work/nodes.blend" "$work/new.blend" > "$work/ours.json" 2> /dev/null
"$work/trees" "$work/nodes.blend" "$work/over.blend" over > /dev/null 2>&1
facts "$work/new.blend" "$work/new.json"
facts "$work/over.blend" "$work/over.json"
echo "== node trees as this program reads them: the fonts, a fourth number of vectors, and two other names of a color space"
python3 $T/same_nodes.py "$work/theirs.json" "$work/ours.json" --ours
echo "== written into a new file: the fonts, the images, and the views of Switch View"
python3 $T/same_nodes.py "$work/theirs.json" "$work/new.json"
echo "== written over the same file: nothing"
python3 $T/same_nodes.py "$work/theirs.json" "$work/over.json"
exit 0
