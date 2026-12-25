# Checks of image files

Answers the parity checks of the unit `image-formats`: what Blender 5.3.1 writes for `chart.json` in each format, setting, view transform, display and look, and what it reads from the files in `files/`.

```sh
tools/parity/parity --from pkg/image_check
```

`oracle.py` is Blender's side, `main.blood` the port's. `files.py` makes `files/` again.

Most files are compared byte for byte. DPX and Cineon files are compared without the path and the time in their headers, and TIFF files as their tags and then their strips, because libtiff puts the parts in another order. EXR and WebP files are compared by their pixels.

Not here yet: AVIF and JPEG 2000 with its five settings, layered EXR files with `use_exr_interleave`, `use_preview`, and `views_format`. WebP files are always written without loss, also below a quality of 100, where Blender writes smaller ones that lose detail.
