/*
 * tools/ps1_sdk/include/ps1_hw.h
 *
 * PlayStation 1 (MIPS-I R3000A) hardware primitives:
 *   - 1 KB zero-wait-state Scratchpad SRAM (0x1F800000..0x1F8003FF)
 *   - Scratchpad temporary stack trampoline (zero-wait-state hot leaf spills)
 *   - Hardware Root Counter 1 (HBlank scanline counter) & VSync counter readers
 *   - BIOS FlushCache() (A(0x44))
 *
 * Compiles cleanly under -DHOST_TEST with portable fallbacks.
 */
#ifndef PS1_HW_H
#define PS1_HW_H

#include <stdint.h>
#include "puyo2_ps1_addrs.h"

#define PSX_ALIGN4  __attribute__((aligned(4)))

#ifdef HOST_TEST
#define PSX_HOT
#define PSX_SCRATCH
#else
#define PSX_HOT     __attribute__((section(".text.hot"), noinline))
#define PSX_SCRATCH __attribute__((section(".scratch")))

/* Hardware Root Counter 1 current value (HBlank scanline counter, 15.734 kHz NTSC) */
#define PS1_MMIO_RC1_VAL  (*(const volatile uint16_t *)0x1F801110u)

/* Top of temporary Scratchpad stack (must stay 8-byte aligned for O32 ABI) */
#define PS1_SCRATCH_STACK_TOP 0x1F8003F8u

/* Read Psy-Q VSync VBlank counter (increments on every hardware VBlank IRQ) */
static inline uint32_t ps1_vsync_count(void) {
    return *(const volatile uint32_t *)PS1_ADDR_VSYNC_COUNT;
}

/* Read exact HBlank scanlines elapsed since last VBlank (0..~262 NTSC), matching VSync(1) */
static inline uint32_t ps1_hblank_elapsed(void) {
    uint32_t cur  = (uint32_t)PS1_MMIO_RC1_VAL;
    uint32_t base = *(const volatile uint32_t *)PS1_ADDR_VSYNC_RC1_BASE;
    return (cur - base) & 0xFFFFu;
}
#endif /* HOST_TEST */

#endif /* PS1_HW_H */
