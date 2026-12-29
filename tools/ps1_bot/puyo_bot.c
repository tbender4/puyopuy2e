/*
 * tools/ps1_bot/puyo_bot.c
 *
 * In-game PlayStation 1 MIPS-I R3000A port of puyo_ai.lua (3-ply NEXT/DOUBLE-NEXT beam search
 * with Tsu chain simulation, ojama offsetting, crisis digging, Normal-mode EXP climb, and
 * move-first gravity-measuring tap controller).
 *
 * Exploits PlayStation 1 hardware for ZERO slowdowns (60.0 fps, 0 lag frames):
 *   1. 1 KB zero-wait-state CPU Scratchpad (0x1F800000) for active boards, BFS queues & temp stack.
 *   2. 4 KB dedicated R3000A I-cache discipline (.text.hot <= 4096 B).
 *   3. Hardware Root Counter 1 (HBlank scanline) bounded cooperative slicing during VSync idle
 *      slack (running in parallel with GPU DMA Channel 2 rendering).
 *
 * Compiled freestanding for little-endian MIPS-I R3000A (-march=r3000 -EL -msoft-float -G 0 -O2)
 * and loaded once at boot from \PUYOBOT.BIN;1 into untouched Main RAM 0x801F4000..0x801FDFFF.
 * Also compiles natively with -DHOST_TEST for C self-tests & C-vs-Lua --solve parity checks.
 */
#include "ps1_hw.h"
#include "vsync_scheduler.h"
#include "puyo2_ps1.h"

/* ============================================================================
 * 1. Constants & Geometry (0-indexed: idx = y*6 + x, 0..83)
 * ============================================================================ */
#define COLS         PUYO_COLS
#define ROWS         PUYO_ROWS
#define CELLS        PUYO_CELLS
#define VIS_START    PUYO_VIS_START
#define VIS_END      PUYO_VIS_END
#define DEATH_CELL   PUYO_DEATH_CELL

#define COLOR_MIN    PUYO_COLOR_MIN
#define COLOR_MAX    PUYO_COLOR_MAX
#define OJAMA        PUYO_OJAMA
#define HARD_PUYO    PUYO_HARD

#define POP_THRESH   4
#define DIVISOR      70
#define MAX_BEAM     12
#define SCORE_MIN    (-2000000000)

#define PAD_LEFT     PUYO_PAD_LEFT
#define PAD_DOWN     PUYO_PAD_DOWN
#define PAD_RIGHT    PUYO_PAD_RIGHT
#define PAD_UP       PUYO_PAD_UP
#define PAD_START    PUYO_PAD_START
#define PAD_CCW      PUYO_PAD_CCW
#define PAD_CW       PUYO_PAD_CW

enum {
    PHASE_IDLE  = 0,
    PHASE_PLY12 = 1,
    PHASE_SORT  = 2,
    PHASE_PLY3  = 3,
    PHASE_DONE  = 4,
};

/* ============================================================================
 * 2. Tables
 * ============================================================================ */
static const uint16_t CHAIN_POWER[19] = {
    0, 8, 16, 32, 64, 96, 128, 160, 192, 224,
    256, 288, 320, 352, 384, 416, 448, 480, 512
};
static const uint8_t COLOR_BONUS[5] = { 0, 3, 6, 12, 24 };
static const uint8_t GROUP_BONUS[12] = { 0, 0, 0, 0, 0, 2, 3, 4, 5, 6, 7, 10 };

static const uint8_t COL_OF[CELLS] = {
    0,1,2,3,4,5, 0,1,2,3,4,5, 0,1,2,3,4,5, 0,1,2,3,4,5,
    0,1,2,3,4,5, 0,1,2,3,4,5, 0,1,2,3,4,5, 0,1,2,3,4,5,
    0,1,2,3,4,5, 0,1,2,3,4,5, 0,1,2,3,4,5, 0,1,2,3,4,5,
    0,1,2,3,4,5, 0,1,2,3,4,5
};

/* IDEAL_H_WEIGHT[x] * 0.55 * 60 = {2, 1, -2, 0, 1, 2} * 33 */
static const int16_t IDEAL_OFF60[6] = { 66, 33, -66, 0, 33, 66 };
static const uint8_t DROP_ORDER[6] = { 0, 5, 1, 4, 2, 3 };

typedef struct {
    uint8_t x;
    uint8_t rot;
    uint8_t x2;
    uint8_t _pad;
} Move;

/* 22 placements (11 when both colors match: indices 0..10) */
static const Move ALL_MOVES[22] = {
    /* 0..5: rot=0 (UP) */
    {0, 0, 0, 0}, {1, 0, 1, 0}, {2, 0, 2, 0}, {3, 0, 3, 0}, {4, 0, 4, 0}, {5, 0, 5, 0},
    /* 6..10: rot=1 (RIGHT) */
    {0, 1, 1, 0}, {1, 1, 2, 0}, {2, 1, 3, 0}, {3, 1, 4, 0}, {4, 1, 5, 0},
    /* 11..16: rot=2 (DOWN) */
    {0, 2, 0, 0}, {1, 2, 1, 0}, {2, 2, 2, 0}, {3, 2, 3, 0}, {4, 2, 4, 0}, {5, 2, 5, 0},
    /* 17..21: rot=3 (LEFT) */
    {1, 3, 0, 0}, {2, 3, 1, 0}, {3, 3, 2, 0}, {4, 3, 3, 0}, {5, 3, 4, 0},
};

/* ============================================================================
 * 3. Data Structures (Hot Scratchpad SRAM + Main RAM Beam/Master State)
 * ============================================================================ */
typedef struct {
    int32_t  incoming;
    int32_t  threat;
    int32_t  p1_cells;
    int32_t  cpu_free;
    int32_t  need_exp;
    uint32_t grav_fp;    /* 16.16 fixed-point rows/frame */
    uint8_t  x_start;    /* normally 2; current x on mid-fall replan */
    uint8_t  y_start;    /* normally 2; effective start row with gravity latency */
    uint8_t  crisis;
    uint8_t  _pad;
} BotCtx;

typedef struct {
    int32_t chains;
    int32_t score;
    int32_t cleared;
    int32_t oj_x2;
    uint8_t all_clear;
} SimRes;

typedef struct {
    int32_t rank;
    int32_t ev12;
    uint8_t b2[CELLS] PSX_ALIGN4;
    Move    m1;
} BeamNode;

/* 1 KB Zero-Wait-State Scratchpad SRAM buffers (780 B / 1024 B; $sp stays in Main RAM for IRQ safety!) */
typedef struct {
    uint8_t  board0[CELLS]  PSX_ALIGN4;  /*  84 B */
    uint8_t  b1[CELLS]      PSX_ALIGN4;  /*  84 B */
    uint8_t  b2[CELLS]      PSX_ALIGN4;  /*  84 B (also reused as b3 during ply 3) */
    uint8_t  best_b2[CELLS] PSX_ALIGN4;  /*  84 B */
    uint8_t  probe[CELLS]   PSX_ALIGN4;  /*  84 B */
    uint8_t  col_of[CELLS]  PSX_ALIGN4;  /*  84 B (zero-wait-state COL_OF table) */
    uint8_t  ff_queue[72]   PSX_ALIGN4;  /*  72 B */
    uint8_t  ff_pop[72]     PSX_ALIGN4;  /*  72 B */
    uint8_t  pot_q[72]      PSX_ALIGN4;  /*  72 B (zero-copy potential BFS queue) */
    uint32_t seen[3];                    /*  12 B (zero-wait-state BFS bitmask) */
    uint32_t pot_seen[3];                /*  12 B (zero-wait-state potential bitmask) */
    uint8_t  tops0[6];                   /*   6 B */
    uint8_t  tops1[6];                   /*   6 B */
    uint8_t  tops_tmp[6];                /*   6 B */
    uint8_t  col_init;                   /*   1 B */
    uint8_t  _pad;                       /*   1 B */
} BotScratch;

_Static_assert(sizeof(BotScratch) <= 1024u, "BotScratch must fit in 1 KB PS1 Scratchpad");

/* Main RAM search state (cold beam array + incremental cursor) */
typedef struct {
    uint8_t  plan_x;
    uint8_t  plan_rot;
    uint8_t  plan_ccw;
    uint8_t  any_valid;
    uint8_t  any_x;
    uint8_t  any_rot;
    uint8_t  any_ccw;
    uint8_t  beam_n;
    uint8_t  beam_limit;
    uint8_t  n_m1, n_m2, n_m3;
    uint8_t  c1, c2, n1, n2, d1, d2;
    uint8_t  has_best;
    uint8_t  step_idx;   /* current m1 index in PHASE_PLY12 or beam index in PHASE_PLY3 */
    uint8_t  sub_idx;    /* inner move index (i2 in PHASE_PLY12, i3 in PHASE_PLY3) for <1ms slices */
    uint8_t  has_b2;     /* PHASE_PLY12 accumulator for current m1 */
    Move     best_move;
    int32_t  best_val;
    int32_t  cur_ev1;    /* PHASE_PLY12 accumulator for current m1 */
    int32_t  cur_best_q2;
    int32_t  cur_best_ev12;
    BotCtx   ctx;
    uint8_t  beam_order[24];
    BeamNode beam[22];
} BotState;

/* Master control & telemetry state (offsets checked by ps1_lib.lua bot_state()) */
typedef struct {
    uint8_t  active;           /* +0x00 */
    uint8_t  search_phase;     /* +0x01 */
    uint8_t  pad_release;      /* +0x02 */
    uint8_t  pad_tries;        /* +0x03 */
    uint8_t  plan_valid;       /* +0x04 */
    uint8_t  plan_x;           /* +0x05 */
    uint8_t  plan_rot;         /* +0x06 */
    uint8_t  plan_ccw;         /* +0x07 */
    uint8_t  replanned;        /* +0x08 */
    uint8_t  plan_h2;          /* +0x09 */
    uint16_t last_count;       /* +0x0A */
    uint32_t last_task;        /* +0x0C */
    uint32_t last_sat;         /* +0x10 */
    uint32_t last_player;      /* +0x14 */
    uint32_t last_y_fp;        /* +0x18 */
    uint32_t grav_fp;          /* +0x1C */
    uint32_t y0_fp;            /* +0x20 */
    Ps1SchedStats sched;       /* +0x24: slices_total (+24), max_scanline (+28), deadline_hits (+2C), idle_calls (+30) */
    int32_t  planned_incoming; /* +0x34 */
} MasterState;

_Static_assert(offsetof(MasterState, active)       == 0x00, "MasterState.active");
_Static_assert(offsetof(MasterState, search_phase) == 0x01, "MasterState.search_phase");
_Static_assert(offsetof(MasterState, plan_valid)   == 0x04, "MasterState.plan_valid");
_Static_assert(offsetof(MasterState, plan_x)       == 0x05, "MasterState.plan_x");
_Static_assert(offsetof(MasterState, plan_rot)     == 0x06, "MasterState.plan_rot");
_Static_assert(offsetof(MasterState, replanned)    == 0x08, "MasterState.replanned");
_Static_assert(offsetof(MasterState, sched)        == 0x24, "MasterState.sched");

static BotScratch  g_sp     PSX_SCRATCH PSX_ALIGN4;
static MasterState g_master PSX_ALIGN4;
static BotState    g_bot    PSX_ALIGN4;

/* ============================================================================
 * 4. Bitmask & Board Helpers (inline, zero stdlib calls)
 * ============================================================================ */
static inline void copy_board(const uint8_t *src, uint8_t *dst) {
    const uint32_t *s = (const uint32_t *)src;
    uint32_t *d = (uint32_t *)dst;
    for (int i = 0; i < CELLS / 4; i++) d[i] = s[i];
}

static inline int seen_get(const uint32_t seen[3], int idx) {
    return (seen[idx >> 5] & (1u << (idx & 31))) != 0;
}
static inline void seen_set(uint32_t seen[3], int idx) {
    seen[idx >> 5] |= (1u << (idx & 31));
}

static void init_scratch_tables(void) {
    if (!g_sp.col_init) {
        for (int i = 0; i < CELLS; i++) g_sp.col_of[i] = COL_OF[i];
        g_sp.col_init = 1;
    }
}

static __attribute__((noinline)) void get_tops(const uint8_t *b, uint8_t tops[6]) {
    for (int x = 0; x < 6; x++) {
        uint8_t ty = 14;
        for (int y = 0; y < 14; y++) {
            if (b[y * 6 + x] != 0) {
                ty = (uint8_t)y;
                break;
            }
        }
        tops[x] = ty;
    }
}

static inline int fallen_row(int d, uint32_t grav_fp, int y_start) {
    return y_start + (int)(((uint32_t)(d * 2) * grav_fp) >> 16);
}

static int is_reachable(const uint8_t tops[6], int x, int x2, uint32_t grav_fp, int x_start, int y_start) {
    if (x == x_start && x2 == x_start) return tops[x_start] > 2;
    int lo = x < x2 ? x : x2;
    if (x_start < lo) lo = x_start;
    int hi = x > x2 ? x : x2;
    if (x_start > hi) hi = x_start;
    for (int cx = lo; cx <= hi; cx++) {
        int d = cx >= x_start ? cx - x_start : x_start - cx;
        if (tops[cx] <= fallen_row(d, grav_fp, y_start)) return 0;
    }
    if (x == x2) return 1;
    int dx = x >= x_start ? x - x_start : x_start - x;
    return tops[x2] > fallen_row(dx + 1, grav_fp, y_start);
}

static int place_pair(const uint8_t *b, const uint8_t tops[6],
                      uint8_t c_axis, uint8_t c_sat,
                      int x, int rot, int x2,
                      uint32_t grav_fp, int x_start, int y_start,
                      uint8_t *dst, int *out_s1, int *out_s2) {
    if (!is_reachable(tops, x, x2, grav_fp, x_start, y_start)) return 0;
    copy_board(b, dst);
    if (rot == 0 || rot == 2) {
        uint8_t bot_c = (rot == 0) ? c_axis : c_sat;
        uint8_t top_c = (rot == 0) ? c_sat : c_axis;
        int y1 = (int)tops[x] - 1;
        int i1 = y1 * 6 + x;
        dst[i1] = bot_c;
        *out_s1 = i1;
        if (y1 >= 1) {
            int i2 = (y1 - 1) * 6 + x;
            dst[i2] = top_c;
            *out_s2 = i2;
        } else {
            *out_s2 = -1;
        }
    } else {
        int i1 = ((int)tops[x] - 1) * 6 + x;
        int i2 = ((int)tops[x2] - 1) * 6 + x2;
        dst[i1] = c_axis;
        dst[i2] = c_sat;
        *out_s1 = i1;
        *out_s2 = i2;
    }
    return 1;
}

/* ============================================================================
 * 5. Tsu Chain Simulator (.text.hot -> stays 100% R3000A 4 KB I-cache resident)
 * ============================================================================ */
PSX_HOT static int bfs_group(const uint8_t *b, int start, uint8_t color,
                             uint32_t seen[3], uint8_t *q) {
    const uint8_t *col_of = g_sp.col_of;
    seen_set(seen, start);
    q[0] = (uint8_t)start;
    int qh = 0, qt = 1;
    while (qh < qt) {
        int c = q[qh++];
        int col = col_of[c];
        if (col > 0) {
            int n = c - 1;
            if (!seen_get(seen, n) && b[n] == color) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
        }
        if (col < 5) {
            int n = c + 1;
            if (!seen_get(seen, n) && b[n] == color) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
        }
        if (c >= VIS_START + 6) {
            int n = c - 6;
            if (!seen_get(seen, n) && b[n] == color) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
        }
        if (c < VIS_END - 6) {
            int n = c + 6;
            if (!seen_get(seen, n) && b[n] == color) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
        }
    }
    return qt;
}

PSX_HOT static void simulate(uint8_t *b, int s1, int s2, SimRes *res) {
    uint8_t *ff_queue = g_sp.ff_queue;
    uint8_t *ff_pop   = g_sp.ff_pop;
    uint32_t *seen    = g_sp.seen;
    const uint8_t *col_of = g_sp.col_of;
    int32_t chains = 0, total_score = 0, total_cleared = 0, oj_x2 = 0;

    for (;;) {
        seen[0] = 0; seen[1] = 0; seen[2] = 0;
        int pop_n = 0, grp_bonus = 0, color_mask = 0, color_cnt = 0;

        if (chains == 0 && s1 >= 0) {
            int seeds[2] = { s1, s2 };
            for (int si = 0; si < 2; si++) {
                int idx = seeds[si];
                if (idx < VIS_START || idx >= VIS_END) continue;
                uint8_t v = b[idx];
                if (v >= COLOR_MIN && v <= COLOR_MAX && !seen_get(seen, idx)) {
                    int qt = bfs_group(b, idx, v, seen, ff_queue);
                    if (qt >= POP_THRESH) {
                        for (int k = 0; k < qt; k++) ff_pop[pop_n++] = ff_queue[k];
                        grp_bonus += (qt >= 11) ? 10 : GROUP_BONUS[qt];
                        uint32_t bit = 1u << (v - COLOR_MIN);
                        if ((color_mask & (int)bit) == 0) {
                            color_mask |= (int)bit;
                            color_cnt++;
                        }
                    }
                }
            }
        } else {
            for (int i = VIS_START; i < VIS_END; i++) {
                uint8_t v = b[i];
                if (v >= COLOR_MIN && v <= COLOR_MAX && !seen_get(seen, i)) {
                    int qt = bfs_group(b, i, v, seen, ff_queue);
                    if (qt >= POP_THRESH) {
                        for (int k = 0; k < qt; k++) ff_pop[pop_n++] = ff_queue[k];
                        grp_bonus += (qt >= 11) ? 10 : GROUP_BONUS[qt];
                        uint32_t bit = 1u << (v - COLOR_MIN);
                        if ((color_mask & (int)bit) == 0) {
                            color_mask |= (int)bit;
                            color_cnt++;
                        }
                    }
                }
            }
        }

        if (pop_n == 0) break;

        chains++;
        int cp = (chains <= 19) ? CHAIN_POWER[chains - 1] : 512;
        int cb = (color_cnt <= 5) ? COLOR_BONUS[color_cnt - 1] : 24;
        int mult = cp + cb + grp_bonus;
        if (mult < 1) mult = 1;
        total_score += pop_n * 10 * mult;
        total_cleared += pop_n;

        for (int k = 0; k < pop_n; k++) b[ff_pop[k]] = 0;
        for (int k = 0; k < pop_n; k++) {
            int c = ff_pop[k];
            int col = col_of[c];
            if (col > 0) {
                uint8_t nv = b[c - 1];
                if (nv == OJAMA) { b[c - 1] = 0; oj_x2 += 2; }
                else if (nv == HARD_PUYO) { b[c - 1] = OJAMA; oj_x2 += 1; }
            }
            if (col < 5) {
                uint8_t nv = b[c + 1];
                if (nv == OJAMA) { b[c + 1] = 0; oj_x2 += 2; }
                else if (nv == HARD_PUYO) { b[c + 1] = OJAMA; oj_x2 += 1; }
            }
            if (c >= VIS_START + 6) {
                uint8_t nv = b[c - 6];
                if (nv == OJAMA) { b[c - 6] = 0; oj_x2 += 2; }
                else if (nv == HARD_PUYO) { b[c - 6] = OJAMA; oj_x2 += 1; }
            }
            if (c < VIS_END - 6) {
                uint8_t nv = b[c + 6];
                if (nv == OJAMA) { b[c + 6] = 0; oj_x2 += 2; }
                else if (nv == HARD_PUYO) { b[c + 6] = OJAMA; oj_x2 += 1; }
            }
        }

        /* Gravity down each column (including ghost rows 0..1) */
        for (int x = 0; x < 6; x++) {
            int w = 13;
            for (int r = 13; r >= 0; r--) {
                uint8_t v = b[r * 6 + x];
                if (v != 0) {
                    if (w != r) {
                        b[w * 6 + x] = v;
                        b[r * 6 + x] = 0;
                    }
                    w--;
                }
            }
        }
    }

    uint8_t all_clear = 0;
    if (chains > 0) {
        all_clear = 1;
        for (int i = VIS_START; i < VIS_END; i++) {
            if (b[i] != 0) { all_clear = 0; break; }
        }
    }

    res->chains = chains;
    res->score = total_score;
    res->cleared = total_cleared;
    res->oj_x2 = oj_x2;
    res->all_clear = all_clear;
}

/* ============================================================================
 * 6. Board Evaluator & Tactical Scoring (Exact Fixed-Point Parity)
 * ============================================================================ */
static int probe_count_adj(const uint8_t *b, uint8_t col_v,
                           uint32_t seen[3], uint8_t *q, int qt) {
    const uint8_t *col_of = g_sp.col_of;
    int qh = 0;
    while (qh < qt) {
        int c = q[qh++];
        int col = col_of[c];
        if (col > 0) {
            int n = c - 1;
            if (!seen_get(seen, n) && b[n] == col_v) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
        }
        if (col < 5) {
            int n = c + 1;
            if (!seen_get(seen, n) && b[n] == col_v) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
        }
        if (c >= VIS_START + 6) {
            int n = c - 6;
            if (!seen_get(seen, n) && b[n] == col_v) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
        }
        if (c < VIS_END - 6) {
            int n = c + 6;
            if (!seen_get(seen, n) && b[n] == col_v) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
        }
    }
    return qt;
}

static __attribute__((noinline)) int32_t eval_chain_potential(const uint8_t *b, const uint8_t tops[6],
                                    int32_t *out_best_ch) {
    int32_t best_pot = 0, best_ch = 0;
    uint8_t *q = g_sp.pot_q; /* zero-wait-state Scratchpad SRAM */

    for (int x = 0; x < 6; x++) {
        int ty = tops[x];
        if (ty < 3) continue;
        int y = ty - 1;
        int idx = y * 6 + x;

        uint8_t cands[3];
        int n_cand = 0;
        uint8_t adj[3];
        adj[0] = (y < 13) ? b[idx + 6] : 0;
        adj[1] = (x > 0)  ? b[idx - 1] : 0;
        adj[2] = (x < 5)  ? b[idx + 1] : 0;
        for (int a = 0; a < 3; a++) {
            uint8_t v = adj[a];
            if (v >= COLOR_MIN && v <= COLOR_MAX) {
                int dup = 0;
                for (int k = 0; k < n_cand; k++) if (cands[k] == v) { dup = 1; break; }
                if (!dup) cands[n_cand++] = v;
            }
        }

        for (int ci = 0; ci < n_cand; ci++) {
            uint8_t col_v = cands[ci];
            uint32_t *seen = g_sp.pot_seen;
            seen[0] = 0; seen[1] = 0; seen[2] = 0;
            int qt = 0;
            seen_set(seen, idx);
            if (y < 13 && b[idx + 6] == col_v) { seen_set(seen, idx + 6); q[qt++] = (uint8_t)(idx + 6); }
            if (x > 0  && b[idx - 1] == col_v) { seen_set(seen, idx - 1); q[qt++] = (uint8_t)(idx - 1); }
            if (x < 5  && b[idx + 1] == col_v) { seen_set(seen, idx + 1); q[qt++] = (uint8_t)(idx + 1); }
            int adj1 = probe_count_adj(b, col_v, seen, q, qt);

            int cost = 0;
            SimRes sr;
            sr.chains = 0;
            sr.score = 0;

            if (1 + adj1 >= POP_THRESH) {
                copy_board(b, g_sp.probe);
                g_sp.probe[idx] = col_v;
                simulate(g_sp.probe, idx, -1, &sr);
                cost = 1;
            } else if (y >= 3) {
                int idx2 = idx - 6;
                int qt2 = adj1;
                seen_set(seen, idx2);
                if (x > 0 && b[idx2 - 1] == col_v && !seen_get(seen, idx2 - 1)) {
                    seen_set(seen, idx2 - 1); q[qt2++] = (uint8_t)(idx2 - 1);
                }
                if (x < 5 && b[idx2 + 1] == col_v && !seen_get(seen, idx2 + 1)) {
                    seen_set(seen, idx2 + 1); q[qt2++] = (uint8_t)(idx2 + 1);
                }
                int adj12 = (qt2 > adj1) ? probe_count_adj(b, col_v, seen, q, qt2) : adj1;
                if (2 + adj12 >= POP_THRESH) {
                    copy_board(b, g_sp.probe);
                    g_sp.probe[idx] = col_v;
                    g_sp.probe[idx2] = col_v;
                    simulate(g_sp.probe, idx, -1, &sr);
                    cost = 2;
                }
            }

            if (sr.chains > 0) {
                int32_t base = sr.chains * sr.chains * 680 + (sr.score * 65) / 1000;
                int32_t pot = (cost == 1) ? (base * 29) / 20 : (base * 17) / 20;
                if (pot > best_pot) {
                    best_pot = pot;
                    best_ch = sr.chains;
                }
            }
        }
    }

    *out_best_ch = best_ch;
    return best_pot;
}

PSX_HOT static int32_t eval_board(const uint8_t *b, const BotCtx *ctx, int do_potential) {
    if (b[DEATH_CELL] != 0) return -1000000;

    uint8_t *tops = g_sp.tops_tmp;
    int h[6];
    get_tops(b, tops);
    int total_cells = 0;
    for (int x = 0; x < 6; x++) {
        h[x] = 14 - (int)tops[x];
        total_cells += h[x];
    }

    int32_t score = 0;
    if (h[2] >= 11) score -= 40000;
    else if (h[2] >= 10) score -= 12000;
    else if (h[2] >= 9)  score -= 3500;
    else if (h[2] >= 8)  score -= 1200;
    else if (h[2] >= 7)  score -= 350;

    if (h[1] >= 11) score -= 6000; else if (h[1] >= 10) score -= 1500;
    if (h[3] >= 11) score -= 6000; else if (h[3] >= 10) score -= 1500;

    int32_t avg60 = total_cells * 10;
    for (int x = 0; x < 6; x++) {
        int32_t diff60 = h[x] * 60 - avg60 - IDEAL_OFF60[x];
        score -= (diff60 * diff60 * 28) / 3600;
        if (x < 5) {
            int step = h[x] - h[x + 1];
            if (step < 0) step = -step;
            if (step > 2) {
                int s2 = step - 2;
                score -= s2 * s2 * 35;
            }
        }
        if (h[x] >= 12) score -= 2500;
        else if (h[x] >= 11) score -= 700;
    }

    int32_t adj_pairs = 0, triples = 0, buried_singles = 0, ojama_x10 = 0, dig_bonus = 0;
    uint32_t *seen = g_sp.seen;
    seen[0] = 0; seen[1] = 0; seen[2] = 0;
    uint8_t *q = g_sp.ff_queue;
    const uint8_t *col_of = g_sp.col_of;

    for (int x = 0; x < 6; x++) {
        int y0 = tops[x] < 2 ? 2 : (int)tops[x];
        for (int y = y0; y < 14; y++) {
            int i = y * 6 + x;
            uint8_t v = b[i];
            if (v == OJAMA) {
                ojama_x10 += 10;
            } else if (v == HARD_PUYO) {
                ojama_x10 += 16;
            } else if (v >= COLOR_MIN && v <= COLOR_MAX && !seen_get(seen, i)) {
                seen_set(seen, i);
                q[0] = (uint8_t)i;
                int qh = 0, qt = 1, has_surface = 0, touches_ojama = 0;
                while (qh < qt) {
                    int c = q[qh++];
                    if (c >= VIS_START + 6 && b[c - 6] == 0) has_surface = 1;
                    int col = col_of[c];
                    if (col > 0) {
                        int n = c - 1; uint8_t nv = b[n];
                        if (nv == OJAMA || nv == HARD_PUYO) touches_ojama++;
                        else if (nv == v && !seen_get(seen, n)) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
                    }
                    if (col < 5) {
                        int n = c + 1; uint8_t nv = b[n];
                        if (nv == OJAMA || nv == HARD_PUYO) touches_ojama++;
                        else if (nv == v && !seen_get(seen, n)) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
                    }
                    if (c >= VIS_START + 6) {
                        int n = c - 6; uint8_t nv = b[n];
                        if (nv == OJAMA || nv == HARD_PUYO) touches_ojama++;
                        else if (nv == v && !seen_get(seen, n)) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
                    }
                    if (c < VIS_END - 6) {
                        int n = c + 6; uint8_t nv = b[n];
                        if (nv == OJAMA || nv == HARD_PUYO) touches_ojama++;
                        else if (nv == v && !seen_get(seen, n)) { seen_set(seen, n); q[qt++] = (uint8_t)n; }
                    }
                }
                if (qt == 2) {
                    adj_pairs++;
                    if (has_surface && touches_ojama > 0) {
                        dig_bonus += 90 + touches_ojama * 40;
                    }
                } else if (qt == 3) {
                    triples++;
                    if (has_surface) {
                        score += 95;
                        if (touches_ojama > 0) dig_bonus += 240 + touches_ojama * 90;
                    }
                } else if (qt == 1 && !has_surface) {
                    buried_singles++;
                }
            }
        }
    }

    score += adj_pairs * 110 + triples * 280 - buried_singles * 65 - ojama_x10 * 28;
    if (ctx->crisis || ojama_x10 >= 30) {
        score += ctx->crisis ? (dig_bonus * 8) / 5 : dig_bonus;
    }
    if (ctx->crisis || total_cells >= 34) {
        score -= total_cells * (ctx->crisis ? 130 : 75);
    }

    if (do_potential) {
        int32_t pot_ch = 0;
        int32_t pot = eval_chain_potential(b, tops, &pot_ch);
        score += ctx->crisis ? (pot * 11) / 20 : pot;
        if (pot_ch >= 5 && !ctx->crisis) score += 1400;
    }

    return score;
}

static int32_t score_chain_event(const SimRes *sr, const BotCtx *ctx, int ply) {
    int32_t chains = sr->chains;
    if (chains == 0) return 0;

    int32_t ch_score = sr->score;
    int32_t cleared = sr->cleared;
    int32_t oj_x2 = sr->oj_x2;
    int32_t val = sr->all_clear ? 28000 : 0;
    int lethal = (ch_score >= (ctx->cpu_free + 6) * DIVISOR);

    if (ctx->crisis) {
        val += (ch_score * 29) / 20 + chains * 2600 + cleared * 180 + (oj_x2 * 750);
        if (ctx->incoming > 0 && ch_score >= ctx->incoming * DIVISOR) val += 5500;
        if (lethal) val += 12000;
    } else if (ctx->need_exp > 0 && ctx->p1_cells < 36) {
        if (chains == 1) {
            val += -550 + oj_x2 * 240;
        } else if (chains == 2) {
            val += -150 + oj_x2 * 325 + (ctx->p1_cells >= 32 ? 1200 : 0);
        } else if (chains == 3) {
            if (lethal && ch_score >= ctx->need_exp) {
                val += 18000 + (ch_score * 4) / 5;
            } else if (ctx->p1_cells >= 28) {
                val += 4500 + (ch_score * 13) / 20 + oj_x2 * 375;
            } else {
                val += 1400 + (ch_score * 7) / 20 + oj_x2 * 325;
            }
        } else if (chains == 4) {
            val += 9000 + (ch_score * 9) / 10 + oj_x2 * 400;
        } else {
            val += 20000 + chains * 4500 + (ch_score * 23) / 20 + oj_x2 * 425;
        }
        if (lethal && chains >= 4) val += 8000;
    } else {
        if (lethal && chains >= 2) {
            val += 24000 + (ch_score * 17) / 20;
        } else if (chains == 1) {
            val += (ctx->p1_cells >= 34 ? 400 : -350) + oj_x2 * 250;
        } else if (chains == 2) {
            val += (ctx->p1_cells >= 26 ? 1600 : 300) + (ch_score * 9) / 20 + oj_x2 * 300;
        } else if (chains == 3) {
            val += 5500 + (ch_score * 4) / 5 + oj_x2 * 350;
        } else {
            val += 14000 + chains * 4000 + (ch_score * 21) / 20 + oj_x2 * 400;
        }
    }

    if (ply == 2) val = (val * 23) / 25;
    else if (ply == 3) val = (val * 21) / 25;
    return val;
}

static void drop_garbage(uint8_t *b, int n) {
    if (n <= 0) return;
    if (n > 30) n = 30;
    int per = n / 6;
    int rest = n - per * 6;
    for (int k = 0; k < 6; k++) {
        int x = DROP_ORDER[k];
        int cnt = per + (k < rest ? 1 : 0);
        int y = 13;
        while (y >= 0 && b[y * 6 + x] != 0) y--;
        for (int j = 0; j < cnt; j++) {
            if (y < 0) break;
            b[y * 6 + x] = OJAMA;
            y--;
        }
    }
}

static inline int residual(const BotCtx *ctx, int32_t sc1) {
    int32_t t = ctx->threat;
    if (t <= 0) return 0;
    int32_t r = t - (sc1 / DIVISOR);
    return r > 0 ? r : 0;
}

/* ============================================================================
 * 7. Incremental Resumable 3-Ply Beam Search (1 Move / 1 Beam Node per Slice)
 * ============================================================================ */
static uint8_t half_turn_ccw(int x) {
    return (uint8_t)(x == 5 || (x > 0 && g_sp.tops0[x - 1] > g_sp.tops0[x + 1]));
}

static void search_begin(void) {
    init_scratch_tables();
    get_tops(g_sp.board0, g_sp.tops0);
    g_bot.n_m1 = (g_bot.c1 == g_bot.c2) ? 11 : 22;
    g_bot.n_m2 = (g_bot.n1 == g_bot.n2) ? 11 : 22;
    g_bot.n_m3 = (g_bot.d1 == g_bot.d2) ? 11 : 22;
    g_bot.has_best = 0;
    g_bot.any_valid = 0;
    g_bot.best_val = SCORE_MIN;
    g_bot.beam_n = 0;
    g_bot.beam_limit = 0;
    g_bot.step_idx = 0;
    g_bot.sub_idx = 0;
    g_bot.has_b2 = 0;
    g_master.search_phase = PHASE_PLY12;
}

static void finalize_plan(void) {
    Move m;
    if (g_bot.has_best) {
        m = g_bot.best_move;
    } else {
        int best_y = -1;
        m.x = g_bot.ctx.x_start; m.rot = 0; m.x2 = g_bot.ctx.x_start; m._pad = 0;
        for (int i = 0; i < g_bot.n_m1; i++) {
            const Move *cm = &ALL_MOVES[i];
            if (is_reachable(g_sp.tops0, cm->x, cm->x2, g_bot.ctx.grav_fp, g_bot.ctx.x_start, g_bot.ctx.y_start)
                && (int)g_sp.tops0[cm->x] > best_y) {
                best_y = g_sp.tops0[cm->x];
                m = *cm;
            }
        }
    }
    g_bot.plan_x = m.x;
    g_bot.plan_rot = m.rot;
    g_bot.plan_ccw = half_turn_ccw(m.x);
}

/* Slice worker A: fine-grained Ply-1/Ply-2 slice (<= 11 Ply-2 moves per slice -> <1 ms) */
static void search_ply12_slice(void) {
    const BotCtx *ctx = &g_bot.ctx;
    int i1 = (int)g_bot.step_idx;
    const Move m1 = ALL_MOVES[i1];

    if (g_bot.sub_idx == 0) {
        int s1a, s1b;
        if (!place_pair(g_sp.board0, g_sp.tops0, g_bot.c1, g_bot.c2,
                        m1.x, m1.rot, m1.x2, ctx->grav_fp, ctx->x_start, ctx->y_start,
                        g_sp.b1, &s1a, &s1b)) {
            g_bot.step_idx++;
            return;
        }
        SimRes sr1;
        simulate(g_sp.b1, s1a, s1b, &sr1);
        if (ctx->threat > 0) drop_garbage(g_sp.b1, residual(ctx, sr1.score));
        if (g_sp.b1[DEATH_CELL] != 0) {
            g_bot.step_idx++;
            return;
        }

        int32_t ev1 = score_chain_event(&sr1, ctx, 1);
        if (sr1.chains >= 4 || sr1.all_clear || (ctx->crisis && sr1.chains >= 2)
            || (sr1.chains >= 2 && sr1.score >= (ctx->cpu_free + 6) * DIVISOR)) {
            int32_t v1 = ev1 + eval_board(g_sp.b1, ctx, 0);
            if (!g_bot.has_best || v1 > g_bot.best_val) {
                g_bot.best_val = v1;
                g_bot.best_move = m1;
                g_bot.has_best = 1;
            }
        }

        get_tops(g_sp.b1, g_sp.tops1);
        g_bot.cur_ev1 = ev1;
        g_bot.cur_best_q2 = SCORE_MIN;
        g_bot.cur_best_ev12 = 0;
        g_bot.has_b2 = 0;
    }

    int end_i2 = (int)g_bot.sub_idx + 11;
    if (end_i2 > (int)g_bot.n_m2) end_i2 = (int)g_bot.n_m2;
    for (int i2 = (int)g_bot.sub_idx; i2 < end_i2; i2++) {
        const Move m2 = ALL_MOVES[i2];
        int s2a, s2b;
        if (!place_pair(g_sp.b1, g_sp.tops1, g_bot.n1, g_bot.n2,
                        m2.x, m2.rot, m2.x2, ctx->grav_fp, 2, 2,
                        g_sp.b2, &s2a, &s2b)) {
            continue;
        }
        SimRes sr2;
        simulate(g_sp.b2, s2a, s2b, &sr2);
        if (g_sp.b2[DEATH_CELL] != 0) continue;
        int32_t ev2 = g_bot.cur_ev1 + score_chain_event(&sr2, ctx, 2);
        int32_t q2 = ev2 + eval_board(g_sp.b2, ctx, 0);
        if (!g_bot.has_b2 || q2 > g_bot.cur_best_q2) {
            g_bot.cur_best_q2 = q2;
            g_bot.cur_best_ev12 = ev2;
            copy_board(g_sp.b2, g_sp.best_b2);
            g_bot.has_b2 = 1;
        }
    }
    g_bot.sub_idx = (uint8_t)end_i2;
    if (g_bot.sub_idx < g_bot.n_m2) return;

    if (g_bot.has_b2) {
        int32_t v2 = g_bot.cur_best_ev12 + eval_board(g_sp.best_b2, ctx, 1);
        if (!g_bot.has_best || v2 > g_bot.best_val) {
            g_bot.best_val = v2;
            g_bot.best_move = m1;
            g_bot.has_best = 1;
        }
        BeamNode *bn = &g_bot.beam[g_bot.beam_n];
        g_bot.beam_order[g_bot.beam_n] = g_bot.beam_n;
        g_bot.beam_n++;
        bn->rank = v2;
        bn->ev12 = g_bot.cur_best_ev12;
        bn->m1 = m1;
        copy_board(g_sp.best_b2, bn->b2);
    }
    g_bot.sub_idx = 0;
    g_bot.step_idx++;
}

/* Slice worker B: sort beam and publish anytime Ply-2 move */
static void search_sort_beam(void) {
    const BotCtx *ctx = &g_bot.ctx;
    for (int i = 1; i < g_bot.beam_n; i++) {
        uint8_t key = g_bot.beam_order[i];
        int32_t krank = g_bot.beam[key].rank;
        int j = i - 1;
        while (j >= 0 && g_bot.beam[g_bot.beam_order[j]].rank < krank) {
            g_bot.beam_order[j + 1] = g_bot.beam_order[j];
            j--;
        }
        g_bot.beam_order[j + 1] = key;
    }

    int cap = ctx->crisis ? 10 : MAX_BEAM;
    if (ctx->grav_fp >= 0x8000u && cap > 4) cap = 4;
    else if (ctx->grav_fp >= 0x4000u && cap > 6) cap = 6;
    if (cap > g_bot.beam_n) cap = g_bot.beam_n;
    g_bot.beam_limit = (uint8_t)cap;

    if (g_bot.has_best) {
        g_bot.any_x = g_bot.best_move.x;
        g_bot.any_rot = g_bot.best_move.rot;
        g_bot.any_ccw = half_turn_ccw(g_bot.best_move.x);
        g_bot.any_valid = 1;
    }
}

/* Slice worker C: fine-grained Ply-3 slice (2 moves/slice when do_pot, 6 otherwise -> <1 ms) */
static void search_ply3_slice(void) {
    const BotCtx *ctx = &g_bot.ctx;
    int bi = (int)g_bot.step_idx;
    const BeamNode *node = &g_bot.beam[g_bot.beam_order[bi]];
    if (g_bot.sub_idx == 0) {
        /* Stream 84 B board from Main RAM into zero-wait-state Scratchpad once per beam node */
        copy_board(node->b2, g_sp.b1);
        get_tops(g_sp.b1, g_sp.tops1);
    }

    int batch = (bi < 6) ? 2 : 6;
    int end_i3 = (int)g_bot.sub_idx + batch;
    if (end_i3 > (int)g_bot.n_m3) end_i3 = (int)g_bot.n_m3;
    for (int i3 = (int)g_bot.sub_idx; i3 < end_i3; i3++) {
        const Move m3 = ALL_MOVES[i3];
        int s3a, s3b;
        if (!place_pair(g_sp.b1, g_sp.tops1, g_bot.d1, g_bot.d2,
                        m3.x, m3.rot, m3.x2, ctx->grav_fp, 2, 2,
                        g_sp.b2, &s3a, &s3b)) {
            continue;
        }
        SimRes sr3;
        simulate(g_sp.b2, s3a, s3b, &sr3);
        if (g_sp.b2[DEATH_CELL] != 0) continue;
        int32_t ev3 = node->ev12 + score_chain_event(&sr3, ctx, 3);
        int do_pot = (bi < 6 || sr3.chains >= 3);
        int32_t v3 = ev3 + eval_board(g_sp.b2, ctx, do_pot);
        if (!g_bot.has_best || v3 > g_bot.best_val) {
            g_bot.best_val = v3;
            g_bot.best_move = node->m1;
            g_bot.has_best = 1;
        }
    }
    g_bot.sub_idx = (uint8_t)end_i3;
    if (g_bot.sub_idx >= g_bot.n_m3) {
        g_bot.sub_idx = 0;
        g_bot.step_idx++;
    }
}

/* Execute exactly ONE incremental search slice. Returns 1 if more slices remain, 0 when done. */
static int bot_search_step_core(void) {
    uint8_t ph = g_master.search_phase;
    if (ph == PHASE_PLY12) {
        if (g_bot.step_idx < g_bot.n_m1) {
            search_ply12_slice();
        }
        if (g_bot.step_idx >= g_bot.n_m1) {
            g_bot.sub_idx = 0;
            g_master.search_phase = PHASE_SORT;
        }
        return 1;
    }
    if (ph == PHASE_SORT) {
        search_sort_beam();
        g_bot.step_idx = 0;
        g_bot.sub_idx = 0;
        if (g_bot.beam_limit > 0) {
            g_master.search_phase = PHASE_PLY3;
            return 1;
        }
        finalize_plan();
        g_master.search_phase = PHASE_DONE;
        return 0;
    }
    if (ph == PHASE_PLY3) {
        if (g_bot.step_idx < g_bot.beam_limit) {
            search_ply3_slice();
        }
        if (g_bot.step_idx >= g_bot.beam_limit) {
            finalize_plan();
            g_master.search_phase = PHASE_DONE;
            return 0;
        }
        return 1;
    }
    return 0;
}

/* ============================================================================
 * 8. Move-First Tap Controller (Exact Port of puyo_ai.lua pad_step)
 * ============================================================================ */
static uint16_t pad_step(int x, int rot, uint32_t y_fp) {
    if (g_master.pad_release) {
        g_master.pad_release = 0;
        if (g_master.pad_tries == 1 && !g_master.replanned && y_fp > g_master.y0_fp) {
            g_master.grav_fp = y_fp - g_master.y0_fp;
        }
        return 0;
    }
    int diff = (g_master.plan_rot - rot) & 3;
    int pinned = (rot == 1 && x == 4 && g_master.plan_x > x)
              || (rot == 3 && x == 1 && g_master.plan_x < x);
    uint16_t act = 0;
    if (x != g_master.plan_x && g_master.pad_tries < 12 && !pinned) {
        act = (x > g_master.plan_x) ? PAD_LEFT : PAD_RIGHT;
    } else if (diff != 0 && g_master.pad_tries < 16) {
        act = (diff == 3 || (diff == 2 && g_master.plan_ccw)) ? PAD_CCW : PAD_CW;
    }
    if (act != 0) {
        g_master.pad_release = 1;
        g_master.pad_tries++;
        g_master.y0_fp = y_fp;
        return act;
    }
    return PAD_DOWN;
}

/* ============================================================================
 * 9. PlayStation 1 Integration (Scratchpad Stack + VSync Idle Scheduler + Hooks)
 * ============================================================================ */
#ifndef HOST_TEST

static void reset_run_state(void) {
    g_master.search_phase = PHASE_IDLE;
    g_master.last_count = 0xFFFFu;
    g_master.last_task = 0;
    g_master.last_sat = 0;
    g_master.last_player = 0;
    g_master.last_y_fp = 0;
    g_master.grav_fp = 0;
    g_master.plan_valid = 0;
    g_master.pad_release = 0;
    g_master.pad_tries = 0;
    g_master.replanned = 0;
    g_master.plan_h2 = 0;
    g_master.sched.slices_total = 0;
    g_master.sched.max_scanline = 0;
    g_master.sched.deadline_hits = 0;
    g_master.sched.idle_calls = 0;
}

/* Hook 1: Replaces sfx_play(0x52) at 0x80050150 in card_confirm.
 * CARD_SET (0x800B1518) == 0 is the 1P 3-card screen (Practice/Normal/Tsuu);
 * CARD_SET == 3 is the Practice course sub-screen (Beginner/Skilled/Graduate) -> keep active! */
void bot_on_card_confirm(uint32_t sfx_id) {
    if (PUYO_CARD_SET != 0u) {
        puyo_sfx_play(sfx_id);
        return;
    }
    uint16_t held = PUYO_PAD_SWAP ? PUYO_P2_HELD : PUYO_P1_HELD;
    uint16_t edge = PUYO_PAD_SWAP ? PUYO_P2_EDGE : PUYO_P1_EDGE;

    if ((held & PAD_UP) && (edge & PAD_START)) {
        reset_run_state();
        g_master.active = 1;
        puyo_sfx_play(PUYO_SFX_BOT_UNLOCK);
    } else {
        g_master.active = 0;
        reset_run_state();
        puyo_sfx_play(sfx_id);
    }
}

/* Hook 2: Called on State 0x01 Attract entry (0x80047464) to deactivate the bot cleanly. */
void bot_on_attract(void) {
    g_master.active = 0;
    reset_run_state();
}

/* Hook 3: Called from pair_input (0x80033D48) when is_cpu_controlled(task) == 0. */
void bot_on_pair_input(uint32_t task_addr) {
    if (!g_master.active) return;
    if (PUYO_MODE_MAIN != 0u) return;  /* strictly 1P mode (Practice / Normal / Tsuu) */

    const volatile PuyoPairTask *t = (const volatile PuyoPairTask *)task_addr;
    if (t->player_id != 0u) return;    /* strictly Player 1 */

    uint16_t x = t->x;
    uint8_t rot = t->rot;
    if (x > 5u) {
        g_master.plan_valid = 0;
        g_master.search_phase = PHASE_IDLE;
        g_master.last_task = 0;
        return;
    }

    uint16_t y_int = t->y_int;
    uint32_t y_fp = ((uint32_t)y_int << 16) | (uint32_t)t->y_frac;
    uint32_t player_addr = t->player_addr;
    uint32_t sat_addr    = t->sat_addr;
    if (player_addr < 0x800B0000u || player_addr >= 0x800C0000u || sat_addr < 0x800B0000u || sat_addr >= 0x800C0000u) {
        return;
    }
    const volatile PuyoPlayerTask *pl = (const volatile PuyoPlayerTask *)player_addr;
    const volatile PuyoPairTask *sat  = (const volatile PuyoPairTask *)sat_addr;

    if (player_addr != g_master.last_player) {
        g_master.last_player = player_addr;
        g_master.grav_fp = 0;
        g_master.last_count = 0xFFFFu;
        g_master.last_task = 0;
        g_master.last_sat = 0;
        g_master.last_y_fp = 0;
    }

    int32_t incoming = (int32_t)pl->drop_garbage + (int32_t)pl->queued_garbage;
    uint16_t pcount = PUYO_PIECE_COUNT;

    int is_new_piece = (pcount != g_master.last_count)
                    || (task_addr != g_master.last_task)
                    || (sat_addr != g_master.last_sat)
                    || (y_fp == 0x00020000u && g_master.last_y_fp > 0x00020000u && x == 2u && rot == 0u);
    int is_replan = (!is_new_piece && g_master.plan_valid && !g_master.replanned
                     && y_int <= 5u && incoming >= g_master.planned_incoming + 4);

    if (is_new_piece || is_replan) {
        uint8_t cpu_b[CELLS] PSX_ALIGN4;
        int p1_cells  = puyo_read_board(PUYO_P1_BOARD, g_sp.board0);
        int cpu_cells = puyo_read_board(PUYO_CPU_BOARD, cpu_b);

        if (p1_cells == 0 && cpu_cells == 0) {
            g_master.grav_fp = 0;
        }

        int h2 = 0;
        for (int y = 0; y < 14; y++) {
            if (g_sp.board0[y * 6 + 2] != 0) { h2 = 14 - y; break; }
        }

        int32_t need_exp = 0;
        if (PUYO_MODE_SUB == 1u) { /* Normal mode: Climb floors 1-5 */
            uint32_t exp = PUYO_EXP;
            uint32_t nx  = PUYO_NEXT_EXP;
            if (nx < 900000u && nx > exp) need_exp = (int32_t)(nx - exp);
        }

        g_bot.c1 = (uint8_t)(t->color + COLOR_MIN);
        g_bot.c2 = (uint8_t)(sat->color + COLOR_MIN);
        g_bot.n1 = (uint8_t)(PUYO_NEXT_Q[0] + COLOR_MIN);
        g_bot.n2 = (uint8_t)(PUYO_NEXT_Q[1] + COLOR_MIN);
        g_bot.d1 = (uint8_t)(PUYO_NEXT_Q[2] + COLOR_MIN);
        g_bot.d2 = (uint8_t)(PUYO_NEXT_Q[3] + COLOR_MIN);

        /* Reserve 2 frames of cooperative VSync-idle search latency in y_start under high gravity */
        uint32_t y_eff = (y_fp + 2u * g_master.grav_fp) >> 16;
        if (y_eff < 2u) y_eff = 2u;
        if (y_eff > 13u) y_eff = 13u;

        g_bot.ctx.incoming = incoming;
        g_bot.ctx.threat   = incoming > 0 ? incoming : 0;
        g_bot.ctx.p1_cells = p1_cells;
        g_bot.ctx.cpu_free = 72 - cpu_cells;
        g_bot.ctx.need_exp = need_exp;
        g_bot.ctx.grav_fp  = g_master.grav_fp;
        g_bot.ctx.x_start  = is_replan ? (uint8_t)x : 2u;
        g_bot.ctx.y_start  = (uint8_t)y_eff;
        g_bot.ctx.crisis   = (uint8_t)(incoming >= 4 || p1_cells >= 36 || h2 >= 8);

        g_master.last_count = pcount;
        g_master.last_task = task_addr;
        g_master.last_sat = sat_addr;
        g_master.planned_incoming = incoming;
        g_master.replanned = (uint8_t)(is_replan ? 1 : 0);
        g_master.plan_h2 = (uint8_t)h2;
        g_master.pad_release = 0;
        g_master.pad_tries = 0;
        g_master.plan_valid = 0;

        /* Queue incremental search for VSync-idle slices (0% active-phase search load!) */
        search_begin();
    }

    g_master.last_y_fp = y_fp;

    if (!g_master.plan_valid) {
        if (g_master.search_phase == PHASE_DONE) {
            g_master.plan_x   = g_bot.plan_x;
            g_master.plan_rot = g_bot.plan_rot;
            g_master.plan_ccw = g_bot.plan_ccw;
            g_master.plan_valid = 1;
            g_master.search_phase = PHASE_IDLE;
        } else if ((y_int >= 5u || (int)y_int + 2 >= 14 - (int)g_master.plan_h2)
                   && g_bot.any_valid) {
            g_master.plan_x   = g_bot.any_x;
            g_master.plan_rot = g_bot.any_rot;
            g_master.plan_ccw = g_bot.any_ccw;
            g_master.plan_valid = 1;
            g_master.search_phase = PHASE_IDLE;
        }
    }

    uint16_t btn = 0;
    if (g_master.plan_valid) {
        btn = pad_step((int)x, (int)rot, y_fp);
    }
    /* Match 0x80068944 (cpu_ai_input): write active-high virtual pad word to edge, held, rep */
    PUYO_ACT_EDGE = btn;
    PUYO_ACT_HELD = btn;
    PUYO_ACT_REP  = btn;
}

/* Hook 4: Called at frame_render -> DrawSync(0) (0x800733F4) before VSync(0).
 * Runs incremental Scratchpad search slices in parallel with GPU DMA, stopping strictly
 * ahead of VBlank via Hardware Root Counter 1 (HBlank scanlines). */
void bot_on_frame_idle(void) {
    if (!g_master.active) return;
    uint8_t ph = g_master.search_phase;
    if (ph == PHASE_IDLE || ph == PHASE_DONE) return;
    ps1_sched_run_idle(bot_search_step_core, &g_master.sched);
}

/* Fixed 24-byte entry table at 0x801F4000 (.text.entry) */
__attribute__((section(".text.entry"), used))
const uintptr_t _bot_entry_table[6] = {
    (uintptr_t)bot_on_card_confirm,   /* 0x801F4000 */
    (uintptr_t)bot_on_attract,        /* 0x801F4004 */
    (uintptr_t)bot_on_pair_input,     /* 0x801F4008 */
    (uintptr_t)bot_on_frame_idle,     /* 0x801F400C */
    (uintptr_t)&g_master,             /* 0x801F4010 */
    (uintptr_t)0x50533142u,           /* 0x801F4014 ('PS1B' magic) */
};

#else
/* ============================================================================
 * 10. Host Self-Test & Parity Harness (-DHOST_TEST)
 * ============================================================================ */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void empty_board(uint8_t b[CELLS]) { memset(b, 0, CELLS); }
static void put_cell(uint8_t b[CELLS], int x, int y, uint8_t v) { b[y * 6 + x] = v; }

static void search_full(const uint8_t *board,
                        uint8_t c1, uint8_t c2, uint8_t n1, uint8_t n2, uint8_t d1, uint8_t d2,
                        const BotCtx *ctx) {
    copy_board(board, g_sp.board0);
    g_bot.ctx = *ctx;
    g_bot.c1 = c1; g_bot.c2 = c2;
    g_bot.n1 = n1; g_bot.n2 = n2;
    g_bot.d1 = d1; g_bot.d2 = d2;
    search_begin();
    int steps = 0;
    while (bot_search_step_core()) {
        if (++steps > 256) { fprintf(stderr, "FAIL: search_full exceeded 256 slices\n"); exit(1); }
    }
}

static void run_selftest(void) {
    uint8_t b[CELLS] PSX_ALIGN4;
    SimRes sr;
    init_scratch_tables();

    /* 1) 2-chain cascade + ojama clear + hard-puyo downgrade + All Clear */
    empty_board(b);
    put_cell(b, 0, 13, 8); put_cell(b, 1, 13, 8); put_cell(b, 2, 13, 8); put_cell(b, 0, 9, 8);
    put_cell(b, 0, 12, 9); put_cell(b, 0, 11, 9); put_cell(b, 0, 10, 9); put_cell(b, 1, 12, 9);
    put_cell(b, 2, 12, OJAMA);
    put_cell(b, 3, 13, HARD_PUYO);
    simulate(b, -1, -1, &sr);
    if (sr.chains != 2 || sr.cleared != 8 || sr.score != 360 || sr.oj_x2 != 3 || b[13 * 6 + 3] != OJAMA || sr.all_clear) {
        fprintf(stderr, "FAIL test 1: ch=%d cl=%d sc=%d oj_x2=%d ac=%d\n",
                sr.chains, sr.cleared, sr.score, sr.oj_x2, sr.all_clear);
        exit(1);
    }

    /* 2) All Clear bonus survives in both CLIMB and KILL */
    BotCtx ctx_climb = {0, 0, 4, 60, 10000, 0, 2, 2, 0, 0};
    BotCtx ctx_kill  = {0, 0, 4, 60, 0,     0, 2, 2, 0, 0};
    SimRes ac1 = {1, 40, 4, 0, 1};
    if (score_chain_event(&ac1, &ctx_climb, 1) <= 25000 || score_chain_event(&ac1, &ctx_kill, 1) <= 25000) {
        fprintf(stderr, "FAIL test 2: all_clear\n"); exit(1);
    }

    /* 3) Ghost row (y=1) must not participate in pops */
    empty_board(b);
    put_cell(b, 0, 1, 8); put_cell(b, 0, 2, 8); put_cell(b, 0, 3, 8); put_cell(b, 0, 4, 8);
    simulate(b, -1, -1, &sr);
    if (sr.chains != 0) { fprintf(stderr, "FAIL test 3: ghost row\n"); exit(1); }

    /* 4) Reachability blocks wall at x=1 and respects mid-fall x_start */
    uint8_t tops1[6] = {14, 2, 14, 2, 14, 14};
    if (is_reachable(tops1, 0, 0, 0, 2, 2) || !is_reachable(tops1, 2, 2, 0, 2, 2)
        || is_reachable(tops1, 5, 5, 0, 2, 2)
        || !is_reachable(tops1, 5, 5, 0, 4, 2) || is_reachable(tops1, 2, 2, 0, 4, 2)) {
        fprintf(stderr, "FAIL test 4: wall/x_start reachability\n"); exit(1);
    }

    /* 5) High-gravity reachability + survival vertical drop + replan fallback */
    uint8_t tops2[6] = {14, 14, 14, 14, 3, 14};
    if (!is_reachable(tops2, 3, 3, 0x6000u, 2, 2) || is_reachable(tops2, 5, 5, 0x6000u, 2, 2) || !is_reachable(tops2, 5, 5, 0, 2, 2)) {
        fprintf(stderr, "FAIL test 5: grav reachability\n"); exit(1);
    }
    uint8_t tops_tall[6] = {2, 2, 3, 2, 2, 2};
    if (!is_reachable(tops_tall, 2, 2, 0x8000u, 2, 3) || is_reachable(tops_tall, 2, 3, 0x8000u, 2, 3)) {
        fprintf(stderr, "FAIL test 5b: tall col2 vertical survival\n"); exit(1);
    }
    empty_board(b);
    for (int r = 2; r < 14; r++) for (int x = 0; x < 6; x++) put_cell(b, x, r, OJAMA);
    BotCtx fctx = {0, 0, 72, 72, 0, 0x8000u, 0, 6, 1, 0};
    search_full(b, 8, 9, 8, 9, 8, 9, &fctx);
    if (g_bot.plan_x != 0) {
        fprintf(stderr, "FAIL test 5c: replan fallback moved to x=%d\n", g_bot.plan_x); exit(1);
    }

    /* 6) Garbage drop + offset */
    empty_board(b);
    BotCtx gctx = {8, 8, 0, 72, 0, 0, 2, 2, 1, 0};
    drop_garbage(b, residual(&gctx, 0));
    int n = 0;
    for (int i = VIS_START; i < VIS_END; i++) if (b[i] == OJAMA) n++;
    if (n != 8 || b[12 * 6 + 0] != OJAMA || b[12 * 6 + 5] != OJAMA || b[12 * 6 + 2] != 0 || residual(&gctx, 560) != 0) {
        fprintf(stderr, "FAIL test 6: garbage drop\n"); exit(1);
    }

    /* 7) 200 random zero-copy eval_chain_potential checks */
    srand(12345);
    for (int trial = 0; trial < 200; trial++) {
        empty_board(b);
        for (int x = 0; x < 6; x++) {
            int h = rand() % 9;
            for (int r = 13; r >= 14 - h; r--) {
                b[r * 6 + x] = (uint8_t)(COLOR_MIN + (rand() % 4));
            }
        }
        simulate(b, -1, -1, &sr);
        uint8_t tops[6];
        get_tops(b, tops);
        int32_t fast_ch = 0;
        int32_t fast_pot = eval_chain_potential(b, tops, &fast_ch);

        int32_t ref_pot = 0, ref_ch = 0;
        for (int x = 0; x < 6; x++) {
            int ty = tops[x];
            if (ty < 3) continue;
            int y = ty - 1, idx = y * 6 + x;
            for (uint8_t col_v = COLOR_MIN; col_v <= COLOR_MAX; col_v++) {
                int adj = (y < 13 && b[idx+6]==col_v) || (x > 0 && b[idx-1]==col_v) || (x < 5 && b[idx+1]==col_v);
                if (!adj) continue;
                uint8_t pb[CELLS] PSX_ALIGN4;
                copy_board(b, pb);
                pb[idx] = col_v;
                SimRes s;
                simulate(pb, -1, -1, &s);
                int cost = 1;
                if (s.chains == 0 && y >= 3) {
                    copy_board(b, pb);
                    pb[idx] = col_v;
                    pb[idx - 6] = col_v;
                    simulate(pb, -1, -1, &s);
                    cost = 2;
                }
                if (s.chains > 0) {
                    int32_t base = s.chains * s.chains * 680 + (s.score * 65) / 1000;
                    int32_t pot = (cost == 1) ? (base * 29) / 20 : (base * 17) / 20;
                    if (pot > ref_pot) { ref_pot = pot; ref_ch = s.chains; }
                }
            }
        }
        if (fast_pot != ref_pot || fast_ch != ref_ch) {
            fprintf(stderr, "FAIL test 7 (trial %d): fast=(%d,%d) ref=(%d,%d)\n",
                    trial, fast_pot, fast_ch, ref_pot, ref_ch);
            exit(1);
        }
    }

    /* 8) Incremental slice state machine: PHASE_PLY12 -> PHASE_SORT (anytime) -> PHASE_PLY3 -> PHASE_DONE */
    empty_board(b);
    put_cell(b, 0, 13, 8); put_cell(b, 0, 12, 8); put_cell(b, 1, 13, 8);
    put_cell(b, 1, 12, 9); put_cell(b, 2, 13, 9);
    BotCtx sctx = {0, 0, 5, 65, 10000, 0, 2, 2, 0, 0};
    copy_board(b, g_sp.board0);
    g_bot.ctx = sctx;
    g_bot.c1 = 8; g_bot.c2 = 9; g_bot.n1 = 9; g_bot.n2 = 10; g_bot.d1 = 8; g_bot.d2 = 10;
    search_begin();
    int ply12_slices = 0;
    while (g_master.search_phase == PHASE_PLY12) { bot_search_step_core(); ply12_slices++; }
    if (ply12_slices < 22 || g_master.search_phase != PHASE_SORT) {
        fprintf(stderr, "FAIL test 8a: ply12_slices=%d phase=%d\n", ply12_slices, g_master.search_phase); exit(1);
    }
    bot_search_step_core(); /* PHASE_SORT */
    if (!g_bot.any_valid || g_master.search_phase != PHASE_PLY3 || g_bot.beam_limit == 0) {
        fprintf(stderr, "FAIL test 8b: sort failed\n"); exit(1);
    }
    int32_t ply2_val = g_bot.best_val;
    int ply3_slices = 0;
    while (bot_search_step_core()) ply3_slices++;
    if (g_master.search_phase != PHASE_DONE || g_bot.best_val < ply2_val || g_bot.plan_x > 5 || g_bot.plan_rot > 3) {
        fprintf(stderr, "FAIL test 8c: ply3 slices=%d val=%d < %d\n", ply3_slices, g_bot.best_val, ply2_val); exit(1);
    }

    /* 9) pad_step: slide first, rotate (1-on/1-off), gravity measured, replan preserves grav_fp, pinned wall */
    memset(&g_master, 0, sizeof(g_master));
    g_master.plan_x = 4; g_master.plan_rot = 1; g_master.plan_valid = 1;
    int px = 2, prot = 0;
    uint32_t py_fp = 2u << 16;
    uint16_t seq[7];
    for (int f = 0; f < 7; f++) {
        uint16_t a = pad_step(px, prot, py_fp);
        seq[f] = a;
        if (a == PAD_RIGHT) px++;
        else if (a == PAD_CW) prot = (prot + 1) & 3;
        py_fp += 0x8000u;
        if (py_fp > (4u << 16)) py_fp = 4u << 16;
    }
    if (seq[0] != PAD_RIGHT || seq[1] != 0 || seq[2] != PAD_RIGHT || seq[3] != 0
        || seq[4] != PAD_CW || seq[5] != 0 || seq[6] != PAD_DOWN || g_master.grav_fp != 0x8000u) {
        fprintf(stderr, "FAIL test 9: pad_step seq/grav\n"); exit(1);
    }
    g_master.replanned = 1; g_master.pad_tries = 0; g_master.pad_release = 0;
    g_master.plan_x = 0; g_master.plan_rot = 0;
    pad_step(3, 0, 6u << 16);
    pad_step(2, 0, (6u << 16) + 0x1000u);
    if (g_master.grav_fp != 0x8000u) {
        fprintf(stderr, "FAIL test 9b: replan overwrote grav_fp\n"); exit(1);
    }
    memset(&g_master, 0, sizeof(g_master));
    g_master.plan_x = 5; g_master.plan_rot = 0; g_master.plan_valid = 1;
    if (pad_step(4, 1, 5u << 16) != PAD_CCW) {
        fprintf(stderr, "FAIL test 9c: pinned wall rotate\n"); exit(1);
    }

    printf("PASS all 9 PS1 host C self-tests (incl. 200 zero-copy checks, incremental 3-ply slices & pad_step)\n");
}

int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "--solve") == 0) {
        char hex[200];
        int c1, c2, n1, n2, d1, d2, incoming, cpu_cells, need_exp, grav_fp;
        while (scanf("%199s %d %d %d %d %d %d %d %d %d %d",
                     hex, &c1, &c2, &n1, &n2, &d1, &d2, &incoming, &cpu_cells, &need_exp, &grav_fp) == 11) {
            uint8_t b[CELLS] PSX_ALIGN4;
            empty_board(b);
            int p1_cells = 0;
            for (int i = 0; i < 72; i++) {
                char ch = hex[i];
                uint8_t v = (ch >= 'a') ? (uint8_t)(ch - 'a' + 10) : (uint8_t)(ch - '0');
                b[VIS_START + i] = v;
                if (v != 0) p1_cells++;
            }
            int h2 = 0;
            for (int y = 0; y < 14; y++) if (b[y * 6 + 2] != 0) { h2 = 14 - y; break; }
            BotCtx ctx = {
                incoming, incoming > 0 ? incoming : 0, p1_cells, 72 - cpu_cells,
                need_exp, (uint32_t)grav_fp, 2, 2,
                (uint8_t)(incoming >= 4 || p1_cells >= 36 || h2 >= 8), 0
            };
            search_full(b, (uint8_t)c1, (uint8_t)c2, (uint8_t)n1, (uint8_t)n2, (uint8_t)d1, (uint8_t)d2, &ctx);
            printf("%d %d %d %d\n", g_bot.plan_x, g_bot.plan_rot, g_bot.plan_ccw, g_bot.best_val);
        }
        return 0;
    }
    run_selftest();
    return 0;
}
#endif
