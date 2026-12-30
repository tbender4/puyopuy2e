/*
 * tools/puyo_bot_core.h
 *
 * Shared platform-neutral Tsu chain simulator, board evaluator, tactical scorer,
 * reachability check, move-first tap controller, and host self-test core for
 * Sega Saturn (tools/saturn_bot/puyo_bot.c) and PlayStation 1 (tools/ps1_bot/puyo_bot.c).
 *
 * Platform wrappers define before including:
 *   BOT_ALIGN4, BOT_HOT, BOT_COL_OF, BOT_BIT(n),
 *   BOT_PAD_LEFT, BOT_PAD_RIGHT, BOT_PAD_DOWN, BOT_PAD_CCW, BOT_PAD_CW,
 *   BOT_PROBE_BUF, BOT_TOPS_TMP, BOT_FF_QUEUE, BOT_FF_POP, BOT_POT_Q,
 *   BOT_EVAL_Q, BOT_SEEN_ARR, BOT_SEEN_MARK.
 */
#ifndef PUYO_BOT_CORE_H
#define PUYO_BOT_CORE_H

#include <stdint.h>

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

/* ============================================================================
 * Shared Tables & Types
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

/* 22 placements (indices 0..10 are all 11 SAME_MOVES when both colors match) */
static const Move ALL_MOVES[22] = {
    {0, 0, 0, 0}, {1, 0, 1, 0}, {2, 0, 2, 0}, {3, 0, 3, 0}, {4, 0, 4, 0}, {5, 0, 5, 0},
    {0, 1, 1, 0}, {1, 1, 2, 0}, {2, 1, 3, 0}, {3, 1, 4, 0}, {4, 1, 5, 0},
    {0, 2, 0, 0}, {1, 2, 1, 0}, {2, 2, 2, 0}, {3, 2, 3, 0}, {4, 2, 4, 0}, {5, 2, 5, 0},
    {1, 3, 0, 0}, {2, 3, 1, 0}, {3, 3, 2, 0}, {4, 3, 3, 0}, {5, 3, 4, 0},
};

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
    int32_t oj_x2;       /* ojama_cleared * 2 (hard puyo downgrade = +1, normal = +2) */
    uint8_t all_clear;
} SimRes;

typedef struct {
    int32_t rank;
    int32_t ev12;
    uint8_t b2[CELLS] BOT_ALIGN4;
    Move    m1;
} BeamNode;

/* ============================================================================
 * Bitmask & Board Helpers (inline, zero stdlib calls)
 * ============================================================================ */
static inline void copy_board(const uint8_t *src, uint8_t *dst) {
    const uint32_t *s = (const uint32_t *)src;
    uint32_t *d = (uint32_t *)dst;
    for (int i = 0; i < CELLS / 4; i++) d[i] = s[i];
}

static inline __attribute__((always_inline)) uint8_t seen_next(void) {
    uint8_t m = (uint8_t)(BOT_SEEN_MARK + 1u);
    if (m == 0u) {
        uint32_t *p = (uint32_t *)BOT_SEEN_ARR;
        for (int i = 0; i < CELLS / 4; i++) p[i] = 0;
        m = 1u;
    }
    BOT_SEEN_MARK = m;
    return m;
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
 * Tsu Chain Simulator
 * ============================================================================ */
BOT_HOT static int bfs_group(const uint8_t *b, int start, uint8_t color,
                             uint8_t *seen, uint8_t mark, uint8_t *q) {
    const uint8_t *col_of = BOT_COL_OF;
    seen[start] = mark;
    q[0] = (uint8_t)start;
    int qh = 0, qt = 1;
    while (qh < qt) {
        int c = q[qh++];
        int col = col_of[c];
        if (col > 0) {
            int n = c - 1;
            if (b[n] == color && seen[n] != mark) { seen[n] = mark; q[qt++] = (uint8_t)n; }
        }
        if (col < 5) {
            int n = c + 1;
            if (b[n] == color && seen[n] != mark) { seen[n] = mark; q[qt++] = (uint8_t)n; }
        }
        if (c >= VIS_START + 6) {
            int n = c - 6;
            if (b[n] == color && seen[n] != mark) { seen[n] = mark; q[qt++] = (uint8_t)n; }
        }
        if (c < VIS_END - 6) {
            int n = c + 6;
            if (b[n] == color && seen[n] != mark) { seen[n] = mark; q[qt++] = (uint8_t)n; }
        }
    }
    return qt;
}

BOT_HOT static void simulate(uint8_t *b, int s1, int s2, SimRes *res) {
    BOT_FF_BUF_DECL
    const uint8_t *col_of = BOT_COL_OF;
    uint8_t *seen = BOT_SEEN_ARR;
    int32_t chains = 0, total_score = 0, total_cleared = 0, oj_x2 = 0;

    for (;;) {
        int pop_n = 0, grp_bonus = 0, color_mask = 0, color_cnt = 0;

        if (chains == 0 && s1 >= 0) {
            int seeds[2] = { s1, s2 };
            uint8_t mark = 0;
            for (int si = 0; si < 2; si++) {
                int idx = seeds[si];
                if (idx < VIS_START || idx >= VIS_END) continue;
                uint8_t v = b[idx];
                if (v < COLOR_MIN || v > COLOR_MAX) continue;
                /* Fast-path: isolated single puyo cannot form a 4-group; skip seen_next & BFS */
                int col = col_of[idx];
                if (!((col > 0 && b[idx - 1] == v)
                   || (col < 5 && b[idx + 1] == v)
                   || (idx >= VIS_START + 6 && b[idx - 6] == v)
                   || (idx < VIS_END - 6 && b[idx + 6] == v))) {
                    continue;
                }
                if (mark == 0) mark = seen_next();
                if (seen[idx] != mark) {
                    int qt = bfs_group(b, idx, v, seen, mark, BOT_FF_QUEUE);
                    if (qt >= POP_THRESH) {
                        for (int k = 0; k < qt; k++) BOT_FF_POP[pop_n++] = BOT_FF_QUEUE[k];
                        grp_bonus += (qt >= 11) ? 10 : GROUP_BONUS[qt];
                        uint32_t bit = BOT_BIT(v - COLOR_MIN);
                        if ((color_mask & (int)bit) == 0) {
                            color_mask |= (int)bit;
                            color_cnt++;
                        }
                    }
                }
            }
        } else {
            uint8_t mark = seen_next();
            for (int i = VIS_START; i < VIS_END; i++) {
                uint8_t v = b[i];
                if (v >= COLOR_MIN && v <= COLOR_MAX && seen[i] != mark) {
                    int qt = bfs_group(b, i, v, seen, mark, BOT_FF_QUEUE);
                    if (qt >= POP_THRESH) {
                        for (int k = 0; k < qt; k++) BOT_FF_POP[pop_n++] = BOT_FF_QUEUE[k];
                        grp_bonus += (qt >= 11) ? 10 : GROUP_BONUS[qt];
                        uint32_t bit = BOT_BIT(v - COLOR_MIN);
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

        for (int k = 0; k < pop_n; k++) b[BOT_FF_POP[k]] = 0;
        for (int k = 0; k < pop_n; k++) {
            int c = BOT_FF_POP[k];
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
 * Board Evaluator & Tactical Scoring (Exact Fixed-Point Parity)
 * ============================================================================ */
static int probe_count_adj(const uint8_t *b, uint8_t col_v,
                           uint8_t *seen, uint8_t mark, uint8_t *q, int qt) {
    const uint8_t *col_of = BOT_COL_OF;
    int qh = 0;
    while (qh < qt) {
        int c = q[qh++];
        int col = col_of[c];
        if (col > 0) {
            int n = c - 1;
            if (b[n] == col_v && seen[n] != mark) { seen[n] = mark; q[qt++] = (uint8_t)n; }
        }
        if (col < 5) {
            int n = c + 1;
            if (b[n] == col_v && seen[n] != mark) { seen[n] = mark; q[qt++] = (uint8_t)n; }
        }
        if (c >= VIS_START + 6) {
            int n = c - 6;
            if (b[n] == col_v && seen[n] != mark) { seen[n] = mark; q[qt++] = (uint8_t)n; }
        }
        if (c < VIS_END - 6) {
            int n = c + 6;
            if (b[n] == col_v && seen[n] != mark) { seen[n] = mark; q[qt++] = (uint8_t)n; }
        }
    }
    return qt;
}

static __attribute__((noinline)) int32_t eval_chain_potential(const uint8_t *b, const uint8_t tops[6],
                                                              int32_t *out_best_ch) {
    int32_t best_pot = 0, best_ch = 0;
    BOT_POT_Q_DECL
    uint8_t *seen = BOT_SEEN_ARR;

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
            uint8_t mark = seen_next();
            int qt = 0;
            seen[idx] = mark;
            if (y < 13 && b[idx + 6] == col_v) { seen[idx + 6] = mark; BOT_POT_Q[qt++] = (uint8_t)(idx + 6); }
            if (x > 0  && b[idx - 1] == col_v) { seen[idx - 1] = mark; BOT_POT_Q[qt++] = (uint8_t)(idx - 1); }
            if (x < 5  && b[idx + 1] == col_v) { seen[idx + 1] = mark; BOT_POT_Q[qt++] = (uint8_t)(idx + 1); }
            int adj1 = probe_count_adj(b, col_v, seen, mark, BOT_POT_Q, qt);

            int cost = 0;
            SimRes sr;
            sr.chains = 0;
            sr.score = 0;

            if (1 + adj1 >= POP_THRESH) {
                copy_board(b, BOT_PROBE_BUF);
                BOT_PROBE_BUF[idx] = col_v;
                simulate(BOT_PROBE_BUF, idx, -1, &sr);
                cost = 1;
            } else if (y >= 3) {
                int idx2 = idx - 6;
                int qt2 = adj1;
                seen[idx2] = mark;
                if (x > 0 && b[idx2 - 1] == col_v && seen[idx2 - 1] != mark) {
                    seen[idx2 - 1] = mark; BOT_POT_Q[qt2++] = (uint8_t)(idx2 - 1);
                }
                if (x < 5 && b[idx2 + 1] == col_v && seen[idx2 + 1] != mark) {
                    seen[idx2 + 1] = mark; BOT_POT_Q[qt2++] = (uint8_t)(idx2 + 1);
                }
                int adj12 = (qt2 > adj1) ? probe_count_adj(b, col_v, seen, mark, BOT_POT_Q, qt2) : adj1;
                if (2 + adj12 >= POP_THRESH) {
                    copy_board(b, BOT_PROBE_BUF);
                    BOT_PROBE_BUF[idx] = col_v;
                    BOT_PROBE_BUF[idx2] = col_v;
                    simulate(BOT_PROBE_BUF, idx, -1, &sr);
                    cost = 2;
                }
            }

            if (sr.chains > 0) {
                uint32_t base = (uint32_t)(sr.chains * sr.chains * 680) + ((uint32_t)sr.score * 13u) / 200u;
                int32_t pot = (int32_t)((cost == 1) ? (base * 29u) / 20u : (base * 17u) / 20u);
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

BOT_HOT static int32_t eval_board(const uint8_t *b, const BotCtx *ctx, int do_potential) {
    if (b[DEATH_CELL] != 0) return -1000000;

    BOT_TOPS_TMP_DECL
    int h[6];
    get_tops(b, BOT_TOPS_TMP);
    int total_cells = 0;
    for (int x = 0; x < 6; x++) {
        h[x] = 14 - (int)BOT_TOPS_TMP[x];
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
        score -= (int32_t)(((uint32_t)(diff60 * diff60) * 7u) / 900u);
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
    BOT_EVAL_Q_DECL
    uint8_t *seen = BOT_SEEN_ARR;
    uint8_t mark = seen_next();
    const uint8_t *col_of = BOT_COL_OF;

    for (int x = 0; x < 6; x++) {
        int y0 = BOT_TOPS_TMP[x] < 2 ? 2 : (int)BOT_TOPS_TMP[x];
        for (int y = y0; y < 14; y++) {
            int i = y * 6 + x;
            uint8_t v = b[i];
            if (v == OJAMA) {
                ojama_x10 += 10;
            } else if (v == HARD_PUYO) {
                ojama_x10 += 16;
            } else if (v >= COLOR_MIN && v <= COLOR_MAX && seen[i] != mark) {
                seen[i] = mark;
                BOT_EVAL_Q[0] = (uint8_t)i;
                int qh = 0, qt = 1, has_surface = 0, touches_ojama = 0;
                while (qh < qt) {
                    int c = BOT_EVAL_Q[qh++];
                    if (c >= VIS_START + 6 && b[c - 6] == 0) has_surface = 1;
                    int col = col_of[c];
                    if (col > 0) {
                        int n = c - 1; uint8_t nv = b[n];
                        if (nv == OJAMA || nv == HARD_PUYO) touches_ojama++;
                        else if (nv == v && seen[n] != mark) { seen[n] = mark; BOT_EVAL_Q[qt++] = (uint8_t)n; }
                    }
                    if (col < 5) {
                        int n = c + 1; uint8_t nv = b[n];
                        if (nv == OJAMA || nv == HARD_PUYO) touches_ojama++;
                        else if (nv == v && seen[n] != mark) { seen[n] = mark; BOT_EVAL_Q[qt++] = (uint8_t)n; }
                    }
                    if (c >= VIS_START + 6) {
                        int n = c - 6; uint8_t nv = b[n];
                        if (nv == OJAMA || nv == HARD_PUYO) touches_ojama++;
                        else if (nv == v && seen[n] != mark) { seen[n] = mark; BOT_EVAL_Q[qt++] = (uint8_t)n; }
                    }
                    if (c < VIS_END - 6) {
                        int n = c + 6; uint8_t nv = b[n];
                        if (nv == OJAMA || nv == HARD_PUYO) touches_ojama++;
                        else if (nv == v && seen[n] != mark) { seen[n] = mark; BOT_EVAL_Q[qt++] = (uint8_t)n; }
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
        int32_t pot = eval_chain_potential(b, BOT_TOPS_TMP, &pot_ch);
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

static inline uint8_t half_turn_ccw_of(const uint8_t tops0[6], int x) {
    return (uint8_t)(x == 5 || (x > 0 && tops0[x - 1] > tops0[x + 1]));
}

static Move pick_fallback_move(const uint8_t tops0[6], uint8_t n_m1, const BotCtx *ctx) {
    int best_y = -1;
    Move m = {ctx->x_start, 0, ctx->x_start, 0};
    for (int i = 0; i < n_m1; i++) {
        const Move *cm = &ALL_MOVES[i];
        if (is_reachable(tops0, cm->x, cm->x2, ctx->grav_fp, ctx->x_start, ctx->y_start)
            && (int)tops0[cm->x] > best_y) {
            best_y = tops0[cm->x];
            m = *cm;
        }
    }
    return m;
}

static uint8_t sort_and_cap_beam(const BeamNode *beam, uint8_t *beam_order, uint8_t beam_n, const BotCtx *ctx) {
    for (int i = 1; i < beam_n; i++) {
        uint8_t key = beam_order[i];
        int32_t krank = beam[key].rank;
        int j = i - 1;
        while (j >= 0 && beam[beam_order[j]].rank < krank) {
            beam_order[j + 1] = beam_order[j];
            j--;
        }
        beam_order[j + 1] = key;
    }
    int cap = ctx->crisis ? 10 : MAX_BEAM;
    if (ctx->grav_fp >= 0x8000u && cap > 4) cap = 4;
    else if (ctx->grav_fp >= 0x4000u && cap > 6) cap = 6;
    if (cap > beam_n) cap = beam_n;
    return (uint8_t)cap;
}

/* Move-first tap controller (exact port of puyo_ai.lua pad_step, with monotonic grav_fp) */
static uint16_t pad_step(int x, int rot, uint32_t y_fp) {
    if (g_master.pad_release) {
        g_master.pad_release = 0;
        if (g_master.pad_tries == 1 && !g_master.replanned && y_fp > g_master.y0_fp) {
            uint32_t dy = y_fp - g_master.y0_fp;
            if (dy > g_master.grav_fp && dy <= 0x10000u) {
                g_master.grav_fp = dy;
            }
        }
        return 0;
    }
    int diff = (g_master.plan_rot - rot) & 3;
    int pinned = (rot == 1 && x == 4 && g_master.plan_x > x)
              || (rot == 3 && x == 1 && g_master.plan_x < x);
    uint16_t act = 0;
    if (x != g_master.plan_x && g_master.pad_tries < 12 && !pinned) {
        act = (x > g_master.plan_x) ? BOT_PAD_LEFT : BOT_PAD_RIGHT;
    } else if (diff != 0 && g_master.pad_tries < 16) {
        act = (diff == 3 || (diff == 2 && g_master.plan_ccw)) ? BOT_PAD_CCW : BOT_PAD_CW;
    }
    if (act != 0) {
        g_master.pad_release = 1;
        g_master.pad_tries++;
        g_master.y0_fp = y_fp;
        return act;
    }
    return BOT_PAD_DOWN;
}

#ifdef HOST_TEST
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void empty_board(uint8_t b[CELLS]) { memset(b, 0, CELLS); }
static void put_cell(uint8_t b[CELLS], int x, int y, uint8_t v) { b[y * 6 + x] = v; }

typedef struct {
    uint8_t x, rot, ccw;
    int32_t val;
} BotPlan;

/* Platform file provides search_full() */
static BotPlan search_full(const uint8_t *board,
                           uint8_t c1, uint8_t c2, uint8_t n1, uint8_t n2, uint8_t d1, uint8_t d2,
                           const BotCtx *ctx);

static void run_common_selftests(void) {
    uint8_t b[CELLS] BOT_ALIGN4;
    SimRes sr;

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

    /* 4) Reachability blocks crossing wall at x=1 and respects mid-fall x_start */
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
    BotPlan fplan = search_full(b, 8, 9, 8, 9, 8, 9, &fctx);
    if (fplan.x != 0) {
        fprintf(stderr, "FAIL test 5c: replan fallback moved to x=%d\n", fplan.x); exit(1);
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

    /* 7) 200 random zero-copy eval_chain_potential equivalence checks */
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
                uint8_t pb[CELLS] BOT_ALIGN4;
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

    /* 9) pad_step: slide first, rotate (1-on/1-off), gravity measured, replan preserves grav_fp, pinned wall */
    memset(&g_master, 0, sizeof(g_master));
    g_master.plan_x = 4; g_master.plan_rot = 1; g_master.plan_valid = 1;
    int px = 2, prot = 0;
    uint32_t py_fp = 2u << 16;
    uint16_t seq[7];
    for (int f = 0; f < 7; f++) {
        uint16_t a = pad_step(px, prot, py_fp);
        seq[f] = a;
        if (a == BOT_PAD_RIGHT) px++;
        else if (a == BOT_PAD_CW) prot = (prot + 1) & 3;
        py_fp += 0x8000u;
        if (py_fp > (4u << 16)) py_fp = 4u << 16;
    }
    if (seq[0] != BOT_PAD_RIGHT || seq[1] != 0 || seq[2] != BOT_PAD_RIGHT || seq[3] != 0
        || seq[4] != BOT_PAD_CW || seq[5] != 0 || seq[6] != BOT_PAD_DOWN || g_master.grav_fp != 0x8000u) {
        fprintf(stderr, "FAIL test 9: pad_step seq/grav\n"); exit(1);
    }
    g_master.replanned = 1; g_master.pad_tries = 0; g_master.pad_release = 0;
    g_master.plan_x = 0; g_master.plan_rot = 0;
    pad_step(3, 0, 6u << 16);
    pad_step(2, 0, (6u << 16) + 0x1000u);
    if (g_master.grav_fp != 0x8000u) {
        fprintf(stderr, "FAIL test 9b: replan overwrote grav_fp\n"); exit(1);
    }
    /* Monotonic grav_fp: a landing-clamped small dy must never dilute measured gravity */
    g_master.replanned = 0; g_master.pad_tries = 0; g_master.pad_release = 0;
    pad_step(3, 0, 6u << 16);
    pad_step(2, 0, (6u << 16) + 0x05FFu);
    if (g_master.grav_fp != 0x8000u) {
        fprintf(stderr, "FAIL test 9d: landing clamp diluted grav_fp to 0x%x\n", g_master.grav_fp); exit(1);
    }
    memset(&g_master, 0, sizeof(g_master));
    g_master.plan_x = 5; g_master.plan_rot = 0; g_master.plan_valid = 1;
    if (pad_step(4, 1, 5u << 16) != BOT_PAD_CCW) {
        fprintf(stderr, "FAIL test 9c: pinned wall rotate\n"); exit(1);
    }
}

static int run_solve_cli(void) {
    char hex[200];
    int c1, c2, n1, n2, d1, d2, incoming, cpu_cells, need_exp, grav_fp;
    while (scanf("%199s %d %d %d %d %d %d %d %d %d %d",
                 hex, &c1, &c2, &n1, &n2, &d1, &d2, &incoming, &cpu_cells, &need_exp, &grav_fp) == 11) {
        uint8_t b[CELLS] BOT_ALIGN4;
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
        BotPlan plan = search_full(b, (uint8_t)c1, (uint8_t)c2, (uint8_t)n1, (uint8_t)n2, (uint8_t)d1, (uint8_t)d2, &ctx);
        printf("%d %d %d %d\n", plan.x, plan.rot, plan.ccw, plan.val);
    }
    return 0;
}
#endif /* HOST_TEST */

#endif /* PUYO_BOT_CORE_H */
