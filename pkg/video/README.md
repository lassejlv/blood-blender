# video

Movie files and sound: `Writer` makes a movie from pictures and samples, `Reader` gives any frame of one, `read_sound` its sound. Everything goes through memory, since operators do not touch the disk.

```blood
let m = video.Writer.open(video.Spec { width, height, ffmpeg: scene.render.ffmpeg.clone() })?
m.picture(.Bytes(image))?          // once for each frame
m.samples(sound)?                  // m.sound_due(seconds) says how much
let files = m.finish()?
```

FFmpeg does the codecs. `ff/ff.c` looks for it when it is first needed, in the versions 4.4 to 9.1 (libavcodec 58 to 63), so programs build and start without it and say what to install. `BLOOD_FFMPEG` names a folder to take it from. No header of FFmpeg is used: `tools/fields.py` reads where the fields of its structs are in each version, and writes `ff/fields.h` and `fields.blood`.

## Checks

`parity.json` compares with Blender 5.3.1, which has an FFmpeg 8.1 of its own. The port uses the machine's. Settings (what x264 says it was asked for, pixel format, colors, key frames, rates) have to be equal. Pictures may differ by one step of 8 bits, or of 10 bits after conversion from YCbCr (0.004), where FFmpeg itself is the encoder. Other encoders (x264, x265, libvpx, libaom, SVT-AV1, Theora) make other bytes in every release, so there the limit is a root mean square of 0.008.

The movies in `fixtures/` are written by Blender with `tools/fixtures.py`.

`muxrate` and `packetsize` cannot count: Blender keeps the settings and never uses them.
