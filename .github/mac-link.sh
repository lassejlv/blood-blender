#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Compiles the C and Objective-C files of a program that mac-objects.sh prepared, and links it.
# usage: .github/mac-link.sh FOLDER OUT
set -euo pipefail
for dir in "$1"/sources/*/; do
    args=()
    while IFS= read -r a; do args+=("$a"); done < "$dir/args"
    "$BLOOD_CC" "${args[@]}" -c "$(cat "$dir/source")" -o "$dir/object.o"
    echo "compiled $(cat "$dir/source")"
done
args=()
while IFS= read -r a; do args+=("$a"); done < "$1/link.args"
sed "s|^|$1/|" "$1/link.objects" > "$1/link.rsp"
"$BLOOD_CC" "@$1/link.rsp" "${args[@]}" -o "$2"
