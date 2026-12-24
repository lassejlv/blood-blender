# SPDX-License-Identifier: GPL-3.0-or-later
"""A small colour configuration and tables made here, so that the tests have something to check where
Blender's own files are missing. It uses every kind of transform and table file the package reads,
those that Blender's configuration leaves out too, and works in ACEScg.

    python3 colour_small.py        # writes fixtures/colour/small/
    export BLENDER_COLORMANAGEMENT=$PWD/../fixtures/colour/small OCIO=$PWD/../fixtures/colour/small/config.ocio
    ~/blender/blender --background --factory-startup --python-exit-code 1 --python colour.py
    ~/blender/blender --background --factory-startup --python-exit-code 1 --python colour_png.py"""
import math
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "colour", "small")


def write(name, lines):
    path = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def curve(x):
    return x ** 0.8 / (x ** 0.8 + 0.35 * (1 - x))


def film(r, g, b):
    """A tone curve with some mixing of the channels, and a black and white that are not quite 0 and 1."""
    m = 0.3 * r + 0.55 * g + 0.15 * b
    return [0.01 + 0.97 * curve(0.85 * c + 0.15 * m) for c in (r, g, b)]


def cube(n, f):
    rows = []
    for b in range(n):
        for g in range(n):
            for r in range(n):
                rows.append(" ".join("%.7f" % v for v in f(r / (n - 1), g / (n - 1), b / (n - 1))))
    return rows


def tables():
    write("luts/film.cube", ['TITLE "film"', "# made by colour_small.py", "LUT_3D_SIZE 7", ""] + cube(7, film))
    write("luts/mix.cube", ["LUT_3D_SIZE 4", "DOMAIN_MIN -0.1 0 0", "DOMAIN_MAX 1.1 1.2 2"]
          + cube(4, lambda r, g, b: (r * 0.9 + g * 0.1, g ** 1.3, 0.2 * r + 0.8 * b)))
    write("luts/shaper.cube", ["LUT_1D_SIZE 33", "DOMAIN_MIN 0 0 0", "DOMAIN_MAX 1 1 1"]
          + ["%.7f %.7f %.7f" % (curve(i / 32), (i / 32) ** 1.5, 2.5 * (i / 32) ** 2 - 0.25) for i in range(33)])
    write("luts/contrast.spi1d", ["Version 1", "From -0.125 1.5", "Length 65", "Components 1", "{"]
          + ["    %.13E" % (0.5 + 0.5 * math.tanh(3 * (i / 64 - 0.5))) for i in range(65)] + ["}"])
    write("luts/falling.spi1d", ["Version 1", "From 0.0 1.0", "Length 17", "Components 3", "{"]
          + [" %.6f %.6f %.6f" % (1 - i / 16, min(1, max(0, 1.2 * i / 16 - 0.1)), (i / 16) ** 2) for i in range(17)] + ["}"])
    write("luts/white.spimtx", ["0.95 -0.026 0.024 0", "-0.038 1.029 0.009 655.35", "0.0026 -0.003 1.089 0"])


def space(name, body, display=False, extra=()):
    out = ["  - !<ColorSpace>", "    name: " + name, "    isdata: false"] + ["    " + e for e in extra]
    if body:
        key = "from_display_reference" if display else "from_scene_reference"
        out.append("    %s: !<GroupTransform>" % key)
        out.append("      children:")
        out += ["        - " + b for b in body]
    return out + [""]


ZONES = ("blacks: {rgb: [1.1, 0.9, 1.3], master: 0.8, start: %g, width: %g}, shadows: {rgb: [0.7, 1.2, 1], master: 1.3, start: %g, pivot: %g}, "
         "midtones: {rgb: [1.2, 0.8, 1.1], master: 1.15, center: %g, width: %g}, highlights: {rgb: [1.3, 0.8, 0.9], master: 0.85, start: %g, pivot: %g}, "
         "whites: {rgb: [0.8, 1.3, 1], master: 1.2, start: %g, width: %g}, s_contrast: %g")
RGBM = "{rgb: [%g, %g, %g], master: %g}"


def config():
    c = ["# Made by oracle/colour_small.py for the tests of pkg/pixels/colour.", "ocio_profile_version: 2.3", "",
         'search_path: "luts:more"', "strictparsing: true", "luma: [0.27, 0.67, 0.06]", "description: >", "  A small", "  configuration", "",
         "roles:", "  aces_interchange: AP0", "  cie_xyz_d65_interchange: XYZ", "  scene_linear: Work", "  rendering: Work",
         "  default_byte: sRGB", "  default_float: Work", "  default_sequencer: sRGB", "  color_picking: sRGB", "  texture_paint: Work",
         "  data: Data", "  default: Work", "", "displays:", "  sRGB:",
         "    - !<View> {name: Film, view_transform: Film, display_colorspace: sRGB}",
         "    - !<View> {name: Standard, view_transform: Standard, display_colorspace: sRGB}",
         "    - !<View> {name: Graded, view_transform: Standard, display_colorspace: sRGB, looks: \"+Warm, -Curve\"}",
         "    - !<View> {name: Log, colorspace: Film Log}", "    - !<View> {name: Raw, colorspace: Data}",
         "    - !<View> {name: Hidden, colorspace: Data}", "  Wide HDR:",
         "    - !<View> {name: Standard, view_transform: Standard, display_colorspace: Wide PQ}",
         "    - !<View> {name: Film, view_transform: Film, display_colorspace: Wide PQ}",
         "  Other:", "    - !<View> {name: Standard, view_transform: Standard, display_colorspace: sRGB}",
         "active_displays: [sRGB, Wide HDR]", "active_views: [Standard, Film, Graded, Log, Raw]",
         "inactive_colorspaces: [Hidden Space]", "", "default_view_transform: Standard", "", "view_transforms:", "  - !<ViewTransform>",
         "    name: Film", "    from_scene_reference: !<GroupTransform>", "      children:",
         "        - !<ColorSpaceTransform> {src: AP0, dst: Film Log}",
         "        - !<FileTransform> {src: film.cube, interpolation: tetrahedral}",
         "        - !<ColorSpaceTransform> {src: sRGB, dst: XYZ}", "  - !<ViewTransform>", "    name: Standard",
         "    from_scene_reference: !<BuiltinTransform> {style: UTILITY - ACES-AP0_to_CIE-XYZ-D65_BFD}", "", "display_colorspaces:"]
    c += space("XYZ", [], True, ["aliases: [lin_ciexyzd65_scene]"])
    c += space("sRGB", ["!<BuiltinTransform> {style: DISPLAY - CIE-XYZ-D65_to_sRGB}"], True,
               ["aliases: [srgb_rec709_display, \"sRGB: texture\"]", "encoding: sdr-video"])
    c += space("Wide PQ", ["!<BuiltinTransform> {style: DISPLAY - CIE-XYZ-D65_to_REC.2100-PQ}"], True,
               ["aliases: [pq_rec2020_display]", "encoding: hdr-video"])
    c += ["colorspaces:"]
    c += space("AP0", [], extra=["aliases: [lin_ap0_scene]"])
    c += ["  - !<ColorSpace>", "    name: Work", "    to_scene_reference: !<BuiltinTransform> {style: ACEScg_to_ACES2065-1}", ""]
    c += ["  - !<ColorSpace>", "    name: Data", "    isdata: true", ""]
    c += space("Film Log", ["!<ColorSpaceTransform> {src: AP0, dst: Work}", "!<AllocationTransform> {allocation: lg2, vars: [-8, 6, 0.001]}"])
    c += space("Hidden Space", ["!<MatrixTransform> {matrix: [0.8, 0.1, 0.1, 0, 0, 1, 0, 0, 0.1, 0, 0.9, 0, 0, 0, 0, 1], offset: [0.1, 0, -0.1, 0]}"])
    mixed = {
        "Trilinear": ["!<FileTransform> {src: mix.cube, interpolation: linear}"],
        "Tetrahedral": ["!<FileTransform> {src: mix.cube, interpolation: best}", "!<FileTransform> {src: film.cube, interpolation: tetrahedral}"],
        "Shaper": ["!<FileTransform> {src: shaper.cube, interpolation: linear}"],
        "Two Curves": ["!<FileTransform> {src: contrast.spi1d}", "!<FileTransform> {src: falling.spi1d, interpolation: linear}"],
        "Curve And Back": ["!<FileTransform> {src: contrast.spi1d}", "!<FileTransform> {src: contrast.spi1d, direction: inverse}"],
        "Back And Curve": ["!<FileTransform> {src: shaper.cube, direction: inverse}", "!<FileTransform> {src: shaper.cube}"],
        "Two Curves Back": ["!<FileTransform> {src: falling.spi1d, direction: inverse}", "!<FileTransform> {src: contrast.spi1d, direction: inverse}"],
        "Matrix File": ["!<FileTransform> {src: white.spimtx}"],
        "Logarithms": ["!<LogAffineTransform> {base: 10, log_side_slope: [0.3, 0.25, 0.2], log_side_offset: 0.4, lin_side_slope: 5, lin_side_offset: [0.05, 0.06, 0.07]}"],
        "Camera": ["!<LogCameraTransform> {base: 10, log_side_slope: 0.25, log_side_offset: 0.4, lin_side_slope: 5.3, lin_side_offset: 0.052, lin_side_break: 0.011, linear_slope: 6.6}"],
        "Powers": ["!<ExponentTransform> {value: [2.2, 2, 1.8, 1], style: mirror}", "!<ExponentTransform> {value: 1.1, style: mirror, direction: inverse}"],
        "Toe": ["!<ExponentWithLinearTransform> {gamma: [2.4, 2.2, 2, 1], offset: [0.055, 0.099, 0.16, 0], style: mirror, direction: inverse}"],
        "Clamped": ["!<RangeTransform> {min_in_value: 0, max_in_value: 1, min_out_value: 0.0625, max_out_value: 0.92}",
                    "!<RangeTransform> {min_in_value: 0.1, min_out_value: 0.1}"],
        "Not Clamped": ["!<RangeTransform> {min_in_value: 0, max_in_value: 1, min_out_value: 0.0625, max_out_value: 0.92, style: noClamp}"],
        "Decision List": ["!<CDLTransform> {slope: [1.1, 0.9, 1], offset: [0.02, -0.03, 0], power: [1.2, 0.8, 1.1], sat: 0.7, style: asc}"],
        "Decision List Open": ["!<CDLTransform> {slope: [1.1, 0.9, 1], offset: [0.02, -0.03, 0], power: [1.2, 0.8, 1.1], sat: 1.3}"],
        "Decision List Simple": ["!<CDLTransform> {slope: [1.1, 0.9, 1], offset: [0.02, -0.03, 0], sat: 1.3, style: asc}"],
        "Primary Log": ["!<GradingPrimaryTransform> {style: log, brightness: %s, contrast: %s, gamma: %s, saturation: 1.2, pivot: {contrast: 0.1, black: 0.02, white: 0.95}, clamp: {black: -0.1, white: 1.4}}"
                        % (RGBM % (3, -4, 10, 2), RGBM % (1.2, 0.8, 1, 1.1), RGBM % (0.8, 1.3, 1, 1.1))],
        "Primary Linear": ["!<GradingPrimaryTransform> {style: linear, offset: %s, exposure: %s, contrast: %s, saturation: 0.8, pivot: {contrast: -0.3}, clamp: {white: 20}}"
                           % (RGBM % (0.01, -0.02, 0, 0.03), RGBM % (0.5, -0.3, 0, 0.2), RGBM % (1.2, 0.8, 1, 1.1))],
        "Primary Video": ["!<GradingPrimaryTransform> {style: video, offset: %s, lift: %s, gain: %s, gamma: %s, saturation: 1.1}"
                          % (RGBM % (0.01, -0.02, 0, 0.03), RGBM % (0.05, -0.03, 0, 0.02), RGBM % (1.3, 0.9, 1, 1.05), RGBM % (0.8, 1.3, 1, 1.1))],
        "Tone Log": ["!<GradingToneTransform> {style: log, " + ZONES % (0.4, 0.4, 0.5, 0, 0.4, 0.6, 0.3, 1, 0.4, 0.5, 1.4) + "}"],
        "Tone Linear": ["!<GradingToneTransform> {style: linear, " + ZONES % (0, 4, 2, -7, 0, 8, -2, 9, 0, 8, 0.7) + "}"],
        "Tone Video": ["!<GradingToneTransform> {style: video, " + ZONES % (0.4, 0.4, 0.6, 0, 0.4, 0.7, 0.2, 1, 0.5, 0.5, 1.2) + "}"],
        "Nested": ["!<GroupTransform> {children: [!<ColorSpaceTransform> {src: AP0, dst: Film Log}, !<LogTransform> {base: 10, direction: inverse}], direction: inverse}"],
        "Look Inside": ["!<LookTransform> {src: AP0, dst: Film Log, looks: \"Warm, -Curve\"}"],
        "Look Inside Back": ["!<LookTransform> {src: Film Log, dst: AP0, looks: Warm, direction: inverse}"],
        "View Inside": ["!<DisplayViewTransform> {src: AP0, display: sRGB, view: Graded}"],
        "ACES": ["!<BuiltinTransform> {style: ACES-OUTPUT - ACES2065-1_to_CIE-XYZ-D65 - SDR-VIDEO_1.0}",
                 "!<BuiltinTransform> {style: DISPLAY - CIE-XYZ-D65_to_G2.6-P3-DCI-BFD}"],
    }
    for name, body in mixed.items():
        c += space(name, body)
    c += ["looks:", "  - !<Look>", "    name: Warm", "    process_space: Work",
          "    transform: !<CDLTransform> {slope: [1.1, 1, 0.85], power: [1.05, 1, 1]}", "  - !<Look>", "    name: Curve",
          "    process_space: Film Log", "    transform: !<FileTransform> {src: contrast.spi1d}",
          "    inverse_transform: !<ExponentTransform> {value: 1.1}", "  - !<Look>", "    name: Film - Soft", "    process_space: Film Log",
          "    transform: !<GradingPrimaryTransform>", "      style: log", "      contrast: {rgb: [0.9, 0.9, 0.9], master: 1}",
          "      saturation: 1.1", "      pivot: {contrast: -0.2}"]
    write("config.ocio", c)


if __name__ == "__main__":
    tables()
    config()
