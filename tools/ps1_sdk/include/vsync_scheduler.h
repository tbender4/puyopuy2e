/*
 * tools/ps1_sdk/include/vsync_scheduler.h
 *
 * Zero-lag hardware-timer-bounded cooperative VSync-idle scheduler for PlayStation 1.
 *
 * Hooked at frame_render -> DrawSync(0) (0x800733F4), right before VSync(0) (0x80073418):
 * GPU DMA Channel 2 from the previous frame's DrawOTag() rasterizes in parallel while
 * the R3000A executes incremental AI slices inside Scratchpad + 4 KB I-cache, stopping
 * strictly before PS1_SCANLINE_CUTOFF (well ahead of NTSC VBlank at line ~262).
 */
#ifndef VSYNC_SCHEDULER_H
#define VSYNC_SCHEDULER_H

#include <stdint.h>
#include "ps1_hw.h"

/* HBlank scanline cutoff (of ~262 NTSC lines): with fine-grained slices (max ~41..75 lines),
 * stopping at line 175 leaves ~87 scanlines of margin before VBlank -> 0 missed VBlanks
 * across full 13-match VERY HARD runs while maximizing 3-ply throughput per frame. */
#ifndef PS1_SCANLINE_CUTOFF
#define PS1_SCANLINE_CUTOFF 175u
#endif

typedef struct {
    uint32_t slices_total;
    uint32_t max_scanline;
    uint32_t deadline_hits;
    uint32_t idle_calls;
} Ps1SchedStats;

#ifndef HOST_TEST
/* Run incremental work slices while inside VSync idle slack.
 * `step_fn` returns 1 if more work remains, 0 when complete. */
static inline void ps1_sched_run_idle(int (*step_fn)(void), Ps1SchedStats *st) {
    uint32_t vb0 = ps1_vsync_count();
    st->idle_calls++;
    for (;;) {
        if (ps1_vsync_count() != vb0) {
            st->deadline_hits++;
            break;
        }
        uint32_t line = ps1_hblank_elapsed();
        if (line > st->max_scanline && line < 320u) {
            st->max_scanline = line;
        }
        if (line >= PS1_SCANLINE_CUTOFF) {
            st->deadline_hits++;
            break;
        }
        int more = step_fn();
        st->slices_total++;
        uint32_t after = ps1_hblank_elapsed();
        if (after > st->max_scanline && after < 320u) {
            st->max_scanline = after;
        }
        if (!more) {
            break;
        }
    }
}
#endif

#endif /* VSYNC_SCHEDULER_H */
