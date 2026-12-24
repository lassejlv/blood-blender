Timings of Glare and Convolve at 1920x1080. WIP branch only, not for merging.

The Blood side is kept as .txt so that the workspace does not load it. To run it, make a workspace
outside the repository with two members: `pixels` (a copy of pkg/pixels without fixtures and
`*_tests.blood`) and `timing` (package.txt as package.blood, glare_main.txt as main.blood), then
`blood pkg lock && blood build timing.main -o t && ./t`. The Blender side:
`~/blender/blender --background --factory-startup --python blender_glare.py`.
