/*
 * tools/saturn_sdk/include/slave_runtime.h
 *
 * Reusable Sega Saturn Dual-SH2 Slave coprocessor bring-up/teardown helpers.
 * Contract:
 *   1. Boot loader stub MUST issue SMPC SSHOFF before copying payload or zeroing BSS
 *      (prevents zombie Slave execution across A+B+C+Start soft resets).
 *   2. Master-only state, Slave-only state, and shared mailbox MUST be SAT_ALIGN16
 *      so they never share a 16-byte SH-2 cache line.
 *   3. Shared mailbox MUST only be accessed via SAT_UNCACHED(type, obj).
 */
#ifndef SLAVE_RUNTIME_H
#define SLAVE_RUNTIME_H

#include "saturn_hw.h"

#ifndef HOST_TEST

/* Emit a raw Slave SH-2 entry trampoline that masks IRQs, sets r15=stack_top, and jumps to worker_fn.
 * Stores stack_top in a C const uint32_t so C integer macros (e.g. SAT_SLAVE_STACK_TOP with 'u' suffix)
 * assemble cleanly without GNU-as syntax errors. */
#define SAT_SLAVE_TRAMPOLINE(tramp_sym, worker_fn, stack_top)                \
    static const uint32_t tramp_sym##_sp __attribute__((used)) = (uint32_t)(stack_top); \
    extern void tramp_sym(void);                                             \
    __asm__(                                                                 \
        ".section .text\n"                                                   \
        ".align 2\n"                                                         \
        "_" #tramp_sym ":\n"                                                 \
        "  mov #0xF0, r0\n"                                                  \
        "  extu.b r0, r0\n"                                                  \
        "  ldc r0, sr\n"                                                     \
        "  mov.l 1f, r0\n"                                                   \
        "  mov.l @r0, r15\n"                                                 \
        "  mov.l 2f, r0\n"                                                   \
        "  jmp @r0\n"                                                        \
        "  nop\n"                                                            \
        ".align 2\n"                                                         \
        "1: .long _" #tramp_sym "_sp\n"                                      \
        "2: .long _" #worker_fn "\n"                                         \
    )

static inline void sat_slave_stop(void) {
    sat_smpc_issue(SAT_SMPC_SSHOFF);
}

/* Caller should call sat_slave_stop() before resetting shared mailbox state, then call sat_slave_start(). */
static inline void sat_slave_start(void (*entry_trampoline)(void)) {
    for (volatile int d = 0; d < 256; d++) {}
    SAT_BIOS_SETSINT(SAT_SLAVE_VEC_NUM, (void *)entry_trampoline);
    sat_smpc_issue(SAT_SMPC_SSHON);
}

/* Low-bus-traffic register-only spin delay for Slave polling loops. */
static inline void sat_slave_spin_delay(uint32_t iters) {
    __asm__ volatile ("1: dt %0; bf 1b" : "+r"(iters) : : "t");
}

#endif /* !HOST_TEST */
#endif /* SLAVE_RUNTIME_H */
