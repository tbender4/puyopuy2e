/*
 * tools/ps1_bot/puyo_bot.c
 *
 * In-game PlayStation 1 MIPS-I R3000A port of puyo_ai.lua using shared tools/puyo_bot_core.h.
 *
 * Hardware acceleration for zero slowdowns (60.0 fps, 0 lag frames):
 *   1. 1 KB zero-wait-state CPU Scratchpad (0x1F800000) for hot boards, BFS queues, seen masks & col_of.
 *   2. 4 KB dedicated R3000A I-cache discipline (.text.hot <= 4096 B).
 *   3. Hardware Root Counter 1 (HBlank scanline) bounded cooperative slicing during VSync idle slack.
 */
#include "ps1_hw.h"
#include "vsync_scheduler.h"
#include "puyo2_ps1.h"

enum {
    PHASE_IDLE  = 0,
    PHASE_PLY12 = 1,
    PHASE_SORT  = 2,
    PHASE_PLY3  = 3,
    PHASE_DONE  = 4,
};

/* 1 KB Zero-Wait-State Scratchpad SRAM buffers (764 B / 1024 B; $sp stays in Main RAM for IRQ safety!) */
typedef struct {
    uint8_t  board0[PUYO_CELLS]  PSX_ALIGN4;  /*  84 B */
    uint8_t  b1[PUYO_CELLS]      PSX_ALIGN4;  /*  84 B */
    uint8_t  b2[PUYO_CELLS]      PSX_ALIGN4;  /*  84 B (also reused as b3 during ply 3) */
    uint8_t  best_b2[PUYO_CELLS] PSX_ALIGN4;  /*  84 B */
    uint8_t  probe[PUYO_CELLS]   PSX_ALIGN4;  /*  84 B */
    uint8_t  col_of[PUYO_CELLS]  PSX_ALIGN4;  /*  84 B (initialized from Main RAM flag s_col_init) */
    uint8_t  ff_queue[72]        PSX_ALIGN4;  /*  72 B */
    uint8_t  ff_pop[72]          PSX_ALIGN4;  /*  72 B */
    uint8_t  pot_q[72]           PSX_ALIGN4;  /*  72 B */
    uint8_t  seen[PUYO_CELLS]    PSX_ALIGN4;  /*  84 B */
    uint8_t  tops0[6];                        /*   6 B */
    uint8_t  tops1[6];                        /*   6 B */
    uint8_t  tops_tmp[6];                     /*   6 B */
    uint8_t  seen_mark;                       /*   1 B */
    uint8_t  _pad[1];                         /*   1 B */
} BotScratch;

_Static_assert(sizeof(BotScratch) <= 1024u, "BotScratch must fit in 1 KB PS1 Scratchpad");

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

static BotScratch  g_sp       PSX_SCRATCH PSX_ALIGN4;
static MasterState g_master   PSX_ALIGN4;
static uint8_t     s_col_init; /* Main RAM .bss (zeroed by boot_hook; never rely on uninitialized Scratchpad SRAM!) */

/* Configure shared AI core for PS1 Scratchpad SRAM + 1-cycle sllv bitmasks + 4 KB I-cache */
#define BOT_ALIGN4        PSX_ALIGN4
#define BOT_HOT           PSX_HOT
#define BOT_COL_OF        g_sp.col_of
#define BOT_BIT(n)        (1u << (n))
#define BOT_PAD_LEFT      PUYO_PAD_LEFT
#define BOT_PAD_RIGHT     PUYO_PAD_RIGHT
#define BOT_PAD_DOWN      PUYO_PAD_DOWN
#define BOT_PAD_CCW       PUYO_PAD_CCW
#define BOT_PAD_CW        PUYO_PAD_CW
#define BOT_PROBE_BUF     g_sp.probe
#define BOT_FF_BUF_DECL
#define BOT_FF_QUEUE      g_sp.ff_queue
#define BOT_FF_POP        g_sp.ff_pop
#define BOT_POT_Q_DECL
#define BOT_POT_Q         g_sp.pot_q
#define BOT_EVAL_Q_DECL
#define BOT_EVAL_Q        g_sp.ff_queue
#define BOT_TOPS_TMP_DECL
#define BOT_TOPS_TMP      g_sp.tops_tmp
#define BOT_SEEN_ARR      g_sp.seen
#define BOT_SEEN_MARK     g_sp.seen_mark

#include "puyo_bot_core.h"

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
    uint8_t  step_idx;
    uint8_t  sub_idx;
    uint8_t  has_b2;
    Move     best_move;
    int32_t  best_val;
    int32_t  cur_ev1;
    int32_t  cur_best_q2;
    int32_t  cur_best_ev12;
    BotCtx   ctx;
    uint8_t  beam_order[24];
    BeamNode beam[22];
} BotState;

static BotState g_bot PSX_ALIGN4;

static void init_scratch_tables(void) {
    if (!s_col_init) {
        for (int i = 0; i < CELLS; i++) {
            g_sp.col_of[i] = COL_OF[i];
            g_sp.seen[i] = 0;
        }
        g_sp.seen_mark = 0;
        s_col_init = 1;
    }
}

/* ============================================================================
 * Incremental Resumable 3-Ply Beam Search (Fine-Grained VSync Idle Slices)
 * ============================================================================ */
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
    Move m = g_bot.has_best ? g_bot.best_move : pick_fallback_move(g_sp.tops0, g_bot.n_m1, &g_bot.ctx);
    g_bot.plan_x = m.x;
    g_bot.plan_rot = m.rot;
    g_bot.plan_ccw = half_turn_ccw_of(g_sp.tops0, m.x);
}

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

    if (g_bot.sub_idx < g_bot.n_m2) {
        int end_i2 = (int)g_bot.sub_idx + 4;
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
        /* Yield before eval_chain_potential so a single slice never combines Ply-2 sims + chain potential */
        if (g_bot.sub_idx < g_bot.n_m2 || g_bot.has_b2) return;
    }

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

static void search_sort_beam(void) {
    g_bot.beam_limit = sort_and_cap_beam(g_bot.beam, g_bot.beam_order, g_bot.beam_n, &g_bot.ctx);

    if (g_bot.has_best) {
        g_bot.any_x = g_bot.best_move.x;
        g_bot.any_rot = g_bot.best_move.rot;
        g_bot.any_ccw = half_turn_ccw_of(g_sp.tops0, g_bot.best_move.x);
        g_bot.any_valid = 1;
    }
}

static void search_ply3_slice(void) {
    const BotCtx *ctx = &g_bot.ctx;
    int bi = (int)g_bot.step_idx;
    const BeamNode *node = &g_bot.beam[g_bot.beam_order[bi]];
    if (g_bot.sub_idx == 0) {
        copy_board(node->b2, g_sp.b1);
        get_tops(g_sp.b1, g_sp.tops1);
    }

    int batch = (bi < 6) ? 1 : 4;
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
        /* Progressive anytime: expose best Ply-3 move found so far after each completed beam node */
        if (g_bot.has_best) {
            g_bot.any_x = g_bot.best_move.x;
            g_bot.any_rot = g_bot.best_move.rot;
            g_bot.any_ccw = half_turn_ccw_of(g_sp.tops0, g_bot.best_move.x);
            g_bot.any_valid = 1;
        }
        g_bot.sub_idx = 0;
        g_bot.step_idx++;
    }
}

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
 * PlayStation 1 Hooks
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
 * CARD_SET (0x800B1518) == 0 is 1P 3-card screen; CARD_SET == 3 is Practice courses (keep active). */
void bot_on_card_confirm(uint32_t sfx_id) {
    if (PUYO_CARD_SET != 0u) {
        puyo_sfx_play(sfx_id);
        return;
    }
    uint16_t held = PUYO_PAD_SWAP ? PUYO_P2_HELD : PUYO_P1_HELD;
    uint16_t edge = PUYO_PAD_SWAP ? PUYO_P2_EDGE : PUYO_P1_EDGE;

    if ((held & PUYO_PAD_UP) && (edge & PUYO_PAD_START)) {
        reset_run_state();
        g_master.active = 1;
        puyo_sfx_play(PUYO_SFX_BOT_UNLOCK);
    } else {
        g_master.active = 0;
        reset_run_state();
        puyo_sfx_play(sfx_id);
    }
}

/* Hook 2: Called on State 0x01 Attract (0x80047464) and State 0x0E/0x0F Mode Select (0x800476EC) to deactivate the bot. */
void bot_on_attract(void) {
    g_master.active = 0;
    reset_run_state();
}

/* Hook 3: Called from pair_input (0x80033D48) when is_cpu_controlled(task) == 0. */
void bot_on_pair_input(uint32_t task_addr) {
    if (!g_master.active) return;
    if (PUYO_MODE_MAIN != 0u) return;  /* strictly 1P mode (Practice / Normal / Tsuu) */

    const volatile PuyoPairTask *t = (const volatile PuyoPairTask *)task_addr;
    if (t->player_id != 0u) return;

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

    uint8_t c1 = (uint8_t)(t->color + COLOR_MIN);
    uint8_t c2 = (uint8_t)(sat->color + COLOR_MIN);
    /* Reserve measured PS1 VSync-slicing Ply-1+2 latency (~4 frames same-color, ~7 frames mixed) */
    uint32_t lat_frames = (c1 == c2) ? 4u : 7u;
    uint32_t y_eff = (y_fp + lat_frames * g_master.grav_fp) >> 16;
    if (y_eff < 2u) y_eff = 2u;
    if (y_eff > 13u) y_eff = 13u;

    int is_new_piece = (pcount != g_master.last_count)
                    || (task_addr != g_master.last_task)
                    || (sat_addr != g_master.last_sat)
                    || (y_fp == 0x00020000u && g_master.last_y_fp > 0x00020000u && x == 2u && rot == 0u);
    int is_replan = (!is_new_piece && g_master.plan_valid && !g_master.replanned
                     && y_int <= 5u && y_eff < 7u && incoming >= g_master.planned_incoming + 4);

    if (is_new_piece || is_replan) {
        int p1_cells  = puyo_read_board(PUYO_P1_BOARD, g_sp.board0);
        int cpu_cells = puyo_count_cells(PUYO_CPU_BOARD);

        if (p1_cells == 0 && cpu_cells == 0) {
            g_master.grav_fp = 0;
        }

        int h2 = 0;
        for (int y = 0; y < 14; y++) {
            if (g_sp.board0[y * 6 + 2] != 0) { h2 = 14 - y; break; }
        }

        int32_t need_exp = 0;
        if (PUYO_MODE_SUB == 1u) {
            uint32_t exp = PUYO_EXP;
            uint32_t nx  = PUYO_NEXT_EXP;
            if (nx < 900000u && nx > exp) need_exp = (int32_t)(nx - exp);
        }

        g_bot.c1 = c1;
        g_bot.c2 = c2;
        g_bot.n1 = (uint8_t)(PUYO_NEXT_Q[0] + COLOR_MIN);
        g_bot.n2 = (uint8_t)(PUYO_NEXT_Q[1] + COLOR_MIN);
        g_bot.d1 = (uint8_t)(PUYO_NEXT_Q[2] + COLOR_MIN);
        g_bot.d2 = (uint8_t)(PUYO_NEXT_Q[3] + COLOR_MIN);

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
        search_begin();
    }

    g_master.last_y_fp = y_fp;

    if (g_master.search_phase == PHASE_DONE) {
        g_master.plan_x   = g_bot.plan_x;
        g_master.plan_rot = g_bot.plan_rot;
        g_master.plan_ccw = g_bot.plan_ccw;
        g_master.plan_valid = 1;
        g_master.pad_release = 0;
        g_master.pad_tries = 0;
        g_master.search_phase = PHASE_IDLE;
    } else if (!g_master.plan_valid
               && (g_master.grav_fp >= 0xC000u
                   || y_int >= 5u
                   || (int)y_int + 2 >= 14 - (int)g_master.plan_h2)
               && g_bot.any_valid) {
        g_master.plan_x   = g_bot.any_x;
        g_master.plan_rot = g_bot.any_rot;
        g_master.plan_ccw = g_bot.any_ccw;
        g_master.plan_valid = 1;
        g_master.search_phase = PHASE_IDLE;
    }

    uint16_t btn = 0;
    if (g_master.plan_valid) {
        btn = pad_step((int)x, (int)rot, y_fp);
    }
    PUYO_ACT_EDGE = btn;
    PUYO_ACT_HELD = btn;
    PUYO_ACT_REP  = btn;
}

/* Hook 4: Called at frame_render -> DrawSync(0) (0x800733F4) before VSync(0). */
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

static BotPlan search_full(const uint8_t *board,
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
        if (++steps > 1024) { fprintf(stderr, "FAIL: search_full exceeded 1024 slices\n"); exit(1); }
    }
    BotPlan p = {g_bot.plan_x, g_bot.plan_rot, g_bot.plan_ccw, g_bot.best_val};
    return p;
}

int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "--solve") == 0) {
        return run_solve_cli();
    }
    /* Simulate uninitialized hardware Scratchpad SRAM (all 0xFF) before first init */
    memset(&g_sp, 0xFF, sizeof(g_sp));
    s_col_init = 0;
    init_scratch_tables();
    run_common_selftests();

    /* 8) PS1 incremental slice state machine: PHASE_PLY12 -> PHASE_SORT (anytime) -> PHASE_PLY3 -> PHASE_DONE */
    uint8_t b[CELLS] PSX_ALIGN4;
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
    bot_search_step_core();
    if (!g_bot.any_valid || g_master.search_phase != PHASE_PLY3 || g_bot.beam_limit == 0) {
        fprintf(stderr, "FAIL test 8b: sort failed\n"); exit(1);
    }
    int32_t ply2_val = g_bot.best_val;
    int ply3_slices = 0;
    while (bot_search_step_core()) ply3_slices++;
    if (g_master.search_phase != PHASE_DONE || g_bot.best_val < ply2_val || g_bot.plan_x > 5 || g_bot.plan_rot > 3) {
        fprintf(stderr, "FAIL test 8c: ply3 slices=%d val=%d < %d\n", ply3_slices, g_bot.best_val, ply2_val); exit(1);
    }
    printf("PASS all 9 PS1 host C self-tests (incl. dirty-SRAM init, 200 zero-copy checks, incremental 3-ply slices & pad_step)\n");
    return 0;
}
#endif
