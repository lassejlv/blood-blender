#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail

[[ $(uname -m) == arm64 ]]
app="$PWD/out/Blood Blender.app"
proof="$PWD/out/mac-proof"
exe="$app/Contents/MacOS/BloodBlender"
mkdir -p "$proof"
if [[ $1 == build ]]; then
    DEVELOPER_DIR=$(python3 - <<'PY'
from pathlib import Path
import re
sdks = list(Path("/Applications").glob("Xcode*.app/Contents/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX[0-9]*.sdk"))
def version(p):
    return tuple(map(int, re.findall(r"\d+", p.name)))
print(max(sdks, key=lambda p: (version(p), version(p.parents[6]))).parents[4])
PY
    )
    export DEVELOPER_DIR
    export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
    # The newest SDK decides how the window looks, this how old a macOS can still open the app.
    export MACOSX_DEPLOYMENT_TARGET=14.0
    if [[ ! -x "$(brew --prefix llvm)/bin/clang" ]]; then brew install llvm; fi
    export BLOOD_CC="$(brew --prefix llvm)/bin/clang"
    printf 'BLOOD_CC=%s\nSDKROOT=%s\nDEVELOPER_DIR=%s\n' "$BLOOD_CC" "$SDKROOT" "$DEVELOPER_DIR" >> "$GITHUB_ENV"
    xcodebuild -version
    xcrun --sdk macosx --show-sdk-version
    "$BLOOD_CC" --version
    tools/wire/wire
    blood pkg fetch
    mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
    manifest=tools/viewport_window/package.blood
    if [[ -f app/window.blood ]] || grep -q '"ui.app"' app/package.blood; then
        manifest=app/package.blood
    fi
    entry=$(sed -n 's/^ *entry: *"\([^"]*\)".*/\1/p' "$manifest")
    test -n "$entry"
    echo "$entry" | tee "$proof/entry.txt"
    blood build "$entry" -o "$exe"
    cp tools/parity/fixtures/suzanne.json "$app/Contents/Resources/"
    icons="$RUNNER_TEMP/BloodBlender.iconset"
    mkdir -p "$icons"
    for size in 16 32 128 256 512; do
        for scale in 1 2; do
            suffix=''
            if [[ $scale == 2 ]]; then suffix='@2x'; fi
            sips -Z "$((size*scale))" pkg/viewport/data/app-icon.png --out "$icons/icon_${size}x${size}${suffix}.png" >/dev/null
        done
    done
    iconutil -c icns "$icons" -o "$app/Contents/Resources/BloodBlender.icns"
    cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>BloodBlender</string>
<key>CFBundleIconFile</key><string>BloodBlender.icns</string>
<key>CFBundleIdentifier</key><string>dev.lassejlv.blood-blender</string>
<key>CFBundleName</key><string>Blood Blender</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSPrincipalClass</key><string>NSApplication</string>
</dict></plist>
PLIST
    plutil -lint "$app/Contents/Info.plist"
    lipo "$exe" -verify_arch arm64
    otool -L "$exe" | tee "$proof/libraries.txt"
    vtool -show-build "$exe" | tee "$proof/sdk.txt"
    codesign --force --sign - --timestamp=none "$app"
    codesign --verify --deep --strict --verbose=2 "$app"
    ditto -c -k --keepParent --sequesterRsrc "$app" "$app.zip"
    ditto -x -k "$app.zip" "$RUNNER_TEMP/unzipped"
    codesign --verify --deep --strict "$RUNNER_TEMP/unzipped/Blood Blender.app"
    exit 0
fi

system_profiler SPDisplaysDataType | tee "$proof/display.txt"
device=$(xcrun swift -e 'import Metal; print(MTLCreateSystemDefaultDevice()?.name ?? "none")')
echo "Metal: $device" | tee "$proof/device.txt"
if [[ $device != none ]]; then
    export VIEWPORT_GPU_TEST=1
    export VIEWPORT_GPU_OUTPUT="$proof/offscreen.png"
fi
MTL_DEBUG_LAYER=1 blood test pkg/viewport pkg/eevee --show-output
if [[ $device == none ]]; then
    echo "::warning::The runner exposes no Metal device. Native CPU tests passed; no GPU image or window was verified."
    exit 0
fi
test -s "$proof/offscreen.png"
script="$PWD/.github/mac-window.py"
export XDG_RUNTIME_DIR="$(mktemp -d /tmp/viewport.XXXXXX)"
cd "$RUNNER_TEMP"
"$RUNNER_TEMP/unzipped/Blood Blender.app/Contents/MacOS/BloodBlender" >"$proof/window.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; rm -rf "$XDG_RUNTIME_DIR"' EXIT
for attempt in {1..20}; do
    sleep 1
    if ! kill -0 "$pid" 2>/dev/null; then tail -30 "$proof/window.log"; exit 1; fi
    wid=$(xcrun swift -e "import CoreGraphics; let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements], kCGNullWindowID) as? [[String:Any]] ?? []; print(windows.first { (\$0[kCGWindowOwnerPID as String] as? Int) == $pid && (\$0[kCGWindowLayer as String] as? Int) == 0 }?[kCGWindowNumber as String] as? Int ?? 0)")
    if [[ $wid != 0 ]]; then
        sleep 3
        screencapture -x -o -l "$wid" "$proof/window.png" && break
    fi
done
if [[ ! -s "$proof/window.png" ]]; then
    echo "::warning::No window capture on the runner. Inspect the offscreen render."
elif [[ $(<"$proof/entry.txt") != viewport_window.main ]]; then
    python3 "$script" "$wid" "$proof" | tee "$proof/interactions.txt"
fi
