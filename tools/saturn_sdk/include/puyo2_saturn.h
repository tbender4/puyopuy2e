/*
 * tools/saturn_sdk/include/puyo2_saturn.h
 *
 * Typed Sega Saturn Puyo Puyo 2 (T-6601G V1.200) memory map, task ABI, and helpers.
 * Raw addresses come from auto-generated puyo2_saturn_addrs.h (source: symbols.json).
 */
#ifndef PUYO2_SATURN_H
#define PUYO2_SATURN_H

#include <stddef.h>
#include <stdint.h>
#include "puyo2_saturn_addrs.h"

/* Board geometry & cell encoding */
#define PUYO_COLS       6
#define PUYO_ROWS       14
#define PUYO_CELLS      84
#define PUYO_VIS_START  12  /* y=2, x=0 */
#define PUYO_VIS_END    84
#define PUYO_DEATH_CELL 14  /* y=2, x=2 */

#define PUYO_COLOR_MIN  8
#define PUYO_COLOR_MAX  13
#define PUYO_OJAMA      14
#define PUYO_HARD       15

/* Saturn digital pad bits (active-high in 0x0607B56C..80) */
#define PUYO_PAD_RIGHT  0x8000u
#define PUYO_PAD_LEFT   0x4000u
#define PUYO_PAD_DOWN   0x2000u
#define PUYO_PAD_UP     0x1000u
#define PUYO_PAD_START  0x0800u
#define PUYO_PAD_A      0x0400u  /* CCW in both Type 1 and Type 2 configs (0x06023D3E) */
#define PUYO_PAD_C      0x0200u  /* CW  in both Type 1 and Type 2 configs (0x06023D44) */

/* Original Saturn SFX IDs (0x0607A278) */
#define PUYO_SFX_CONFIRM    0x52u
#define PUYO_SFX_BOT_UNLOCK 0x7Bu  /* INNERVOX.ESB seq 42 rising chime */

/* Typed views of falling-pair task (r4 passed to 0x06016494 / 0x06024694 = task_slot + 0x0C) */
typedef struct {
    uint8_t  _pad0[0x0E];
    uint8_t  color;        /* +0x0E: raw color 0..5 */
    uint8_t  _pad1[0x12];
    uint8_t  x;            /* +0x21: column 0..5 (>5 while initializing) */
    uint16_t y_int;        /* +0x22: integer row */
    uint16_t _pad2;
    uint16_t y_frac;       /* +0x26: fractional row (1/65536) */
    uint8_t  _pad3[0x26];
    uint16_t player_id;    /* +0x4E: 0=P1, 1=P2/CPU */
    uint8_t  _pad4[0x04];
    uint8_t  rot;          /* +0x54: rotation 0..3 */
    uint8_t  _pad5[0x03];
    uint32_t player_addr;  /* +0x58: pointer to PuyoPlayerTask */
    uint32_t sat_addr;     /* +0x5C: pointer to satellite task (+0x0E = sat color) */
} PuyoPairTask;

_Static_assert(offsetof(PuyoPairTask, color)       == 0x0E, "PuyoPairTask.color offset");
_Static_assert(offsetof(PuyoPairTask, x)           == 0x21, "PuyoPairTask.x offset");
_Static_assert(offsetof(PuyoPairTask, y_int)       == 0x22, "PuyoPairTask.y_int offset");
_Static_assert(offsetof(PuyoPairTask, y_frac)      == 0x26, "PuyoPairTask.y_frac offset");
_Static_assert(offsetof(PuyoPairTask, player_id)   == 0x4E, "PuyoPairTask.player_id offset");
_Static_assert(offsetof(PuyoPairTask, rot)         == 0x54, "PuyoPairTask.rot offset");
_Static_assert(offsetof(PuyoPairTask, player_addr) == 0x58, "PuyoPairTask.player_addr offset");
_Static_assert(offsetof(PuyoPairTask, sat_addr)    == 0x5C, "PuyoPairTask.sat_addr offset");

typedef struct {
    uint8_t  _pad0[0x1A];
    uint16_t drop_garbage;   /* +0x1A: dropping ojama count */
    uint8_t  _pad1[0x4E];
    uint16_t queued_garbage; /* +0x6A: pending ojama count */
} PuyoPlayerTask;

_Static_assert(offsetof(PuyoPlayerTask, drop_garbage)   == 0x1A, "PuyoPlayerTask.drop_garbage offset");
_Static_assert(offsetof(PuyoPlayerTask, queued_garbage) == 0x6A, "PuyoPlayerTask.queued_garbage offset");

#ifndef HOST_TEST
/* Direct volatile RAM accessors */
#define PUYO_P1_HELD      (*(volatile uint16_t *)SAT_ADDR_P1_HELD)
#define PUYO_P1_EDGE      (*(volatile uint16_t *)SAT_ADDR_P1_EDGE)
#define PUYO_P2_HELD      (*(volatile uint16_t *)SAT_ADDR_P2_HELD)
#define PUYO_P2_EDGE      (*(volatile uint16_t *)SAT_ADDR_P2_EDGE)
#define PUYO_ACT_HELD     (*(volatile uint16_t *)SAT_ADDR_ACT_HELD)
#define PUYO_ACT_EDGE     (*(volatile uint16_t *)SAT_ADDR_ACT_EDGE)
#define PUYO_ACT_REP      (*(volatile uint16_t *)SAT_ADDR_ACT_REP)

#define PUYO_P1_BOARD     ((const volatile uint8_t *)SAT_ADDR_P1_BOARD)
#define PUYO_CPU_BOARD    ((const volatile uint8_t *)SAT_ADDR_CPU_BOARD)
#define PUYO_NEXT_Q       ((const volatile uint8_t *)SAT_ADDR_NEXT_QUEUE)
#define PUYO_MODE_SUB     (*(const volatile uint8_t *)SAT_ADDR_MODE_SUB)
#define PUYO_MODE_MAIN    (*(const volatile uint8_t *)SAT_ADDR_MODE_MAIN)
#define PUYO_PAD_SWAP     (*(const volatile uint8_t *)SAT_ADDR_PAD_SWAP)
#define PUYO_EXP          (*(const volatile uint32_t *)SAT_ADDR_TOWER_EXP)
#define PUYO_NEXT_EXP     (*(const volatile uint32_t *)SAT_ADDR_TOWER_NEXT_EXP)

static inline void puyo_sfx_play(uint32_t sfx_id) {
    ((void (*)(uint32_t))SAT_FN_SFX_PLAY)(sfx_id);
}

static inline int puyo_read_board(const volatile uint8_t *base, uint8_t dst[PUYO_CELLS]) {
    int cells = 0;
    for (int y = 0; y < PUYO_ROWS; y++) {
        for (int x = 0; x < PUYO_COLS; x++) {
            uint8_t v = (uint8_t)(base[y * 12 + x * 2] >> 4);
            dst[y * 6 + x] = v;
            if (v != 0 && y >= 2) cells++;
        }
    }
    return cells;
}
#endif /* !HOST_TEST */

#endif /* PUYO2_SATURN_H */
