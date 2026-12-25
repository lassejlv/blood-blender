# sim.dpaint

Blender's dynamic paint: brushes leave paint, dents, weights or waves on a canvas mesh, frame by frame.

```blood
let canvas = sim.dpaint.Canvas.on_vertices(move settings, vertex_count, edges, corner_verts)
for each frame { canvas.frame_with(mesh, info, mut fields, moments) }
let dented = canvas.displaced(verts, normals)   // or canvas.colors(), canvas.values
```

| Public | What it does | Blender source |
|---|---|---|
| `Settings`, `Brush`, `Ramp` | settings with Python's names and defaults; RGB, HSV and HSL ramps | `DNA_dynamicpaint_types.h`, `colorband.cc`, `math_color.cc` |
| `Canvas.on_vertices`, `reset` | a canvas on the vertices of a mesh, and an empty one again | `dynamicpaint.cc`, "Surface" |
| `Settings.for_image`, `Canvas.on_image`, `image`, `wet_image` | a square UV canvas, including neighbours across seams, and its float RGBA images | `dynamicPaint_createUVSurface`, `dynamicPaint_outputSurfaceImage` |
| `Canvas.start_from_corners`, `start_from_texture` | initial paint from byte corner colours or a caller-supplied texture sampler | `dynamicPaint_setInitialColor` |
| `Canvas.frame_with`, `frame_all` | one frame with its sub-steps, for one brush or several | `dynamicPaint_calculateFrame`, `dynamicPaint_doStep` |
| `Shape`, `Stroke` | a brush as a mesh, a point or particles, with where it was a step ago for its speed | "Brush Painting Calls" |
| `Canvas.displaced`, `colors`, `byte` | what the modifier gives back | `dynamicPaint_Modifier_apply` |
| `Canvas.save`, `load` | the state, to continue bit for bit | |

## How close it is

`tests/oracle/dpaint.py` runs 21 set-ups in Blender 5.3.1, 6 to 16 frames each, on a bumpy grid of 196 points with a moving ball. Every frame is compared:

- **Paint** (11 cases): every colour, alpha and wetness byte is equal. Volume, distance, projection, ramps, erasing, anti-aliasing, speed, smudge, spread, shrink, drip, drying, dissolving, sub-steps. Blender stores bytes, so smaller differences would not show.
- **Weights** (2 cases): equal, tolerance zero.
- **Displace and waves** (8 cases): within 6e-8 on a canvas 2 units wide. The depth of a brush comes from Embree's rays, whose last bits differ from one processor to the next.

`tests/oracle/dpaint_image.py` bakes seven more cases on two UV islands, one flipped, for five frames each. Every channel of all 55 float EXRs is compared, including the unused pixels. Paint and wetness are exact, including initial colours from a texture and a corner attribute, spreading across a seam and five-sample anti-aliasing. Waves and displacement (depth and middle-grey modes) differ by at most 6e-8, tolerance 1e-7. All 13 ramp modes match exactly at 81 positions each.

Things Blender does that a caller should know:

- A canvas object that moves is painted where it was on the frame before, in every run I made. Blender declares no relation between the paint and the transform of the same object. Pass the earlier matrix to match it, or the current one for what you would expect.
- Going back to the first frame clears the canvas, and the first speed after that is lost if the canvas stood still in between. `reset` does the same.
- From 1000 points on, Blender drips and spreads on several threads, and dripping then depends on their order. Here it does not.

`tests/oracle/dpaint_brush.py` adds 12 six-frame runs: fixed, individual and random particle radii, particle speed, inverted proximity and negated volumes, brush and canvas projection, a force field on dripping paint, non-uniform scale and overlapping brushes. All colour and wetness bytes agree, and xyz displacement agrees to 1e-7. When projecting along the brush normal, pass that exact brush's normals: even two newly made UV spheres can have a different average direction when their normals nearly cancel.

## Timing

On a 128×128 vertex grid, 31 frames of a moving point brush with spread took 18.4 ms in Blood (`blood bench -k dpaint_spread pkg/sim`, release, one thread) and 40.0/32.1 ms in Blender (`tests/oracle/dpaint_time.py`, `-t 1`/`-t 4`). Medians of five runs on a shared Linux machine. Blood includes constructing the grid and reading final colours. Blender times `frame_set`, including evaluating the scene and writing the colour attribute, not scene creation.

## Not here

File encoding, baking jobs and texture evaluation itself. The caller supplies Blender's corner triangles and the texture sampler. `image()` and `wet_image()` return floats in rows from the lower left.
