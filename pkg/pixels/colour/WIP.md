# Paused, not finished

Delete this file once it is used up.

## Works

Against Blender's shipped files, every value or byte the same: 64 colour spaces to and from scene linear, 302 display, view and look combinations, 44 inverse views (6 more, False Color, are refused by OpenColorIO too), and 362 PNG files saved by Blender (all views and looks, exposure, gamma, white balance, curves, dithering, float and byte input).

## The gate is red

- In unoptimized builds five tests hit the 30 s limit: "to scene linear, part 1" and "display and view undone, parts 1, 5, 6, 7". Before the split they had all passed with `--release`, or unoptimized with fewer tests at once. The cause is `fast_inverse_3d`: unoptimized, one 57^3 table takes 0.5 s to parse, 1.6 s for the tree and 15 s for 48^3 calls of `invert_colour`.
- Ways out: a cheaper `invert_cell` (it copies small arrays), or `@timeout(ms: ..)` on those tests, which Blood's own std tests use (not tried here).
- The tests were split and made to load tables on demand after the last lint run, which had one warning (conditional_assert, the reason for the PNG part of that change). Lint has not run since.

## Written, never run

- `oracle/colour_small.py` and `fixtures/colour/small/`: a small configuration of our own for CI, and the `is_small` branches in `oracle/colour.py` and `colour_png.py`. No expected values made yet, and no test reads it. It is the first check of LogAffine, Range, linear and video grading, most tone zones, 1D .cube, table domains and the other builtins.

## Not tested

`Target.Window`, `working_space` other than through white balance, `convert`, `convert_bytes`, `linear_from_bytes`, `bytes_from_linear`, `inverse_display_processor`, `whitepoint_settings`, the `single` pixel path, damaged table files.

## Not started

The compositor nodes Convert Colorspace and Convert to Display, and the 1920x1080 timing against PyOpenColorIO.
