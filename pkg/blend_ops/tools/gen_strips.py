# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes strip_fields.blood: where each setting of the video sequencer is stored in a .blend file.

    ~/blender/blender -b --factory-startup -P pkg/blend_ops/tools/gen_strips.py -- ~/blender-src
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_fields as g

for name, body in re.findall(r"^pub struct (\w+) \{\n(.*?)^\}", open(g.TOP + "/pkg/sequencer/kinds.blood").read(), flags=re.S | re.M):
    g.FIELDS[name] = re.findall(r"^    (?:pub )?(\w+): ([^=]+?)(?: = .*)?,$", body, flags=re.M)

STRIPS = "MovieStrip ImageStrip SoundStrip SceneStrip MovieClipStrip MetaStrip EffectStrip Strip"
g.NOT_FIELDS = re.compile(r"^(Vec<|Strip(Transform|Crop|Proxy|ColorBalance)$|SequencerToolSettings$|CurveMapping$|TextBox|CornerRound)")
# These are other strips, lists, or places that are read by hand.
g.SKIP |= {("Strip", n) for n in ("name", "type", "parent", "input_1", "input_2", "view_layer", "directory", "colorspace", "content_duration", "right_handle_offset", "effect_start", "effect_end", "media_playback_rate", "content_start",
                                  "left_handle_offset", "content_trim_start", "content_trim_end", "select_left_handle", "effect_fader", "channel", "blend_alpha", "sound", "scene", "use_proxy")}
g.SKIP |= {("SequenceEditor", "active_strip"), ("StripModifier", "type"), ("StripModifier", "input_mask_strip"), ("TextStrip", "text"), ("TextStrip", "font"), ("StripProxy", "directory"), ("StripProxy", "filepath")}
TYPES = [("Strip", STRIPS, "Strip"), ("SequenceEditor", "SequenceEditor", "Editing"), ("SequenceTimelineChannel", "SequenceTimelineChannel", "SeqTimelineChannel"),
         ("StripTransform", "StripTransform", "StripTransform"), ("StripCrop", "StripCrop", "StripCrop"), ("StripProxy", "StripProxy", "StripProxy"), ("StripElement", "StripElement", "StripElem"),
         ("RetimingKey", "RetimingKey", "SeqRetimingKey"), ("StripModifier", "StripModifier", "StripModifierData"),
         ("WipeStrip", "WipeStrip", "WipeVars"), ("GlowStrip", "GlowStrip", "GlowVars"), ("SpeedControlStrip", "SpeedControlStrip", "SpeedControlVars"), ("GaussianBlurStrip", "GaussianBlurStrip", "GaussianBlurVars"),
         ("ColorMixStrip", "ColorMixStrip", "ColorMixVars"), ("TextStrip", "TextStrip", "TextVars"), ("ColorStrip", "ColorStrip", "SolidColorVars"), ("MulticamStrip", "MulticamStrip", "Strip"),
         ("BrightContrastModifier", "BrightContrastModifier", "BrightContrastModifierData"), ("ColorBalanceModifier", "ColorBalanceModifier", "ColorBalanceModifierData"), ("StripColorBalance", "StripColorBalanceData StripColorBalance", "StripColorBalance"),
         ("WhiteBalanceModifier", "WhiteBalanceModifier", "WhiteBalanceModifierData"), ("TonemapModifier", "SequencerTonemapModifierData TonemapModifier", "SequencerTonemapModifierData"),
         ("EchoModifier", "EchoModifier", "EchoModifierData"), ("PitchModifier", "PitchModifier", "PitchModifierData"), ("CurveMapping", "CurveMapping", "CurveMapping")]
g.tables.clear()
g.missing.clear()
for core, rna, dna in TYPES:
    rna = " ".join(r for r in rna.split() if hasattr(g.bpy.types, r))
    g.table(core, rna, "S_" + re.sub(r"(?<!^)(?=[A-Z])", "_", core).upper(), g.FIELDS[core], dna)
# What gen_fields does not find: the field, where it lies, how.
C = g.CONST
flag = lambda name: ".Set(%d)" % C[name]
choice = lambda **k: '.Choice(0, "%s")' % " ".join("%s=%d" % i for i in k.items())
MORE = {
    "S_STRIP": [("alpha_mode", "alpha_mode", choice(STRAIGHT=0, PREMUL=1)), ("use_deinterlace", "flag", flag("SEQ_DEINTERLACE")), ("use_flip_x", "flag", flag("SEQ_FLIPX")), ("use_flip_y", "flag", flag("SEQ_FLIPY")),
                ("use_float", "flag", flag("SEQ_MAKE_FLOAT")), ("use_reverse_frames", "flag", flag("SEQ_REVERSE_FRAMES")), ("color_multiply", "mul", ".Number"), ("multiply_alpha", "flag", flag("SEQ_MULTIPLY_ALPHA")),
                ("color_saturation", "sat", ".Number"), ("strobe", "strobe", ".Number"), ("use_auto_playback_rate", "flag", flag("SEQ_AUTO_PLAYBACK_RATE")), ("use_scene_strips", "flag", flag("SEQ_SCENE_STRIPS")),
                ("volume", "volume", ".Number"), ("content_duration", "len", ".Number"), ("right_handle_offset", "endofs", ".Number"), ("left_handle_offset", "startofs", ".Number"), ("content_start", "start", ".Number"),
                ("content_trim_start", "anim_startofs", ".Number"), ("content_trim_end", "anim_endofs", ".Number"), ("effect_start", "startdisp", ".Number"), ("effect_end", "enddisp", ".Number"),
                ("media_playback_rate", "media_playback_rate", ".Number"), ("select_left_handle", "flag", flag("SEQ_LEFTSEL")), ("effect_fader", "effect_fader", ".Number"), ("channel", "channel", ".Number"),
                ("sound", "sound", ".Pointer"), ("scene", "scene", ".Pointer"), ("mask", "mask", ".Pointer"), ("use_proxy", "flag", flag("SEQ_USE_PROXY"))],
    "S_SEQUENCE_TIMELINE_CHANNEL": [("number", "index", ".Number")],
    "S_RETIMING_KEY": [("strip_frame_index", "strip_frame_index", ".Number"), ("retiming_factor", "retiming_factor", ".Number"), ("is_transition_in", "flag", flag("SEQ_SPEED_TRANSITION_IN")),
                       ("is_transition_out", "flag", flag("SEQ_SPEED_TRANSITION_OUT")), ("is_freeze_in", "flag", flag("SEQ_FREEZE_FRAME_IN")), ("is_freeze_out", "flag", flag("SEQ_FREEZE_FRAME_OUT")),
                       ("select", "flag", flag("SEQ_KEY_SELECTED")), ("original_strip_frame_index", "original_strip_frame_index", ".Number"), ("original_retiming_factor", "original_retiming_factor", ".Number")],
    "S_WIPE_STRIP": [("direction", "forward", choice(OUT=0, IN=1)), ("blur_width", "edgeWidth", ".Number"), ("angle", "angle", ".Number"), ("transition_type", "wipetype", choice(SINGLE=0, DOUBLE=1, IRIS=2, CLOCK=3))],
    "S_GLOW_STRIP": [("threshold", "fMini", ".Number"), ("clamp", "fClamp", ".Number"), ("boost_factor", "fBoost", ".Number"), ("blur_radius", "dDist", ".Number"), ("quality", "dQuality", ".Number"), ("use_only_boost", "bNoComp", ".Truth")],
    "S_COLOR_MIX_STRIP": [("factor", "factor", ".Number")],
    "S_TEXT_STRIP": [("font_size", "text_size", ".Number"), ("space_line", "space_line", ".Number"), ("abs_space_line", "abs_space_line", ".Number"), ("use_absolute_line_spacing", "flag", flag("SEQ_TEXT_USE_ABSOLUTE_LINE_SPACING")),
                     ("color", "color", ".Number"), ("shadow_color", "shadow_color", ".Number"), ("shadow_angle", "shadow_angle", ".Number"), ("shadow_offset", "shadow_offset", ".Number"), ("shadow_blur", "shadow_blur", ".Number"),
                     ("outline_color", "outline_color", ".Number"), ("outline_width", "outline_width", ".Number"), ("box_color", "box_color", ".Number"), ("location", "loc", ".Number"), ("wrap_width", "wrap_width", ".Number"),
                     ("box_margin", "box_margin", ".Number"), ("box_roundness", "box_roundness", ".Number"), ("alignment_x", "align", choice(LEFT=0, CENTER=1, RIGHT=2)), ("anchor_x", "anchor_x", choice(LEFT=0, CENTER=1, RIGHT=2)),
                     ("anchor_y", "anchor_y", choice(TOP=0, CENTER=1, BOTTOM=2)), ("use_shadow", "flag", flag("SEQ_TEXT_SHADOW")), ("use_outline", "flag", flag("SEQ_TEXT_OUTLINE")), ("use_box", "flag", flag("SEQ_TEXT_BOX")),
                     ("use_bold", "flag", flag("SEQ_TEXT_BOLD")), ("use_italic", "flag", flag("SEQ_TEXT_ITALIC"))],
    "S_SOUND": [("filepath", "filepath", ".Text"), ("use_memory_cache", "flags", flag("SOUND_FLAGS_CACHING")), ("use_mono", "flags", flag("SOUND_FLAGS_MONO")), ("samplerate", "samplerate", ".Number"),
                ("channels", "audio_channels", choice(INVALID=0, MONO=1, STEREO=2, STEREO_LFE=3, CHANNELS_4=4, CHANNELS_5=5, SURROUND_51=6, SURROUND_61=7, SURROUND_71=8)), ("stream_index", "stream_index", ".Number"), ("offset_time", "offset_time", ".Number")],
}
g.tables.append("priv const S_SOUND: [Field; 0] = [\n\n]\n")
for i, t in enumerate(g.tables):
    name = re.match(r"priv const (\w+)", t).group(1)
    lines = [l for l in t.split("\n")[1:-2] if l] + ['    Field { id: "%s", at: "%s", how: %s },' % x for x in MORE.pop(name, [])]
    g.tables[i] = "priv const %s: [Field; %d] = [\n%s\n]\n" % (name, len(lines), "\n".join(lines))
assert not MORE, MORE.keys()
g.missing = [m for m in g.missing if m.split(".")[0] not in ("Strip", "RetimingKey", "WipeStrip", "GlowStrip", "TextStrip", "ColorMixStrip", "SequenceTimelineChannel")]
kinds = " ".join("%s=%d" % (i.identifier, i.value) for i in g.bpy.types.Strip.bl_rna.properties["type"].enum_items)
mods = " ".join("%s=%d" % (i.identifier, i.value) for i in g.bpy.types.StripModifier.bl_rna.properties["type"].enum_items)
g.tables.append('/// All kinds of strips with their numbers.\npriv const STRIP_KINDS: str = "%s"\n' % kinds)
g.tables.append('priv const STRIP_MODIFIER_KINDS: str = "%s"\n' % mods)
with open(os.path.join(HERE, "..", "strip_fields.blood"), "w") as f:
    f.write("// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/gen_strips.py from makesrna and the real Blender 5.3.1. Do not edit.\n\nnamespace blend_ops\n\n" + "\n".join(g.tables))
for m in g.missing:
    print("MISSING", m)
print("DONE", sum(t.count("Field { id") for t in g.tables))
