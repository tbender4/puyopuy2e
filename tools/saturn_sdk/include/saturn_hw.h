/*
 * tools/saturn_sdk/include/saturn_hw.h
 *
 * Verified Sega Saturn hardware registers, cache/IRQ helpers, and VBlank INTBACK-safe
 * SMPC command issuance for freestanding big-endian SH-2 (-m2 -mb) payloads.
 * Also compiles cleanly under native host gcc with -DHOST_TEST.
 */
#ifndef SATURN_HW_H
#define SATURN_HW_H

#include <stdint.h>

#define SAT_ALIGN4   __attribute__((aligned(4)))
#define SAT_ALIGN16  __attribute__((aligned(16)))

/* Saturn MMIO & BIOS vectors */
#define SAT_SMPC_COMREG   (*(volatile uint8_t *)0x2010001Fu)
#define SAT_SMPC_SF       (*(volatile uint8_t *)0x20100063u)
#define SAT_SMPC_SSHON    0x02u
#define SAT_SMPC_SSHOFF   0x03u

#define SAT_SH2_CCR       (*(volatile uint8_t *)0xFFFFFE92u)
#define SAT_CCR_4KB_CACHE 0x01u

#define SAT_BIOS_SETSINT  (*(void (**)(uint32_t, void *))0x06000310u)
#define SAT_SLAVE_VEC_NUM 0x94u

#define SAT_VDP2_TVSTAT   (*(const volatile uint16_t *)0x25F80004u)

/* Access any High WRAM object via the 0x20000000 uncached mirror (required for Master<->Slave IPC). */
#define SAT_UNCACHED(type, obj) ((volatile type *)((uintptr_t)&(obj) | 0x20000000u))

#ifndef HOST_TEST

#ifdef SATURN_SDK_IMPL
/* GCC -fno-builtin can emit external memcpy calls for struct assignment. */
void *memcpy(void *dst, const void *src, unsigned long n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    while (n--) *d++ = *s++;
    return dst;
}
#endif

static __attribute__((noinline)) void sat_ccr_init_uncached(uint8_t ccr_val) {
    SAT_SH2_CCR = 0x00u;  /* disable cache */
    SAT_SH2_CCR = 0x10u;  /* purge all lines while disabled (SH7604 §8.3.4) */
    SAT_SH2_CCR = ccr_val;
    __asm__ volatile ("nop\nnop\nnop\nnop\nnop\nnop\nnop\nnop" ::: "memory");
}

static inline void sat_cache_set_mode(uint8_t ccr_val) {
    void (*fn)(uint8_t) = (void (*)(uint8_t))((uintptr_t)sat_ccr_init_uncached | 0x20000000u);
    fn(ccr_val);
}

static inline void sat_cache_purge_enable(void) {
    sat_cache_set_mode(SAT_CCR_4KB_CACHE);
}

static inline uint32_t sat_irq_disable(void) {
    uint32_t sr;
    __asm__ volatile ("stc sr, %0" : "=r"(sr));
    uint32_t masked = sr | 0xF0u;
    __asm__ volatile ("ldc %0, sr" : : "r"(masked) : "memory");
    return sr;
}

static inline void sat_irq_restore(uint32_t sr) {
    __asm__ volatile ("ldc %0, sr" : : "r"(sr) : "memory");
}

/*
 * Safe against SBL VBlank INTBACK pad reads:
 * Wait for SMPC_SF == 0 with IRQs ENABLED so an in-flight INTBACK interrupt can finish,
 * then mask IRQs and re-check SMPC_SF before issuing cmd.
 */
static __attribute__((noinline)) void sat_smpc_issue(uint8_t cmd) {
    uint32_t sr;
    for (;;) {
        while (SAT_SMPC_SF & 1u) {}
        sr = sat_irq_disable();
        if ((SAT_SMPC_SF & 1u) == 0u) break;
        sat_irq_restore(sr);
    }
    SAT_SMPC_SF = 1u;
    SAT_SMPC_COMREG = cmd;
    while (SAT_SMPC_SF & 1u) {}
    sat_irq_restore(sr);
}

#endif /* !HOST_TEST */
#endif /* SATURN_HW_H */
