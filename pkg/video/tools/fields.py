#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes ff/fields.h and fields.blood: where FFmpeg keeps the fields the port reads and sets, in each
of its versions. The libraries are found when they are needed, so no header of theirs can be used
while building.

usage: fields.py HEADERS

HEADERS is a folder with the unpacked headers of n4.4.6, n5.1.7, n6.1.2, n7.1.2, n8.0 and n9.1; missing
ones are fetched from GitHub.
"""
import io
import os
import subprocess
import sys
import tarfile
import urllib.request

VERSIONS = [("n4.4.6", 58), ("n5.1.7", 59), ("n6.1.2", 60), ("n7.1.2", 61), ("n8.0", 62), ("n9.1", 63)]
# Struct, then its fields. "a.num" is a field of a field; "old|new" was renamed; a field that a
# version lacks has the size 0 there.
FIELDS = {
    "AVFormatContext": "iformat oformat pb nb_streams streams start_time duration bit_rate metadata video_codec_id video_codec url flags",
    "AVInputFormat": "name long_name flags",
    "AVOutputFormat": "name flags video_codec audio_codec",
    "AVStream": "index id codecpar time_base.num time_base.den start_time duration nb_frames disposition metadata "
                "sample_aspect_ratio.num sample_aspect_ratio.den avg_frame_rate.num avg_frame_rate.den r_frame_rate.num r_frame_rate.den",
    "AVCodecParameters": "codec_type codec_id codec_tag width height format sample_rate frame_size profile bit_rate color_range color_primaries "
                         "color_trc color_space ch_layout.nb_channels|channels ch_layout.u.mask|channel_layout coded_side_data nb_coded_side_data",
    "AVCodec": "name long_name id capabilities pix_fmts sample_fmts supported_samplerates",
    "AVCodecContext": "codec codec_tag bit_rate flags time_base.num time_base.den width height gop_size pix_fmt max_b_frames "
                      "sample_aspect_ratio.num sample_aspect_ratio.den mb_decision color_primaries color_trc colorspace color_range sample_rate "
                      "sample_fmt frame_size ch_layout ch_layout.nb_channels|channels channel_layout rc_buffer_size rc_max_rate rc_min_rate strict_std_compliance "
                      "workaround_bugs thread_count thread_type profile sw_pix_fmt",
    "AVFrame": "data[0] data[1] data[2] data[3] linesize[0] linesize[1] linesize[2] linesize[3] extended_data width height nb_samples format pts pkt_dts "
               "flags key_frame duration|pkt_duration colorspace color_range sample_rate ch_layout ch_layout.nb_channels|channels channel_layout",
    "AVPacket": "pts dts data size stream_index flags duration",
    "AVPixFmtDescriptor": "name nb_components log2_chroma_w log2_chroma_h flags comp[0].depth comp[1].depth comp[2].depth comp[3].depth",
    "AVIndexEntry": "timestamp",
    "AVPacketSideData": "data size type",
}
# Those that ff.c uses itself.
USED = {
    "SIDE_DATA": "AVCodecParameters coded_side_data", "PIX_FMTS": "AVCodec pix_fmts", "RATES": "AVCodec supported_samplerates",
    "SAMPLE_FMTS": "AVCodec sample_fmts", "CODEC_ID": "AVCodec id", "CONTEXT_LAYOUT": "AVCodecContext ch_layout",
    "CONTEXT_SAMPLE_FMT": "AVCodecContext sample_fmt", "FRAME_PTS": "AVFrame pts", "FRAME_SAMPLES": "AVFrame nb_samples",
    "FRAME_FORMAT": "AVFrame format", "FRAME_LAYOUT": "AVFrame ch_layout", "FRAME_HEIGHT": "AVFrame height", "FRAME_DATA": "AVFrame data[0]",
    "FRAME_LINESIZE": "AVFrame linesize[0]", "FORMAT_URL": "AVFormatContext url", "FORMAT_METADATA": "AVFormatContext metadata",
    "FORMAT_STREAMS": "AVFormatContext streams", "FORMAT_PB": "AVFormatContext pb", "FORMAT_VIDEO_CODEC": "AVFormatContext video_codec",
}
HEADERS = "avcodec.h@libavcodec avformat.h@libavformat frame.h@libavutil pixdesc.h@libavutil"


def fetch(folder, version):
    top = os.path.join(folder, version)
    if not os.path.exists(top):
        data = urllib.request.urlopen("https://codeload.github.com/FFmpeg/FFmpeg/tar.gz/refs/tags/" + version).read()
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            for m in tar.getmembers():
                m.name = m.name.split("/", 1)[-1]
                if m.name.startswith("lib") and m.name.endswith(".h"):
                    tar.extract(m, top, filter="data")
    with open(os.path.join(top, "libavutil/avconfig.h"), "w") as f:
        f.write("#define AV_HAVE_BIGENDIAN 0\n#define AV_HAVE_FAST_UNALIGNED 1\n")
    return top


def compiles(top, code):
    source = "".join("#include <%s/%s>\n" % (p, h) for h, p in (x.split("@") for x in HEADERS.split())) + "#include <stdio.h>\n#include <stddef.h>\n" + code
    exe = os.path.join(top, "probe")
    ok = subprocess.run(["clang", "-w", "-I" + top, "-x", "c", "-", "-o", exe], input=source.encode(), capture_output=True)
    return subprocess.run([exe], capture_output=True, text=True).stdout if ok.returncode == 0 else None


def main():
    names, rows = [], {}
    for struct, fields in FIELDS.items():
        for field in fields.split():
            names.append((struct, field))
    for version, major in VERSIONS:
        top = fetch(sys.argv[1], version)
        body, rows[major] = "", []
        for struct, field in names:
            for name in field.split("|"):
                part = '{ static %s x; printf("%%d %%d %%d\\n", (int)offsetof(%s, %s), (int)sizeof x.%s, (__typeof__(x.%s))-1 < 0 ? 1 : 0); }\n' % (struct, struct, name, name, name)
                if name == "ch_layout":
                    part = '{ printf("%%d 8 0\\n", (int)offsetof(%s, ch_layout)); }\n' % struct
                if name in ("ch_layout", "key_frame", "channel_layout", "coded_side_data", "nb_coded_side_data") or "|" in field or name in ("pix_fmts", "sample_fmts", "supported_samplerates"):
                    if compiles(top, "int main(void) {\n" + part + "}") is None:
                        continue
                body += part
                break
            else:
                body += 'puts("0 0 0");\n'
        out = compiles(top, "int main(void) {\n" + body + "}")
        assert out is not None, version
        rows[major] = [tuple(int(x) for x in line.split()) for line in out.splitlines()]
        assert len(rows[major]) == len(names)

    def const(struct, field):
        last = field.split("|")[0]
        text = last.replace("ch_layout.u.mask", "channel_mask").replace("ch_layout.nb_channels", "channels")
        return struct[2:].upper() + "_" + "".join(c if c.isalnum() else "_" for c in text).strip("_").replace("__", "_").upper()

    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    note = "// SPDX-License-Identifier: GPL-3.0-or-later\n// Written by tools/fields.py from the headers of %s.\n" % ", ".join(v[1:] for v, _ in VERSIONS)
    with open(os.path.join(here, "ff/fields.h"), "w") as f:
        f.write(note + "\n// Where a field is, how many bytes it has and whether it is signed, by the major version of libavcodec.\n")
        f.write("typedef struct { unsigned short at; unsigned char size, sign; } bvid_field;\n")
        f.write("#define BVID_FIELDS %d\n#define BVID_FIRST %d\n#define BVID_LAST %d\n" % (len(names), VERSIONS[0][1], VERSIONS[-1][1]))
        for name, field in USED.items():
            f.write("#define BVID_%s %d\n" % (name, names.index(tuple(field.split(" ")))))
        f.write("static const bvid_field bvid_fields[][BVID_FIELDS] = {\n")
        for _, major in VERSIONS:
            f.write("    { // %d\n" % major)
            for i in range(0, len(names), 10):
                f.write("        " + " ".join("{%d,%d,%d}," % r for r in rows[major][i:i + 10]) + "\n")
            f.write("    },\n")
        f.write("};\n")
    with open(os.path.join(here, "fields.blood"), "w") as f:
        f.write(note + "\n/// The fields of FFmpeg's structs that `get` and `set` know.\nnamespace video.field\n\n")
        for i, (struct, field) in enumerate(names):
            f.write("pub const %s: u32 = %d\n" % (const(struct, field), i))
    print(len(names), "fields")


main()
