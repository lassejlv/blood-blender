#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Compiles a program for the Mac on Linux, which has the memory for it, all but the C and Objective-C
# files. mac-link.sh does the rest on a Mac. usage: .github/mac-objects.sh ENTRY FOLDER [--opt 0]
set -euo pipefail
mkdir -p "$2"
export MAC_BUNDLE
MAC_BUNDLE=$(cd "$2" && pwd)
rm -rf "${MAC_BUNDLE:?}"/*
export BLOOD_CC="$PWD/.github/mac-cc" MACOSX_DEPLOYMENT_TARGET=14.0
# It ends with an error, since there is no codesign here. What counts is whether it came to the link.
blood build "$1" --target macos-arm64 -o "$MAC_BUNDLE/program" "${@:3}" 2>&1 | tee "$MAC_BUNDLE/log" || true
rm -f "$MAC_BUNDLE/program"
if [[ ! -s $MAC_BUNDLE/link.objects ]]; then echo "::error::$1 was not compiled for the Mac"; exit 1; fi
echo "$(wc -l < "$MAC_BUNDLE/link.objects") objects, $(du -sh "$MAC_BUNDLE" | cut -f1)"
