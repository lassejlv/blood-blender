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
    if [[ ! -x "$(brew --prefix llvm)/bin/clang" ]]; then brew install llvm; fi
    export BLOOD_CC="$(brew --prefix llvm)/bin/clang"
    printf 'BLOOD_CC=%s\nSDKROOT=%s\nDEVELOPER_DIR=%s\n' "$BLOOD_CC" "$SDKROOT" "$DEVELOPER_DIR" >> "$GITHUB_ENV"
    xcodebuild -version
    xcrun --sdk macosx --show-sdk-version
    "$BLOOD_CC" --version
    if [[ ! -f pkg/wired/package.blood ]]; then
        mkdir -p pkg/wired
        printf 'Package {\n    name: "wired"\n    version: "0.1.0"\n}\n' > pkg/wired/package.blood
    fi
    blood pkg fetch
    tools/wire/wire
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
    cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>BloodBlender</string>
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
    # Compile every module independently so the log includes all diagnostics,
    # even when the first invalid module stops construction of the renderer.
    xcrun swift - pkg/viewport/shaders/msl/*.inc <<'SWIFT'
import Metal
import Foundation
let device = MTLCreateSystemDefaultDevice()!
let queue = device.makeCommandQueue()!
let cmd = queue.makeCommandBuffer()!
let buffer = device.makeBuffer(length: 4096, options: .storageModeShared)!
let blit = cmd.makeBlitCommandEncoder()!
blit.fill(buffer: buffer, range: 0..<4096, value: 42)
blit.endEncoding()
cmd.commit()
cmd.waitUntilCompleted()
print("Independent Metal blit:", cmd.status.rawValue, cmd.error as Any, buffer.contents().load(as: UInt8.self))
let textureDesc = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba8Unorm, width: 16, height: 16, mipmapped: false)
textureDesc.usage = [.renderTarget, .shaderRead]
textureDesc.storageMode = .private
let texture = device.makeTexture(descriptor: textureDesc)!
let pass = MTLRenderPassDescriptor()
pass.colorAttachments[0].texture = texture
pass.colorAttachments[0].loadAction = .clear
pass.colorAttachments[0].storeAction = .store
pass.colorAttachments[0].clearColor = MTLClearColorMake(1, 0, 0, 1)
let frame = queue.makeCommandBuffer()!
frame.makeRenderCommandEncoder(descriptor: pass)!.endEncoding()
let read = frame.makeBlitCommandEncoder()!
read.copy(from: texture, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0),
          sourceSize: MTLSize(width: 16, height: 16, depth: 1), to: buffer, destinationOffset: 0,
          destinationBytesPerRow: 256, destinationBytesPerImage: 4096)
read.endEncoding()
frame.commit()
frame.waitUntilCompleted()
print("Independent Metal clear:", frame.status.rawValue, frame.error as Any, buffer.contents().load(as: UInt8.self))
let options = MTLCompileOptions()
options.languageVersion = .version2_3
var failed = false
for path in CommandLine.arguments.dropFirst() {
    print(path)
    do {
        let source = try String(contentsOfFile: path, encoding: .utf8)
        let library = try device.makeLibrary(source: source, options: options)
        print(library.functionNames.sorted())
    } catch {
        failed = true
        print(error.localizedDescription)
    }
}
if failed { exit(1) }
SWIFT
fi
if ! MTL_DEBUG_LAYER=1 blood test pkg/viewport --show-output; then
    VIEWPORT_METAL_SERIAL=1 MTL_DEBUG_LAYER=1 blood test pkg/viewport -k 'workbench draws' --show-output
    exit 1
fi
if [[ $device == none ]]; then
    echo "::warning::The runner exposes no Metal device. Native CPU tests passed; no GPU image or window was verified."
    exit 0
fi
test -s "$proof/offscreen.png"
cd "$RUNNER_TEMP"
"$RUNNER_TEMP/unzipped/Blood Blender.app/Contents/MacOS/BloodBlender" >"$proof/window.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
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
fi
