# SPDX-License-Identifier: GPL-3.0-or-later
"""What Blender makes of movie files, for the checks in parity.json.

A case with "direction": "write" has settings and gets the movie Blender renders from the pictures
and the tone below: what is in the file, as ffprobe and x264 tell it, and what comes out when
Blender opens it again. One with "read" names a file and gets what Blender finds in it.
"""
import json
import os
import re
import subprocess
import wave

import aud
import bpy
import numpy

import items

FRAMES = 8
# What a scene gets when it is first set to render a video.
START = {"video_bitrate": 6000, "maxrate": 9000, "gopsize": 18, "buffersize": 1792, "ffmpeg_prores_profile": "422_PROXY",
         "use_max_b_frames": False, "max_b_frames": 0, "use_autosplit": False, "use_lossless_output": False, "minrate": 0,
         "audio_bitrate": 192, "audio_volume": 1.0, "audio_mixrate": 48000, "audio_channels": "STEREO", "ffmpeg_preset": "GOOD",
         "constant_rate_factor": "MEDIUM", "custom_constant_rate_factor": 23}


def picture(w, h, frame, alpha):
    """The same as `picture` in checks.blood: a disc that wanders over a ramp. Lowest row first."""
    x, y = numpy.meshgrid(numpy.arange(w), numpy.arange(h))
    a = numpy.empty((h, w, 4), numpy.uint8)
    cx, cy, r = w * (2 + frame) // 12, h * 2 // 5, h // 4
    on = (x - cx) ** 2 + (y - cy) ** 2 < r * r
    a[..., 0] = numpy.where(on, 235, x * 255 // w)
    a[..., 1] = numpy.where(on, 120, y * 255 // h)
    a[..., 2] = numpy.where(on, 40, 90)
    a[..., 3] = numpy.where(on, 255, 128) if alpha else 255
    return a


def tone(rate, channels):
    t = numpy.arange(rate) / rate
    return numpy.stack([numpy.sin(2 * numpy.pi * 440 * (c + 1) * t) * 0.4 for c in range(channels)], 1).astype(numpy.float32)


def write_wav(path, rate, channels):
    data = (tone(rate, channels) * 32767).astype("<i2")
    with wave.open(path, "wb") as f:
        f.setnchannels(channels)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(data.tobytes())


def save_png(path, a):
    im = bpy.data.images.new("picture", a.shape[1], a.shape[0], alpha=True)
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set((a.astype(numpy.float32) / 255).ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def empty_scene(w, h):
    scene = bpy.context.scene
    if scene.sequence_editor:
        scene.sequence_editor_clear()
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.view_settings.view_transform = "Standard"
    scene.render.dither_intensity = 0
    scene.render.use_sequencer = True
    return scene, scene.sequence_editor_create()


def render_movie(case, w):
    width, height = case.get("size", [128, 96])
    scene, editor = empty_scene(width, height)
    r = scene.render
    r.fps, r.fps_base = case.get("fps", 24), case.get("fps_base", 1.0)
    scene.frame_start, scene.frame_end = 1, case.get("frames", FRAMES)
    alpha = case.get("color_mode") == "RGBA"
    r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format = case["container"]
    r.ffmpeg.codec = case["codec"]
    r.ffmpeg.audio_codec = case.get("audio", "NONE")
    for name, value in dict(START, **case.get("props", {})).items():
        setattr(r.ffmpeg, name, value)
    r.image_settings.color_mode = case.get("color_mode", "RGB")
    r.image_settings.color_depth = case.get("color_depth", "8")
    folder = os.path.join(w.folder, "%s %s" % (case.get("folder", "movie"), w.case))
    os.makedirs(folder)
    strip = None
    for i in range(scene.frame_end):
        path = os.path.join(folder, "%04d.png" % i)
        save_png(path, picture(width, height, i, alpha))
        if strip is None:
            strip = editor.strips.new_image("pictures", path, 1, 1)
        else:
            strip.elements.append(os.path.basename(path))
    strip.frame_final_duration = scene.frame_end
    strip.alpha_mode = "STRAIGHT"
    strip.blend_type = "REPLACE"
    if case.get("audio", "NONE") != "NONE":
        path = os.path.join(folder, "tone.wav")
        write_wav(path, r.ffmpeg.audio_mixrate, 2)
        editor.strips.new_sound("tone", path, 2, 1)
    r.filepath = os.path.join(folder, case.get("name", "clip"))
    before = set(os.listdir(folder))
    bpy.ops.render.render(animation=True)
    made = sorted(set(os.listdir(folder)) - before)
    if len(made) != 1:
        raise RuntimeError("Blender made %s" % made)
    return os.path.join(folder, made[0])


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-show_packets", "-of", "json", path], capture_output=True, text=True, check=True)
    found = json.loads(out.stdout)
    lines = ["container " + found["format"]["format_name"]]
    for s in found["streams"]:
        if s["codec_type"] == "video":
            keys = "".join("K" if p["flags"].startswith("K") else "." for p in found["packets"] if p["stream_index"] == s["index"])
            lines += ["video %s %s %dx%d" % (s["codec_name"], s["pix_fmt"], s["width"], s["height"]),
                      "rate %s, aspect %s" % (s["r_frame_rate"], s.get("sample_aspect_ratio", "1:1")),
                      "colors %s %s %s %s" % tuple(s.get(k, "unknown") for k in ("color_primaries", "color_transfer", "color_space", "color_range")),
                      "frames " + keys]
            # Only MP4 and QuickTime name codecs this way.
            if lines[0].startswith("container mov"):
                lines.insert(-1, "tag " + s["codec_tag"])
            if s["codec_name"] in ("mpeg2video", "mpeg4"):
                # FFmpeg's own encoders give the same bytes in all its versions.
                lines.append("sizes " + " ".join(p["size"] for p in found["packets"] if p["stream_index"] == s["index"]))
        elif s["codec_type"] == "audio":
            lines += ["sound %s %s %s %d channels" % (s["codec_name"], s["sample_fmt"], s["sample_rate"], s["channels"])]
            if s["codec_name"] in ("ac3", "mp2", "mp3"):
                lines.append("bits " + s["bit_rate"])
    with open(path, "rb") as f:
        options = re.search(rb"x264 - core .*?options: ([^\0]*)\0", f.read(), re.S)
    if options:
        # How many threads it takes is up to the machine.
        lines += [x for x in options.group(1).decode().split(" ") if "threads" not in x]
    return lines


def look(path, w, frames, has_sound=True):
    """The movie as Blender opens it: a sequencer that shows nothing else."""
    scene, editor = empty_scene(64, 48)
    strip = editor.strips.new_movie("movie", path, 1, 1)
    e = strip.elements[0]
    scene.render.resolution_x, scene.render.resolution_y = e.orig_width, e.orig_height
    strip.blend_type = "REPLACE"
    out = {"movie": items.text(["%d frames of %dx%d at %.4f" % (strip.frame_duration, e.orig_width, e.orig_height, strip.fps)])}
    settings = scene.render.image_settings
    settings.media_type = "IMAGE"
    found = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    deep = re.search(r"1[026](le|be)", found)
    settings.file_format, settings.color_mode, settings.color_depth = ("OPEN_EXR", "RGBA", "32") if deep else ("PNG", "RGBA", "8")
    strip.alpha_mode = "PREMUL" if deep else "STRAIGHT"
    if deep:
        # Floats go through as they are: the file's own numbers.
        strip.colorspace_settings.name = "Non-Color"
    for i in frames:
        scene.frame_set(1 + i)
        scene.render.filepath = os.path.join(w.folder, "%s look.%s" % (w.case, "exr" if deep else "png"))
        bpy.ops.render.render(write_still=True)
        out["frame %d" % i] = items.image_file(scene.render.filepath, w)
    if has_sound:
        try:
            sound = aud.Sound(path)
            rate, channels = sound.specs
        except aud.error:
            return out
        data = sound.data()
        # The start says how long the encoder takes to get going; the length differs with it.
        out["sound"] = items.text(["%d channels at %d" % (channels, rate)])
        out["samples"] = items.values(data[2048:2048 + 4096].ravel(), w, channels)
    return out


def movie(case, w):
    if case["direction"] == "read":
        return {"out": look(case["file"], w, case.get("look", [5, 0, 3, 4])), "changed": True}
    path = render_movie(case, w)
    out = {"file": items.text([os.path.basename(path)] + probe(path))}
    out.update(look(path, w, case.get("look", [5, 0]), "audio" in case))
    changed = True
    if "plain" in case:
        # The same movie without the setting: when it is no different, the setting does nothing.
        other = render_movie(dict(case, props=case["plain"], folder="plain"), w)
        with open(path, "rb") as a, open(other, "rb") as b:
            changed = os.path.basename(path) != os.path.basename(other) or a.read() != b.read()
    return {"out": out, "changed": changed}
