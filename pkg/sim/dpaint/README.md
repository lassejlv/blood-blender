# sim.dpaint

Blender's dynamic paint: brushes leave paint, dents, weights or waves on a canvas mesh, frame by frame.

```blood
let canvas = sim.dpaint.Canvas.on_vertices(move settings, vertex_count, edges, corner_verts)
for each frame { canvas.frame_with(mesh, info, mut fields, moments) }
let dented = canvas.displaced(verts, normals)   // or canvas.colors(), canvas.values
```

| Public | What it does | Blender source |
|---|---|---|
| `Settings`, `Brush`, `Ramp` | settings with Python's names and defaults; colour ramps in RGB mode | `DNA_dynamicpaint_types.h`, `colorband.cc` |
| `Canvas.on_vertices`, `reset` | a canvas on the vertices of a mesh, and an empty one again | `dynamicpaint.cc`, "Surface" |
| `Canvas.frame_with`, `frame_all` | one frame with its sub-steps, for one brush or several | `dynamicPaint_calculateFrame`, `dynamicPaint_doStep` |
| `Shape`, `Stroke` | a brush as a mesh, a point or particles, with where it was a step ago for its speed | "Brush Painting Calls" |
| `Canvas.displaced`, `colors`, `byte` | what the modifier gives back | `dynamicPaint_Modifier_apply` |
| `Canvas.save`, `load` | the state, to continue bit for bit | |

## How close it is

`tests/oracle/dpaint.py` runs 21 set-ups in Blender 5.3.1, 6 to 16 frames each, on a bumpy grid of 196 points with a moving ball. Every frame is compared:

- **Paint** (11 cases): every colour, alpha and wetness byte is equal. Volume, distance, projection, ramps, erasing, anti-aliasing, speed, smudge, spread, shrink, drip, drying, dissolving, sub-steps. Blender stores bytes, so smaller differences would not show.
- **Weights** (2 cases): equal, tolerance zero.
- **Displace and waves** (8 cases): within 6e-8 on a canvas 2 units wide. The depth of a brush comes from Embree's rays, whose last bits differ from one processor to the next.

Things Blender does that a caller should know:

- A canvas object that moves is painted where it was on the frame before, in every run I made. Blender declares no relation between the paint and the transform of the same object. Pass the earlier matrix to match it, or the current one for what you would expect.
- Going back to the first frame clears the canvas, and the first speed after that is lost if the canvas stood still in between. `reset` does the same.
- From 1000 points on, Blender drips and spreads on several threads, and dripping then depends on their order. Here it does not.

## Not compared yet

Particle brushes, `use_particle_radius`, inverse and negated volumes, the brush and canvas projection directions, a ramp's blend modes other than linear, force fields on dripping paint, a scaled canvas, several brushes at once.

## Not here

Image sequences in UV space, initial colours from a texture or a colour attribute, ramps in HSV and HSL mode.
