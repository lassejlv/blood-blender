# curve_fit

Fits Bezier curves to a drawn line: `extern/curve_fit_nd` of Blender 5.3.1, for up to four numbers a point (a place, and a radius or pressure).

- `fit_split` cuts the line where the error is largest until every piece fits. `curve_fit_cubic_to_points_fl`
- `fit_refit` starts with a knot at every point and takes knots away while the error allows it. `curve_fit_cubic_to_points_refit_fl`
- `find_corners` finds the sharp turns of a line, for `fit_split`. `curve_fit_corners_detect_fl`

The sums run in the order of the C code, because the choice of a knot can hang on the last bit. `pkg/hair` compares the results with Blender through `curves.draw`.
