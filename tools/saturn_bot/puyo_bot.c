/*
 * tools/saturn_bot/puyo_bot.c
 *
 * In-game Sega Saturn Dual-SH2 port of puyo_ai.lua using shared tools/puyo_bot_core.h.
 * Runs 3-ply NEXT/DOUBLE-NEXT beam search asynchronously on the idle 28.6 MHz Slave SH-2
 * while the Master SH-2 drives the game and inputs with zero frame drops.
 */
#define SATURN_SDK_IMPL
#include "saturn_hw.h"
#include "slave_runtime.h"
#include "puyo2_saturn.h"

/* SH-2 has no single-cycle barrel shifter: keep 32-entry bitmask LUT */
static const uint32_t BIT32[32] = {
    1u<<0,  1u<<1,  1u<<2,  1u<<3,  1u<<4,  1u<<5,  1u<<6,  1u<<7,
    1u<<8,  1u<<9,  1u<<10, 1u<<11, 1u<<12, 1u<<13, 1u<<14, 1u<<15,
    1u<<16, 1u<<17, 1u<<18, 1u<<19, 1u<<20, 1u<<21, 1u<<22, 1u<<23,
    1u<<24, 1u<<25, 1u<<26, 1u<<27, 1u<<28, 1u<<29, 1u<<30, 1u<<31,
};

/* Master-only state (never written by Slave SH-2 -> zero cache line sharing!) */
typedef struct {
    uint8_t  active;
    uint8_t  slave_on;
    uint8_t  pad_release;
    uint8_t  pad_tries;
    uint8_t  plan_valid;
    uint8_t  plan_x;
    uint8_t  plan_rot;
    uint8_t  plan_ccw;
    uint8_t  replanned;
    uint8_t  plan_h2;
    uint8_t  plan_y_cut;
    uint8_t  _pad;
    uint32_t last_task;
    uint32_t last_sat;
    uint32_t last_player;
    uint32_t last_y_fp;
    uint32_t grav_fp;
    uint32_t y0_fp;
    uint32_t cur_req;
    int32_t  planned_incoming;
} MasterState;

/* Slave-only hot scratch buffers (aligned 16, contiguous in cache, never touched by Master SH-2) */
typedef struct {
    uint8_t  probe[PUYO_CELLS]  SAT_ALIGN4;
    uint8_t  seen[PUYO_CELLS]   SAT_ALIGN4;
    uint8_t  ff_queue[72]       SAT_ALIGN4;
    uint8_t  ff_pop[72]         SAT_ALIGN4;
    uint8_t  pot_q[72]          SAT_ALIGN4;
    uint8_t  tops_tmp[6];
    uint8_t  seen_mark;
    uint8_t  _pad;
} SlaveWork;

static MasterState g_master SAT_ALIGN16;
static SlaveWork   g_work   SAT_ALIGN16;

/* Configure shared AI core for Sega Saturn Slave SH-2 (4 KB unified cache under -Os) */
#define BOT_ALIGN4        SAT_ALIGN4
#define BOT_HOT
#define BOT_COL_OF        COL_OF
#define BOT_BIT(n)        BIT32[(n)]
#define BOT_PAD_LEFT      PUYO_PAD_LEFT
#define BOT_PAD_RIGHT     PUYO_PAD_RIGHT
#define BOT_PAD_DOWN      PUYO_PAD_DOWN
#define BOT_PAD_CCW       PUYO_PAD_A
#define BOT_PAD_CW        PUYO_PAD_C
#define BOT_PROBE_BUF     g_work.probe
#define BOT_FF_BUF_DECL
#define BOT_FF_QUEUE      g_work.ff_queue
#define BOT_FF_POP        g_work.ff_pop
#define BOT_POT_Q_DECL
#define BOT_POT_Q         g_work.pot_q
#define BOT_EVAL_Q_DECL
#define BOT_EVAL_Q        g_work.ff_queue
#define BOT_TOPS_TMP_DECL
#define BOT_TOPS_TMP      g_work.tops_tmp
#define BOT_SEEN_ARR      g_work.seen
#define BOT_SEEN_MARK     g_work.seen_mark

#include "puyo_bot_core.h"

/* Slave-only search state (never touched by Master SH-2) */
typedef struct {
    uint8_t  plan_x;
    uint8_t  plan_rot;
    uint8_t  plan_ccw;
    uint8_t  beam_n;
    uint8_t  beam_limit;
    uint8_t  n_m1, n_m2, n_m3;
    uint8_t  c1, c2, n1, n2, d1, d2;
    uint8_t  has_best;
    Move     best_move;
    int32_t  best_val;
    uint8_t  tops0[6];
    uint8_t  board0[CELLS]  BOT_ALIGN4;
    BotCtx   ctx;

    uint8_t  beam_order[24];
    BeamNode beam[22];
    uint8_t  b1[CELLS]      BOT_ALIGN4;
    uint8_t  b2[CELLS]      BOT_ALIGN4;
    uint8_t  best_b2[CELLS] BOT_ALIGN4;
    uint8_t  b3[CELLS]      BOT_ALIGN4;
    uint8_t  p1_order[24];
    int32_t  p1_rank[24];
} BotState;

static BotState g_bot SAT_ALIGN16;

#ifndef HOST_TEST
/* Uncached Master<->Slave SH-2 mailbox (accessed via 0x20000000 uncached mirror) */
typedef struct {
    uint32_t req_seq;
    uint32_t anytime_seq;
    uint32_t done_seq;
    uint8_t  board[CELLS];
    uint8_t  c1, c2, n1, n2, d1, d2;
    uint8_t  _pad[2];
    BotCtx   ctx;
    uint8_t  plan_x, plan_rot, plan_ccw, _p1;
    uint32_t any_packed; /* atomic single-word (x | (rot<<8) | (ccw<<16)) for progressive Ply-3 anytime */
} BotMailbox;

static BotMailbox g_mb SAT_ALIGN16;
#define MB_UNCACHED SAT_UNCACHED(BotMailbox, g_mb)
#endif

/* ============================================================================
 * 3-Ply Beam Search (Stage 1: Ply 1+2 + Sort; Stage 2: Preemptible Ply 3)
 * ============================================================================ */
static void finalize_plan(void) {
    Move m = g_bot.has_best ? g_bot.best_move : pick_fallback_move(g_bot.tops0, g_bot.n_m1, &g_bot.ctx);
    g_bot.plan_x = m.x;
    g_bot.plan_rot = m.rot;
    g_bot.plan_ccw = half_turn_ccw_of(g_bot.tops0, m.x);
}

#ifndef HOST_TEST
static inline void publish_anytime(volatile BotMailbox *mb, uint32_t req, Move m) {
    uint32_t ap = (uint32_t)m.x
                | ((uint32_t)m.rot << 8)
                | ((uint32_t)half_turn_ccw_of(g_bot.tops0, m.x) << 16);
    mb->any_packed = ap;
    mb->anytime_seq = req;
}
#endif

static void search_ply12(
#ifndef HOST_TEST
    volatile BotMailbox *mb, uint32_t req
#else
    void
#endif
) {
    const BotCtx *ctx = &g_bot.ctx;
    get_tops(g_bot.board0, g_bot.tops0);
    g_bot.n_m1 = (g_bot.c1 == g_bot.c2) ? 11 : 22;
    g_bot.n_m2 = (g_bot.n1 == g_bot.n2) ? 11 : 22;
    g_bot.n_m3 = (g_bot.d1 == g_bot.d2) ? 11 : 22;
    g_bot.has_best = 0;
    g_bot.best_val = SCORE_MIN;
    g_bot.beam_n = 0;
    g_bot.beam_limit = 0;

    /* Fast Ply-1 ranking pass (< 0.4 frames): evaluates ALL legal placements across all 4 rotations,
     * immediately publishes the best 1-ply move as anytime, and orders Ply-2 expansion best-first
     * WITHOUT pruning any move (so full 3-ply remains exact while early cutoffs see all rotations). */
    int p1_n = 0;
    int32_t best_p1_val = SCORE_MIN;
    Move best_p1_move = ALL_MOVES[0];
    for (int i1 = 0; i1 < g_bot.n_m1; i1++) {
        const Move m1 = ALL_MOVES[i1];
        int s1a, s1b;
        if (!place_pair(g_bot.board0, g_bot.tops0, g_bot.c1, g_bot.c2,
                        m1.x, m1.rot, m1.x2, ctx->grav_fp, ctx->x_start, ctx->y_start,
                        g_bot.b1, &s1a, &s1b)) {
            continue;
        }
        SimRes sr1;
        simulate(g_bot.b1, s1a, s1b, &sr1);
        if (ctx->threat > 0) drop_garbage(g_bot.b1, residual(ctx, sr1.score));
        if (g_bot.b1[DEATH_CELL] != 0) continue;
        int32_t r1 = score_chain_event(&sr1, ctx, 1) + eval_board(g_bot.b1, ctx, 0);
        if (p1_n == 0 || r1 > best_p1_val) {
            best_p1_val = r1;
            best_p1_move = m1;
        }
        g_bot.p1_order[p1_n] = (uint8_t)i1;
        g_bot.p1_rank[i1] = r1;
        p1_n++;
    }
    if (p1_n == 0) return;

#ifndef HOST_TEST
    if (mb->req_seq == req) {
        publish_anytime(mb, req, best_p1_move);
    }
    /* Sort all legal Ply-1 moves best-first (never truncate) when high gravity may cut off early */
    if (ctx->grav_fp >= 0x4000u) {
        for (int i = 1; i < p1_n; i++) {
            uint8_t key = g_bot.p1_order[i];
            int32_t kr = g_bot.p1_rank[key];
            int j = i - 1;
            while (j >= 0 && g_bot.p1_rank[g_bot.p1_order[j]] < kr) {
                g_bot.p1_order[j + 1] = g_bot.p1_order[j];
                j--;
            }
            g_bot.p1_order[j + 1] = key;
        }
    }
#else
    (void)best_p1_move;
#endif

    for (int k1 = 0; k1 < p1_n; k1++) {
#ifndef HOST_TEST
        if (mb->req_seq != req) return;
#endif
        int i1 = g_bot.p1_order[k1];
        const Move m1 = ALL_MOVES[i1];
        int s1a, s1b;
        if (!place_pair(g_bot.board0, g_bot.tops0, g_bot.c1, g_bot.c2,
                        m1.x, m1.rot, m1.x2, ctx->grav_fp, ctx->x_start, ctx->y_start,
                        g_bot.b1, &s1a, &s1b)) {
            continue;
        }
        SimRes sr1;
        simulate(g_bot.b1, s1a, s1b, &sr1);
        if (ctx->threat > 0) drop_garbage(g_bot.b1, residual(ctx, sr1.score));
        if (g_bot.b1[DEATH_CELL] != 0) continue;

        int32_t ev1 = score_chain_event(&sr1, ctx, 1);

        if (sr1.chains >= 4 || sr1.all_clear || (ctx->crisis && sr1.chains >= 2)
            || (sr1.chains >= 2 && sr1.score >= (ctx->cpu_free + 6) * DIVISOR)) {
            int32_t v1 = ev1 + eval_board(g_bot.b1, ctx, 0);
            if (!g_bot.has_best || v1 > g_bot.best_val) {
                g_bot.best_val = v1;
                g_bot.best_move = m1;
                g_bot.has_best = 1;
            }
        }

        uint8_t tops1[6];
        get_tops(g_bot.b1, tops1);
        int32_t best_q2 = SCORE_MIN;
        int32_t best_ev12 = 0;
        int has_b2 = 0;

        for (int i2 = 0; i2 < g_bot.n_m2; i2++) {
            const Move m2 = ALL_MOVES[i2];
            int s2a, s2b;
            if (!place_pair(g_bot.b1, tops1, g_bot.n1, g_bot.n2,
                            m2.x, m2.rot, m2.x2, ctx->grav_fp, 2, 2,
                            g_bot.b2, &s2a, &s2b)) {
                continue;
            }
            SimRes sr2;
            simulate(g_bot.b2, s2a, s2b, &sr2);
            if (g_bot.b2[DEATH_CELL] != 0) continue;
            int32_t ev2 = ev1 + score_chain_event(&sr2, ctx, 2);
            int32_t q2 = ev2 + eval_board(g_bot.b2, ctx, 0);
            if (!has_b2 || q2 > best_q2) {
                best_q2 = q2;
                best_ev12 = ev2;
                copy_board(g_bot.b2, g_bot.best_b2);
                has_b2 = 1;
            }
        }

        if (has_b2) {
            int32_t v2 = best_ev12 + eval_board(g_bot.best_b2, ctx, 1);
            if (!g_bot.has_best || v2 > g_bot.best_val) {
                g_bot.best_val = v2;
                g_bot.best_move = m1;
                g_bot.has_best = 1;
            }
            BeamNode *bn = &g_bot.beam[g_bot.beam_n];
            g_bot.beam_order[g_bot.beam_n] = g_bot.beam_n;
            g_bot.beam_n++;
            bn->rank = v2;
            bn->ev12 = best_ev12;
            bn->m1 = m1;
            copy_board(g_bot.best_b2, bn->b2);
        }
#ifndef HOST_TEST
        /* Keep the full-22-move Ply-1 anytime intact until at least the top 6 moves (or all)
         * have been evaluated at Ply-2 depth, then update progressively on every move. */
        if (g_bot.has_best && (k1 >= 5 || k1 == p1_n - 1) && mb->req_seq == req) {
            publish_anytime(mb, req, g_bot.best_move);
        }
#endif
    }

    if (g_bot.beam_n == 0) return;

    g_bot.beam_limit = sort_and_cap_beam(g_bot.beam, g_bot.beam_order, g_bot.beam_n, ctx);
}

static void search_ply3_node(int bi) {
    const BotCtx *ctx = &g_bot.ctx;
    const BeamNode *node = &g_bot.beam[g_bot.beam_order[bi]];
    uint8_t tops2[6];
    get_tops(node->b2, tops2);

    for (int i3 = 0; i3 < g_bot.n_m3; i3++) {
        const Move m3 = ALL_MOVES[i3];
        int s3a, s3b;
        if (!place_pair(node->b2, tops2, g_bot.d1, g_bot.d2,
                        m3.x, m3.rot, m3.x2, ctx->grav_fp, 2, 2,
                        g_bot.b3, &s3a, &s3b)) {
            continue;
        }
        SimRes sr3;
        simulate(g_bot.b3, s3a, s3b, &sr3);
        if (g_bot.b3[DEATH_CELL] != 0) continue;
        int32_t ev3 = node->ev12 + score_chain_event(&sr3, ctx, 3);
        int do_pot = (bi < 6 || sr3.chains >= 3);
        int32_t v3 = ev3 + eval_board(g_bot.b3, ctx, do_pot);
        if (!g_bot.has_best || v3 > g_bot.best_val) {
            g_bot.best_val = v3;
            g_bot.best_move = node->m1;
            g_bot.has_best = 1;
        }
    }
}

/* ============================================================================
 * Saturn Dual SH-2 Integration (Slave Coprocessor + Master Hooks)
 * ============================================================================ */
#ifndef HOST_TEST

static void slave_worker_loop(void) __attribute__((noreturn, noinline, used));
static void slave_worker_loop(void) {
    sat_cache_purge_enable();
    volatile BotMailbox *mb = MB_UNCACHED;
    uint32_t last_req = 0;

    for (;;) {
        uint32_t req = mb->req_seq;
        if (req == last_req) {
            sat_slave_spin_delay(128u);
            continue;
        }
        last_req = req;

        for (int i = 0; i < CELLS; i++) g_bot.board0[i] = mb->board[i];
        g_bot.c1 = mb->c1; g_bot.c2 = mb->c2;
        g_bot.n1 = mb->n1; g_bot.n2 = mb->n2;
        g_bot.d1 = mb->d1; g_bot.d2 = mb->d2;
        g_bot.ctx.incoming = mb->ctx.incoming;
        g_bot.ctx.threat   = mb->ctx.threat;
        g_bot.ctx.p1_cells = mb->ctx.p1_cells;
        g_bot.ctx.cpu_free = mb->ctx.cpu_free;
        g_bot.ctx.need_exp = mb->ctx.need_exp;
        g_bot.ctx.grav_fp  = mb->ctx.grav_fp;
        g_bot.ctx.x_start  = mb->ctx.x_start;
        g_bot.ctx.y_start  = mb->ctx.y_start;
        g_bot.ctx.crisis   = mb->ctx.crisis;

        search_ply12(mb, req);
        if (mb->req_seq != req) continue;

        for (int bi = 0; bi < g_bot.beam_limit; bi++) {
            if (mb->req_seq != req) break;
            search_ply3_node(bi);
            if (g_bot.has_best && mb->req_seq == req) {
                publish_anytime(mb, req, g_bot.best_move);
            }
        }
        if (mb->req_seq != req) continue;

        finalize_plan();
        mb->plan_x   = g_bot.plan_x;
        mb->plan_rot = g_bot.plan_rot;
        mb->plan_ccw = g_bot.plan_ccw;
        mb->done_seq = req;
    }
}

SAT_SLAVE_TRAMPOLINE(slave_entry_asm, slave_worker_loop, SAT_SLAVE_STACK_TOP);

static void slave_start(void) {
    volatile BotMailbox *mb = MB_UNCACHED;
    sat_slave_stop();
    mb->req_seq = 0;
    mb->anytime_seq = 0;
    mb->done_seq = 0;
    sat_slave_start(slave_entry_asm);
    g_master.slave_on = 1;
}

static void slave_stop(void) {
    if (g_master.slave_on) {
        sat_slave_stop();
        g_master.slave_on = 0;
    }
}

static void reset_run_state(void) {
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
}

void bot_on_card_confirm(uint32_t sfx_id) {
    uint16_t held = PUYO_PAD_SWAP ? PUYO_P2_HELD : PUYO_P1_HELD;
    uint16_t edge = PUYO_PAD_SWAP ? PUYO_P2_EDGE : PUYO_P1_EDGE;

    if ((held & PUYO_PAD_UP) && (edge & PUYO_PAD_START)) {
        reset_run_state();
        g_master.cur_req = 0;
        slave_start();
        g_master.active = 1;
        puyo_sfx_play(PUYO_SFX_BOT_UNLOCK);
    } else {
        g_master.active = 0;
        slave_stop();
        reset_run_state();
        puyo_sfx_play(sfx_id);
    }
}

void bot_on_attract(void) {
    g_master.active = 0;
    slave_stop();
    reset_run_state();
}

void bot_on_pair_input(uint32_t task_addr) {
    if (!g_master.active) return;
    if (PUYO_MODE_MAIN != 0) return;

    const volatile PuyoPairTask *t = (const volatile PuyoPairTask *)task_addr;
    if (t->player_id != 0) return;

    uint8_t x = t->x;
    uint8_t rot = t->rot;
    if (x > 5) {
        g_master.plan_valid = 0;
        g_master.last_task = 0;
        return;
    }

    uint16_t y_int = t->y_int;
    uint32_t y_fp = ((uint32_t)y_int << 16) | (uint32_t)t->y_frac;
    uint32_t player_addr = t->player_addr;
    uint32_t sat_addr    = t->sat_addr;
    const volatile PuyoPlayerTask *pl = (const volatile PuyoPlayerTask *)player_addr;
    const volatile PuyoPairTask *sat  = (const volatile PuyoPairTask *)sat_addr;

    if (player_addr != g_master.last_player) {
        g_master.last_player = player_addr;
        g_master.grav_fp = 0;
        g_master.last_task = 0;
        g_master.last_sat = 0;
        g_master.last_y_fp = 0;
    }

    int32_t incoming = 0;
    if (player_addr >= SAT_ADDR_TASK_POOL_START && player_addr < 0x06090000u) {
        incoming = (int32_t)pl->drop_garbage + (int32_t)pl->queued_garbage;
    }

    uint8_t c1 = (uint8_t)(t->color + COLOR_MIN);
    uint8_t c2 = (uint8_t)(sat->color + COLOR_MIN);
    uint32_t y_eff_replan = (y_fp + 2u * g_master.grav_fp) >> 16;

    int is_new_piece = (task_addr != g_master.last_task)
                    || (sat_addr != g_master.last_sat)
                    || (y_fp == 0x00020000u && g_master.last_y_fp > 0x00020000u && x == 2 && rot == 0);
    int is_replan = (!is_new_piece && g_master.plan_valid && !g_master.replanned
                     && y_int <= 5 && y_eff_replan < 7u && incoming >= g_master.planned_incoming + 4);

    volatile BotMailbox *mb = MB_UNCACHED;

    if (is_new_piece || is_replan) {
        uint8_t p1_b[CELLS] SAT_ALIGN4;
        uint8_t cpu_b[CELLS] SAT_ALIGN4;
        int p1_cells  = puyo_read_board(PUYO_P1_BOARD, p1_b);
        int cpu_cells = puyo_read_board(PUYO_CPU_BOARD, cpu_b);

        if (p1_cells == 0 && cpu_cells == 0) {
            g_master.grav_fp = 0;
        }

        int h2 = 0;
        for (int y = 0; y < 14; y++) {
            if (p1_b[y * 6 + 2] != 0) { h2 = 14 - y; break; }
        }

        /* Match y_start to the exact anytime cutoff row y_cut so every approved move stays
         * physically reachable even if Slave waits until y_cut to finish. */
        uint32_t y_cut = 5u;
        if (g_master.grav_fp >= 0xC000u) y_cut = 3u;
        else if (g_master.grav_fp >= 0x8000u && h2 >= 7) y_cut = 4u;
        else if (g_master.grav_fp >= 0x4000u && h2 >= 8) y_cut = 4u;

        uint32_t y_eff = (g_master.grav_fp >= 0x2000u) ? y_cut : ((y_fp + 2u * g_master.grav_fp) >> 16);
        if (y_eff < y_int) y_eff = y_int;
        if (y_eff < 2u) y_eff = 2u;
        if (y_eff > 13u) y_eff = 13u;

        int32_t need_exp = 0;
        if (PUYO_MODE_SUB == 1) {
            uint32_t exp = PUYO_EXP;
            uint32_t nx  = PUYO_NEXT_EXP;
            if (nx < 900000u && nx > exp) need_exp = (int32_t)(nx - exp);
        }

        for (int i = 0; i < CELLS; i++) mb->board[i] = p1_b[i];
        mb->c1 = c1;
        mb->c2 = c2;
        mb->n1 = (uint8_t)(PUYO_NEXT_Q[0] + COLOR_MIN);
        mb->n2 = (uint8_t)(PUYO_NEXT_Q[1] + COLOR_MIN);
        mb->d1 = (uint8_t)(PUYO_NEXT_Q[2] + COLOR_MIN);
        mb->d2 = (uint8_t)(PUYO_NEXT_Q[3] + COLOR_MIN);

        mb->ctx.incoming = incoming;
        mb->ctx.threat   = incoming > 0 ? incoming : 0;
        mb->ctx.p1_cells = p1_cells;
        mb->ctx.cpu_free = 72 - cpu_cells;
        mb->ctx.need_exp = need_exp;
        mb->ctx.grav_fp  = g_master.grav_fp;
        mb->ctx.x_start  = is_replan ? x : 2u;
        mb->ctx.y_start  = (uint8_t)y_eff;
        mb->ctx.crisis   = (uint8_t)(incoming >= 4 || p1_cells >= 36 || h2 >= 8);

        g_master.last_task = task_addr;
        g_master.last_sat = sat_addr;
        g_master.planned_incoming = incoming;
        g_master.replanned = (uint8_t)(is_replan ? 1 : 0);
        g_master.plan_h2 = (uint8_t)h2;
        g_master.plan_y_cut = (uint8_t)y_cut;
        g_master.pad_release = 0;
        g_master.pad_tries = 0;
        g_master.plan_valid = 0;

        uint32_t next_req = g_master.cur_req + 1u;
        g_master.cur_req = next_req;
        mb->req_seq = next_req;
    }

    g_master.last_y_fp = y_fp;

    if (!g_master.plan_valid && g_master.cur_req != 0) {
        if (mb->done_seq == g_master.cur_req) {
            g_master.plan_x   = mb->plan_x;
            g_master.plan_rot = mb->plan_rot;
            g_master.plan_ccw = mb->plan_ccw;
            g_master.plan_valid = 1;
        } else if ((g_master.grav_fp >= 0xC000u
                    || y_int >= g_master.plan_y_cut
                    || (int)y_int + 2 >= 14 - (int)g_master.plan_h2)
                   && mb->anytime_seq == g_master.cur_req) {
            uint32_t ap = mb->any_packed;
            g_master.plan_x   = (uint8_t)(ap & 0xFFu);
            g_master.plan_rot = (uint8_t)((ap >> 8) & 0xFFu);
            g_master.plan_ccw = (uint8_t)((ap >> 16) & 0xFFu);
            g_master.plan_valid = 1;
        }
    }

    uint16_t btn = 0;
    if (g_master.plan_valid) {
        btn = pad_step((int)x, (int)rot, y_fp);
    }
    PUYO_ACT_EDGE = btn;
    PUYO_ACT_HELD = btn;
    PUYO_ACT_REP  = btn;
}

__attribute__((section(".text.entry"), used))
const uintptr_t _bot_entry_table[4] = {
    (uintptr_t)bot_on_card_confirm,   /* 0x060D8030 */
    (uintptr_t)bot_on_attract,        /* 0x060D8034 */
    (uintptr_t)bot_on_pair_input,     /* 0x060D8038 */
    (uintptr_t)&g_master,             /* 0x060D803C */
};

#else

static BotPlan search_full(const uint8_t *board,
                           uint8_t c1, uint8_t c2, uint8_t n1, uint8_t n2, uint8_t d1, uint8_t d2,
                           const BotCtx *ctx) {
    copy_board(board, g_bot.board0);
    g_bot.ctx = *ctx;
    g_bot.c1 = c1; g_bot.c2 = c2;
    g_bot.n1 = n1; g_bot.n2 = n2;
    g_bot.d1 = d1; g_bot.d2 = d2;
    search_ply12();
    for (int bi = 0; bi < g_bot.beam_limit; bi++) search_ply3_node(bi);
    finalize_plan();
    BotPlan p = {g_bot.plan_x, g_bot.plan_rot, g_bot.plan_ccw, g_bot.best_val};
    return p;
}

int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "--solve") == 0) {
        return run_solve_cli();
    }
    run_common_selftests();

    /* 8) 3-ply search sanity + anytime Ply-2 -> full Ply-3 monotonicity */
    uint8_t b[CELLS] BOT_ALIGN4;
    empty_board(b);
    put_cell(b, 0, 13, 8); put_cell(b, 0, 12, 8); put_cell(b, 1, 13, 8);
    put_cell(b, 1, 12, 9); put_cell(b, 2, 13, 9);
    BotCtx sctx = {0, 0, 5, 65, 10000, 0, 2, 2, 0, 0};
    copy_board(b, g_bot.board0);
    g_bot.ctx = sctx;
    g_bot.c1 = 8; g_bot.c2 = 9; g_bot.n1 = 9; g_bot.n2 = 10; g_bot.d1 = 8; g_bot.d2 = 10;
    search_ply12();
    if (!g_bot.has_best || g_bot.beam_limit == 0) {
        fprintf(stderr, "FAIL test 8: ply12 empty\n"); exit(1);
    }
    int32_t ply2_val = g_bot.best_val;
    for (int bi = 0; bi < g_bot.beam_limit; bi++) search_ply3_node(bi);
    finalize_plan();
    if (g_bot.best_val < ply2_val || g_bot.plan_x > 5 || g_bot.plan_rot > 3) {
        fprintf(stderr, "FAIL test 8: ply3 best_val %d < ply2 %d\n", g_bot.best_val, ply2_val);
        exit(1);
    }
    printf("PASS all 9 host C self-tests (incl. 200 zero-copy potential checks, x_start/replan & pad_step)\n");
    return 0;
}
#endif
