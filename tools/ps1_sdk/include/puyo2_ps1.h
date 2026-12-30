/*
 * tools/ps1_sdk/include/puyo2_ps1.h
 *
 * Typed PlayStation 1 Puyo Puyo Tsuu: Ketteiban (SLPS-00530 Rev 1) memory map, task ABI, and helpers.
 * Raw addresses come from auto-generated puyo2_ps1_addrs.h (source: symbols.json).
 */
#ifndef PUYO2_PS1_H
#define PUYO2_PS1_H

#include <stddef.h>
#include <stdint.h>
#include "puyo2_ps1_addrs.h"

/* Board geometry & cell encoding (identical arcade format to Saturn) */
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

/* PS1 internal active-high pad bits (verified from 0x800611EC, 0x800612C4, 0x8006159C, 0x800500F8) */
#define PUYO_PAD_LEFT   0x8000u
#define PUYO_PAD_DOWN   0x4000u
#define PUYO_PAD_RIGHT  0x2000u
#define PUYO_PAD_UP     0x1000u
#define PUYO_PAD_START  0x0800u
#define PUYO_PAD_CCW    0x0400u  /* CCW in BOTH Type 0 (0x0440) and Type 1 (0x0420) button configs */
#define PUYO_PAD_CW     0x0080u  /* CW  in BOTH Type 0 (0x00A0) and Type 1 (0x00C0) button configs */
#define PUYO_PAD_CIRCLE 0x0020u

/* PS1 SFX IDs (table 0x80095E94) */
#define PUYO_SFX_CONFIRM    0x52u  /* SPU seq 16 */
#define PUYO_SFX_BOT_UNLOCK 0x7Bu  /* SPU seq 42 rising chime (identical to Saturn 0x7B) */

/* Typed view of falling-pair task (a0 passed to pair_input 0x80033D34 / pair_task 0x80061C64 = task_slot + 0x0C) */
typedef struct {
    uint8_t  _pad0[0x0E];
    uint8_t  color;        /* +0x0E (slot +0x1A): raw color 0..5 */
    uint8_t  _pad1[0x11];
    uint16_t x;            /* +0x20 (slot +0x2C): column 0..5 (>5 while initializing) */
    uint16_t y_int;        /* +0x22 (slot +0x2E): integer row */
    uint16_t _pad2;
    uint16_t y_frac;       /* +0x26 (slot +0x32): fractional row (1/65536) */
    uint8_t  _pad3[0x2C];
    uint8_t  rot;          /* +0x54 (slot +0x60): rotation 0..3 */
    uint8_t  _pad4[0x03];
    uint32_t player_addr;  /* +0x58 (slot +0x64): pointer to PuyoPlayerTask */
    uint32_t sat_addr;     /* +0x5C (slot +0x68): pointer to satellite task (+0x0E = sat color) */
    uint8_t  _pad5[0x12];
    uint16_t player_id;    /* +0x72 (slot +0x7E): 0=P1, 1=P2/CPU */
} PuyoPairTask;

_Static_assert(offsetof(PuyoPairTask, color)       == 0x0E, "PuyoPairTask.color offset");
_Static_assert(offsetof(PuyoPairTask, x)           == 0x20, "PuyoPairTask.x offset");
_Static_assert(offsetof(PuyoPairTask, y_int)       == 0x22, "PuyoPairTask.y_int offset");
_Static_assert(offsetof(PuyoPairTask, y_frac)      == 0x26, "PuyoPairTask.y_frac offset");
_Static_assert(offsetof(PuyoPairTask, rot)         == 0x54, "PuyoPairTask.rot offset");
_Static_assert(offsetof(PuyoPairTask, player_addr) == 0x58, "PuyoPairTask.player_addr offset");
_Static_assert(offsetof(PuyoPairTask, sat_addr)    == 0x5C, "PuyoPairTask.sat_addr offset");
_Static_assert(offsetof(PuyoPairTask, player_id)   == 0x72, "PuyoPairTask.player_id offset");

/* Typed view of player task (player_addr = player_slot + 0x0C) */
typedef struct {
    uint8_t  _pad0[0x18];
    uint16_t drop_garbage;   /* +0x18 (slot +0x24): dropping ojama count */
    uint8_t  _pad1[0x50];
    uint16_t queued_garbage; /* +0x6A (slot +0x76): pending ojama count */
} PuyoPlayerTask;

_Static_assert(offsetof(PuyoPlayerTask, drop_garbage)   == 0x18, "PuyoPlayerTask.drop_garbage offset");
_Static_assert(offsetof(PuyoPlayerTask, queued_garbage) == 0x6A, "PuyoPlayerTask.queued_garbage offset");

#ifndef HOST_TEST
/* Direct volatile RAM accessors */
#define PUYO_P1_HELD      (*(const volatile uint16_t *)PS1_ADDR_P1_HELD)
#define PUYO_P1_EDGE      (*(const volatile uint16_t *)PS1_ADDR_P1_EDGE)
#define PUYO_P2_HELD      (*(const volatile uint16_t *)PS1_ADDR_P2_HELD)
#define PUYO_P2_EDGE      (*(const volatile uint16_t *)PS1_ADDR_P2_EDGE)
#define PUYO_ACT_HELD     (*(volatile uint16_t *)PS1_ADDR_ACT_HELD)
#define PUYO_ACT_EDGE     (*(volatile uint16_t *)PS1_ADDR_ACT_EDGE)
#define PUYO_ACT_REP      (*(volatile uint16_t *)PS1_ADDR_ACT_REP)

#define PUYO_P1_BOARD     ((const volatile uint8_t *)PS1_ADDR_P1_BOARD)
#define PUYO_CPU_BOARD    ((const volatile uint8_t *)PS1_ADDR_CPU_BOARD)
#define PUYO_NEXT_Q       ((const volatile uint8_t *)PS1_ADDR_NEXT_QUEUE)
#define PUYO_PIECE_COUNT  (*(const volatile uint16_t *)PS1_ADDR_PIECE_COUNT)
#define PUYO_MODE_SUB     (*(const volatile uint8_t *)PS1_ADDR_MODE_SUB)
#define PUYO_MODE_MAIN    (*(const volatile uint8_t *)PS1_ADDR_MODE_MAIN)
#define PUYO_PAD_SWAP     (*(const volatile uint8_t *)PS1_ADDR_PAD_SWAP)
#define PUYO_CARD_SET     (*(const volatile uint32_t *)PS1_ADDR_CARD_SET)
#define PUYO_EXP          (*(const volatile uint32_t *)PS1_ADDR_TOWER_EXP)
#define PUYO_NEXT_EXP     (*(const volatile uint32_t *)PS1_ADDR_TOWER_NEXT_EXP)

static inline void puyo_sfx_play(uint32_t sfx_id) {
    ((void (*)(uint32_t))PS1_FN_SFX_PLAY)(sfx_id);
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

static inline int puyo_count_cells(const volatile uint8_t *base) {
    int cells = 0;
    for (int y = 2; y < PUYO_ROWS; y++) {
        for (int x = 0; x < PUYO_COLS; x++) {
            if ((base[y * 12 + x * 2] >> 4) != 0) cells++;
        }
    }
    return cells;
}
#endif /* !HOST_TEST */

#endif /* PUYO2_PS1_H */
