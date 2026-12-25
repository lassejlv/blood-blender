// SPDX-License-Identifier: GPL-3.0-or-later
// See av.h. Objective-C, because AVFoundation has no other interface.
#import <AVFoundation/AVFoundation.h>
#import <CoreMedia/CoreMedia.h>
#import <CoreVideo/CoreVideo.h>
#import <Foundation/Foundation.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "av.h"

static _Thread_local char problem[512];

static void say(NSString *what, NSError *error) {
    NSString *text = error ? [NSString stringWithFormat:@"%@: %@", what, error.localizedDescription] : what;
    strlcpy(problem, text.UTF8String ?: "", sizeof problem);
}

int32_t bvid_av_here(void) { return 1; }
uint64_t bvid_av_problem(uint8_t *out, size_t cap) {
    size_t n = strlen(problem);
    if (n > cap) n = cap;
    memcpy(out, problem, n);
    return n;
}

// AVFoundation works on files only.
static NSURL *scratch(NSString *ending) {
    NSString *name = [NSString stringWithFormat:@"blood-blender-%@.%@", NSUUID.UUID.UUIDString, ending];
    return [NSURL fileURLWithPath:[NSTemporaryDirectory() stringByAppendingPathComponent:name]];
}

static NSString *string(const uint8_t *s, size_t n) { return [[NSString alloc] initWithBytes:s length:n encoding:NSUTF8StringEncoding] ?: @""; }

// ---- Writing ---------------------------------------------------------------------------------------

@interface BvidWriter : NSObject {
  @public
    AVAssetWriter *writer;
    AVAssetWriterInput *video, *audio;
    AVAssetWriterInputPixelBufferAdaptor *pixels;
    CMAudioFormatDescriptionRef format;
    NSURL *file;
    NSData *result;
    int32_t width, height, fps_num, fps_den, channels, rate;
    BOOL deep;
    int64_t frame, sample;
}
@end
@implementation BvidWriter
- (void)dealloc {
    if (format) CFRelease(format);
    if (file) [NSFileManager.defaultManager removeItemAtURL:file error:nil];
}
@end

uint64_t bvid_av_writer(int32_t w, int32_t h, int32_t fps_num, int32_t fps_den, int32_t container, int32_t codec, double quality, int32_t bitrate,
                        int32_t gop, int32_t b_frames, int32_t deep, int32_t sound, int32_t channels, int32_t rate, int32_t sound_bitrate) {
    @autoreleasepool {
        BvidWriter *me = [BvidWriter new];
        me->width = w; me->height = h; me->fps_num = fps_num; me->fps_den = fps_den; me->channels = channels; me->rate = rate; me->deep = deep != 0;
        me->file = scratch(container ? @"mov" : @"mp4");
        NSError *error = nil;
        me->writer = [AVAssetWriter assetWriterWithURL:me->file fileType:container ? AVFileTypeQuickTimeMovie : AVFileTypeMPEG4 error:&error];
        if (!me->writer) { say(@"Cannot start a movie", error); return 0; }
        if (codec) {
            NSArray *codecs = @[ AVVideoCodecTypeH264, AVVideoCodecTypeHEVC, AVVideoCodecTypeAppleProRes422Proxy, AVVideoCodecTypeAppleProRes422LT,
                                 AVVideoCodecTypeAppleProRes422, AVVideoCodecTypeAppleProRes422HQ, AVVideoCodecTypeAppleProRes4444 ];
            NSMutableDictionary *settings = [@{
                AVVideoCodecKey : codecs[(NSUInteger)codec - 1], AVVideoWidthKey : @(w), AVVideoHeightKey : @(h),
                AVVideoColorPropertiesKey : @{
                    AVVideoColorPrimariesKey : AVVideoColorPrimaries_ITU_R_709_2, AVVideoTransferFunctionKey : AVVideoTransferFunction_ITU_R_709_2,
                    AVVideoYCbCrMatrixKey : AVVideoYCbCrMatrix_ITU_R_709_2,
                },
            } mutableCopy];
            if (codec <= 2) {
                NSMutableDictionary *how = [@{ AVVideoMaxKeyFrameIntervalKey : @(gop > 0 ? gop : 1), AVVideoAllowFrameReorderingKey : @(b_frames > 0) } mutableCopy];
                if (quality >= 0) how[AVVideoQualityKey] = @(quality); else how[AVVideoAverageBitRateKey] = @(bitrate);
                settings[AVVideoCompressionPropertiesKey] = how;
            }
            if (![me->writer canApplyOutputSettings:settings forMediaType:AVMediaTypeVideo]) { say(@"macOS cannot write this kind of video at this size", nil); return 0; }
            me->video = [AVAssetWriterInput assetWriterInputWithMediaType:AVMediaTypeVideo outputSettings:settings];
            me->video.expectsMediaDataInRealTime = NO;
            me->video.mediaTimeScale = fps_num;
            me->pixels = [AVAssetWriterInputPixelBufferAdaptor assetWriterInputPixelBufferAdaptorWithAssetWriterInput:me->video sourcePixelBufferAttributes:@{
                (id)kCVPixelBufferPixelFormatTypeKey : @(deep ? kCVPixelFormatType_64RGBALE : kCVPixelFormatType_32BGRA),
                (id)kCVPixelBufferWidthKey : @(w), (id)kCVPixelBufferHeightKey : @(h),
            }];
            [me->writer addInput:me->video];
        }
        if (sound) {
            AudioStreamBasicDescription d = { .mSampleRate = rate, .mFormatID = kAudioFormatLinearPCM, .mFormatFlags = kAudioFormatFlagIsFloat | kAudioFormatFlagIsPacked,
                .mBytesPerPacket = 4 * (UInt32)channels, .mFramesPerPacket = 1, .mBytesPerFrame = 4 * (UInt32)channels, .mChannelsPerFrame = (UInt32)channels, .mBitsPerChannel = 32 };
            AudioChannelLayout layout = { .mChannelLayoutTag = channels == 1 ? kAudioChannelLayoutTag_Mono : channels == 2 ? kAudioChannelLayoutTag_Stereo
                : channels == 4 ? kAudioChannelLayoutTag_Quadraphonic : channels == 6 ? kAudioChannelLayoutTag_MPEG_5_1_A : kAudioChannelLayoutTag_MPEG_7_1_C };
            NSData *places = [NSData dataWithBytes:&layout length:sizeof layout];
            if (CMAudioFormatDescriptionCreate(NULL, &d, sizeof layout, &layout, 0, NULL, NULL, &me->format)) { say(@"macOS does not take sound like this", nil); return 0; }
            NSDictionary *settings = sound == 1
                ? @{ AVFormatIDKey : @(kAudioFormatMPEG4AAC), AVSampleRateKey : @(rate), AVNumberOfChannelsKey : @(channels), AVChannelLayoutKey : places, AVEncoderBitRateKey : @(sound_bitrate) }
                : @{ AVFormatIDKey : @(kAudioFormatLinearPCM), AVSampleRateKey : @(rate), AVNumberOfChannelsKey : @(channels), AVChannelLayoutKey : places,
                     AVLinearPCMBitDepthKey : @16, AVLinearPCMIsFloatKey : @NO, AVLinearPCMIsBigEndianKey : @NO, AVLinearPCMIsNonInterleaved : @NO };
            if (![me->writer canApplyOutputSettings:settings forMediaType:AVMediaTypeAudio]) { say(@"macOS cannot write this kind of sound: try 48000 Hz and a bit rate of 192", nil); return 0; }
            me->audio = [AVAssetWriterInput assetWriterInputWithMediaType:AVMediaTypeAudio outputSettings:settings];
            me->audio.expectsMediaDataInRealTime = NO;
            [me->writer addInput:me->audio];
        }
        if (![me->writer startWriting]) { say(@"Cannot start a movie", me->writer.error); return 0; }
        [me->writer startSessionAtSourceTime:kCMTimeZero];
        return (uint64_t)CFBridgingRetain(me);
    }
}

static BOOL wait_for(BvidWriter *me, AVAssetWriterInput *input) {
    while (!input.readyForMoreMediaData) {
        if (me->writer.status != AVAssetWriterStatusWriting) { say(@"Cannot go on with the movie", me->writer.error); return NO; }
        usleep(500);
    }
    return YES;
}

int32_t bvid_av_picture(uint64_t h, const uint8_t *rgba, size_t size) {
    @autoreleasepool {
        BvidWriter *me = (__bridge BvidWriter *)(void *)h;
        if (!me->video) return 1;
        const size_t row = (size_t)me->width * (me->deep ? 8 : 4);
        if (size < row * (size_t)me->height || !wait_for(me, me->video)) return 0;
        CVPixelBufferRef b = NULL;
        if (CVPixelBufferPoolCreatePixelBuffer(NULL, me->pixels.pixelBufferPool, &b) != kCVReturnSuccess) { say(@"There is not enough memory for a picture", nil); return 0; }
        CVPixelBufferLockBaseAddress(b, 0);
        uint8_t *to = CVPixelBufferGetBaseAddress(b);
        const size_t stride = CVPixelBufferGetBytesPerRow(b);
        for (size_t y = 0; y < (size_t)me->height; y++) {
            const uint8_t *s = rgba + row * ((size_t)me->height - 1 - y);
            uint8_t *d = to + stride * y;
            if (me->deep) memcpy(d, s, row);
            else for (size_t x = 0; x < row; x += 4) { d[x] = s[x + 2]; d[x + 1] = s[x + 1]; d[x + 2] = s[x]; d[x + 3] = s[x + 3]; }
        }
        CVPixelBufferUnlockBaseAddress(b, 0);
        CVBufferSetAttachment(b, kCVImageBufferColorPrimariesKey, kCVImageBufferColorPrimaries_ITU_R_709_2, kCVAttachmentMode_ShouldPropagate);
        CVBufferSetAttachment(b, kCVImageBufferTransferFunctionKey, kCVImageBufferTransferFunction_ITU_R_709_2, kCVAttachmentMode_ShouldPropagate);
        const BOOL ok = [me->pixels appendPixelBuffer:b withPresentationTime:CMTimeMake(me->frame * me->fps_den, me->fps_num)];
        CVPixelBufferRelease(b);
        if (!ok) { say(@"Cannot add a picture to the movie", me->writer.error); return 0; }
        me->frame++;
        return 1;
    }
}

int32_t bvid_av_samples(uint64_t h, const float *x, size_t count) {
    @autoreleasepool {
        BvidWriter *me = (__bridge BvidWriter *)(void *)h;
        const size_t frames = count / (size_t)(me->channels ? me->channels : 1), size = count * sizeof(float);
        if (!me->audio || !frames) return 1;
        if (!wait_for(me, me->audio)) return 0;
        CMBlockBufferRef block = NULL;
        CMSampleBufferRef buffer = NULL;
        OSStatus r = CMBlockBufferCreateWithMemoryBlock(NULL, NULL, size, NULL, NULL, 0, size, kCMBlockBufferAssureMemoryNowFlag, &block);
        if (!r) r = CMBlockBufferReplaceDataBytes(x, block, 0, size);
        if (!r) r = CMAudioSampleBufferCreateReadyWithPacketDescriptions(NULL, block, me->format, (CMItemCount)frames, CMTimeMake(me->sample, me->rate), NULL, &buffer);
        const BOOL ok = !r && [me->audio appendSampleBuffer:buffer];
        if (buffer) CFRelease(buffer);
        if (block) CFRelease(block);
        if (!ok) { say(@"Cannot add sound to the movie", me->writer.error); return 0; }
        me->sample += (int64_t)frames;
        return 1;
    }
}

uint64_t bvid_av_finish(uint64_t h) {
    @autoreleasepool {
        BvidWriter *me = (__bridge BvidWriter *)(void *)h;
        [me->video markAsFinished];
        [me->audio markAsFinished];
        [me->writer endSessionAtSourceTime:me->video ? CMTimeMake(me->frame * me->fps_den, me->fps_num) : CMTimeMake(me->sample, me->rate)];
        dispatch_semaphore_t done = dispatch_semaphore_create(0);
        [me->writer finishWritingWithCompletionHandler:^{ dispatch_semaphore_signal(done); }];
        dispatch_semaphore_wait(done, DISPATCH_TIME_FOREVER);
        if (me->writer.status != AVAssetWriterStatusCompleted) { say(@"Cannot finish the movie", me->writer.error); return 0; }
        NSError *error = nil;
        me->result = [NSData dataWithContentsOfURL:me->file options:0 error:&error];
        if (!me->result) say(@"Cannot read the movie back", error);
        return me->result.length;
    }
}

void bvid_av_take(uint64_t h, uint8_t *out, size_t size) {
    BvidWriter *me = (__bridge BvidWriter *)(void *)h;
    [me->result getBytes:out length:size];
}

void bvid_av_drop(uint64_t h) {
    @autoreleasepool {
        BvidWriter *me = CFBridgingRelease((void *)h);
        if (me->writer.status == AVAssetWriterStatusWriting) [me->writer cancelWriting];
    }
}

// ---- Reading ---------------------------------------------------------------------------------------

@interface BvidReader : NSObject {
  @public
    NSURL *file;
    BOOL own;
    AVURLAsset *asset;
    AVAssetTrack *track;
    AVAssetReader *reader;
    AVAssetReaderTrackOutput *output;
    CMSampleBufferRef ahead, shown;
    bvid_av_info info;
}
@end
@implementation BvidReader
- (void)dealloc {
    if (ahead) CFRelease(ahead);
    if (shown) CFRelease(shown);
    [reader cancelReading];
    if (own) [NSFileManager.defaultManager removeItemAtURL:file error:nil];
}
@end

static BvidReader *open_asset(const uint8_t *bytes, size_t size, NSString *path) {
    BvidReader *me = [BvidReader new];
    if (bytes) {
        me->file = scratch(path.pathExtension.length ? path.pathExtension : @"mov");
        me->own = YES;
        NSError *error = nil;
        if (![[NSData dataWithBytesNoCopy:(void *)bytes length:size freeWhenDone:NO] writeToURL:me->file options:0 error:&error]) { say(@"There is no room for a copy of the movie", error); return nil; }
    } else me->file = [NSURL fileURLWithPath:path];
    me->asset = [AVURLAsset URLAssetWithURL:me->file options:@{ AVURLAssetPreferPreciseDurationAndTimingKey : @YES }];
    return me;
}

uint64_t bvid_av_open(const uint8_t *bytes, size_t size, const uint8_t *path, size_t path_len, int32_t stream) {
    @autoreleasepool {
        NSString *name = string(path, path_len);
        BvidReader *me = open_asset(bytes, size, name);
        if (!me) return 0;
        NSArray<AVAssetTrack *> *tracks = [me->asset tracksWithMediaType:AVMediaTypeVideo];
        if (stream < 0 || (NSUInteger)stream >= tracks.count) { say([NSString stringWithFormat:@"macOS finds no pictures in %@: install FFmpeg for more kinds of movies", name.lastPathComponent], nil); return 0; }
        me->track = tracks[(NSUInteger)stream];
        CMTime step = me->track.minFrameDuration;
        if (!CMTIME_IS_NUMERIC(step) || step.value <= 0) step = CMTimeMake(1000, (int32_t)lround(1000 * (me->track.nominalFrameRate > 0 ? me->track.nominalFrameRate : 24)));
        const CGAffineTransform t = me->track.preferredTransform;
        const int turned = ((int)lround(atan2(t.b, t.a) * 180 / M_PI) + 360) % 360;
        const CGSize s = me->track.naturalSize;
        me->info = (bvid_av_info){
            .width = (int64_t)s.width, .height = (int64_t)s.height, .fps_num = step.timescale, .fps_den = step.value,
            .frames = llround(CMTimeGetSeconds(me->track.timeRange.duration) * step.timescale / (double)step.value), .streams = (int64_t)tracks.count,
            .has_sound = [me->asset tracksWithMediaType:AVMediaTypeAudio].count > 0, .turned = turned, .start = CMTimeGetSeconds(me->track.timeRange.start),
        };
        return (uint64_t)CFBridgingRetain(me);
    }
}

void bvid_av_describe(uint64_t h, bvid_av_info *out) { *out = ((__bridge BvidReader *)(void *)h)->info; }

static BOOL start_at(BvidReader *me, CMTime from) {
    [me->reader cancelReading];
    if (me->ahead) { CFRelease(me->ahead); me->ahead = NULL; }
    if (me->shown) { CFRelease(me->shown); me->shown = NULL; }
    NSError *error = nil;
    me->reader = [AVAssetReader assetReaderWithAsset:me->asset error:&error];
    if (!me->reader) { say(@"Cannot read the movie", error); return NO; }
    me->output = [AVAssetReaderTrackOutput assetReaderTrackOutputWithTrack:me->track outputSettings:@{ (id)kCVPixelBufferPixelFormatTypeKey : @(kCVPixelFormatType_32BGRA) }];
    me->output.alwaysCopiesSampleData = NO;
    [me->reader addOutput:me->output];
    me->reader.timeRange = CMTimeRangeMake(from, kCMTimePositiveInfinity);
    if (![me->reader startReading]) { say(@"Cannot read the movie", me->reader.error); return NO; }
    me->ahead = [me->output copyNextSampleBuffer];
    return YES;
}

// The picture that is on screen at the middle of frame n.
int32_t bvid_av_frame(uint64_t h, int64_t n, uint8_t *rgba, size_t size) {
    @autoreleasepool {
        BvidReader *me = (__bridge BvidReader *)(void *)h;
        const double step = (double)me->info.fps_den / (double)me->info.fps_num, at = me->info.start + ((double)n + 0.5) * step;
        const double now = me->shown ? CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(me->shown)) : -1e9;
        if (!me->shown || at < now || at > now + 48 * step) {
            if (!start_at(me, CMTimeMakeWithSeconds(MAX(me->info.start, at - step), 90000))) return 0;
        }
        while (me->ahead && (!me->shown || CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(me->ahead)) <= at)) {
            if (CMSampleBufferGetImageBuffer(me->ahead)) { if (me->shown) CFRelease(me->shown); me->shown = me->ahead; } else CFRelease(me->ahead);
            me->ahead = [me->output copyNextSampleBuffer];
        }
        CVImageBufferRef b = me->shown ? CMSampleBufferGetImageBuffer(me->shown) : NULL;
        const size_t w = (size_t)me->info.width, rows = (size_t)me->info.height;
        if (!b || size < w * rows * 4 || CVPixelBufferGetWidth(b) < w || CVPixelBufferGetHeight(b) < rows) { say(@"There is no picture at this time", me->reader.error); return 0; }
        CVPixelBufferLockBaseAddress(b, kCVPixelBufferLock_ReadOnly);
        const uint8_t *from = CVPixelBufferGetBaseAddress(b);
        const size_t stride = CVPixelBufferGetBytesPerRow(b);
        for (size_t y = 0; y < rows; y++) {
            const uint8_t *s = from + stride * (rows - 1 - y);
            uint8_t *d = rgba + w * 4 * y;
            for (size_t x = 0; x < w * 4; x += 4) { d[x] = s[x + 2]; d[x + 1] = s[x + 1]; d[x + 2] = s[x]; d[x + 3] = s[x + 3]; }
        }
        CVPixelBufferUnlockBaseAddress(b, kCVPixelBufferLock_ReadOnly);
        return 1;
    }
}

void bvid_av_close(uint64_t h) { @autoreleasepool { (void)CFBridgingRelease((void *)h); } }

typedef struct { float *data; size_t count, room; } samples;

uint64_t bvid_av_sound(const uint8_t *bytes, size_t size, const uint8_t *path, size_t path_len, int32_t stream, int32_t *channels, int32_t *rate) {
    @autoreleasepool {
        NSString *name = string(path, path_len);
        BvidReader *me = open_asset(bytes, size, name);
        if (!me) return 0;
        NSArray<AVAssetTrack *> *tracks = [me->asset tracksWithMediaType:AVMediaTypeAudio];
        if (stream < 0 || (NSUInteger)stream >= tracks.count) { say([NSString stringWithFormat:@"macOS finds no sound in %@", name.lastPathComponent], nil); return 0; }
        AVAssetTrack *track = tracks[(NSUInteger)stream];
        CMAudioFormatDescriptionRef format = (__bridge CMAudioFormatDescriptionRef)track.formatDescriptions.firstObject;
        const AudioStreamBasicDescription *d = format ? CMAudioFormatDescriptionGetStreamBasicDescription(format) : NULL;
        *channels = d && d->mChannelsPerFrame ? (int32_t)d->mChannelsPerFrame : 2;
        *rate = d && d->mSampleRate > 0 ? (int32_t)d->mSampleRate : 48000;
        NSError *error = nil;
        AVAssetReader *reader = [AVAssetReader assetReaderWithAsset:me->asset error:&error];
        AVAssetReaderTrackOutput *output = [AVAssetReaderTrackOutput assetReaderTrackOutputWithTrack:track outputSettings:@{
            AVFormatIDKey : @(kAudioFormatLinearPCM), AVLinearPCMBitDepthKey : @32, AVLinearPCMIsFloatKey : @YES, AVLinearPCMIsBigEndianKey : @NO,
            AVLinearPCMIsNonInterleaved : @NO, AVSampleRateKey : @(*rate), AVNumberOfChannelsKey : @(*channels) }];
        if (reader) [reader addOutput:output];
        if (!reader || ![reader startReading]) { say(@"Cannot read the sound", reader ? reader.error : error); return 0; }
        samples *s = calloc(1, sizeof *s);
        for (;;) {
            CMSampleBufferRef b = [output copyNextSampleBuffer];
            if (!b) break;
            CMBlockBufferRef block = CMSampleBufferGetDataBuffer(b);
            const size_t n = block ? CMBlockBufferGetDataLength(block) / sizeof(float) : 0;
            if (s->count + n > s->room) {
                s->room = (s->count + n) * 2;
                s->data = reallocf(s->data, s->room * sizeof(float));
                if (!s->data) { CFRelease(b); free(s); say(@"There is not enough memory for the sound", nil); return 0; }
            }
            if (n && !CMBlockBufferCopyDataBytes(block, 0, n * sizeof(float), s->data + s->count)) s->count += n;
            CFRelease(b);
        }
        return (uint64_t)s;
    }
}
uint64_t bvid_av_sound_count(uint64_t h) { return ((samples *)h)->count; }
void bvid_av_sound_take(uint64_t h, float *out, size_t count) {
    samples *s = (samples *)h;
    if (out && count) memcpy(out, s->data, count * sizeof(float));
    free(s->data);
    free(s);
}
