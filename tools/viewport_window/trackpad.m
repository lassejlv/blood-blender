// SPDX-License-Identifier: GPL-3.0-or-later
// AppKit sends magnification separately from scrolling. Feed pinch into the window's
// existing Ctrl-scroll path without injecting input into other applications.
#import <AppKit/AppKit.h>

void vp_window_trackpad(void) {
    static id monitor;
    if (monitor) return;
    monitor = [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskMagnify handler:^NSEvent *(NSEvent *e) {
        if (!e.window || e.magnification == 0) return e;
        int delta = (int)lround(222.0 * e.magnification);
        CGEventRef wheel = CGEventCreateScrollWheelEvent(NULL, kCGScrollEventUnitPixel, 1, delta);
        if (!wheel) return e;
        CGEventSetFlags(wheel, kCGEventFlagMaskControl);
        CGEventSetLocation(wheel, CGEventGetLocation(e.CGEvent));
        NSEvent *scroll = [NSEvent eventWithCGEvent:wheel];
        if (scroll) [NSApp postEvent:scroll atStart:YES];
        CFRelease(wheel);
        return nil;
    }];
}
