/* AUTO-GENERATED from tools/saturn_sdk/symbols.json by gen_bindings.py - DO NOT EDIT. */
#ifndef PUYO2_SATURN_ADDRS_H
#define PUYO2_SATURN_ADDRS_H

/* Memory-map metadata */
#define SAT_RAM_BASE                 0x06008000u
#define SAT_HPUYODT_RAM              0x00220000u
#define SAT_HPUYODT_MAX_SIZE         43636u
#define SAT_BOT_RAM_START            0x060D8030u
#define SAT_BOT_RAM_MAX              0x00006FD0u
#define SAT_SLAVE_STACK_TOP          0x060E2FF0u

/* Verified /0;1 function addresses */
#define SAT_FN_ATTRACT_ENTRY         0x0600B074u
#define SAT_FN_TASK_ALLOC            0x0600E1B4u
#define SAT_FN_TEXT_PUT              0x06011488u
#define SAT_FN_PAIR_INPUT            0x06016494u
#define SAT_FN_IS_CPU_CONTROLLED     0x0601C7B4u
#define SAT_FN_GAMEOVER_TASK         0x060212A0u
#define SAT_FN_PAIR_TASK             0x06024694u
#define SAT_FN_RECORDS_TASK          0x060293D8u
#define SAT_FN_TOWER_TASK            0x0603BDE4u
#define SAT_FN_CARD_CONFIRM          0x0603E374u
#define SAT_FN_FILE_LOAD             0x060462F0u
#define SAT_FN_SKIT_LOAD             0x06046360u
#define SAT_FN_BGM_STOP              0x060469D8u
#define SAT_FN_SFX_PLAY_SEQ          0x06046B74u
#define SAT_FN_BGM_PLAY              0x06046C94u
#define SAT_FN_SFX_PLAY              0x06046D00u

/* Verified /0;1 RAM addresses */
#define SAT_ADDR_OPTION_BGM_FLAG     0x0607A0EDu
#define SAT_ADDR_STORY_MAX           0x0607A0F8u
#define SAT_ADDR_STORY_VALUE         0x0607A0F9u
#define SAT_ADDR_SFX_TABLE           0x0607A278u
#define SAT_ADDR_BGM_TABLE           0x0607A398u
#define SAT_ADDR_CMDXA               0x0607B480u
#define SAT_ADDR_P1_HELD             0x0607B56Cu
#define SAT_ADDR_P1_EDGE             0x0607B56Eu
#define SAT_ADDR_P2_HELD             0x0607B574u
#define SAT_ADDR_P2_EDGE             0x0607B576u
#define SAT_ADDR_ACT_HELD            0x0607B57Cu
#define SAT_ADDR_ACT_EDGE            0x0607B57Eu
#define SAT_ADDR_ACT_REP             0x0607B580u
#define SAT_ADDR_CHAR_SELECT         0x0608578Eu
#define SAT_ADDR_TASK_POOL_START     0x06088000u
#define SAT_ADDR_TASK_POOL_END       0x0608C000u
#define SAT_ADDR_GAME_STATE          0x0608D394u
#define SAT_ADDR_FRAME_COUNTER       0x0608D4CDu
#define SAT_ADDR_MODE_SUB            0x0608D541u
#define SAT_ADDR_MODE_MAIN           0x0608D542u
#define SAT_ADDR_PAD_SWAP            0x0608D544u
#define SAT_ADDR_TOWER_EXP           0x0608D568u
#define SAT_ADDR_TOWER_NEXT_EXP      0x0608D56Cu
#define SAT_ADDR_P1_BOARD            0x0608DC86u
#define SAT_ADDR_CPU_BOARD           0x0608E440u
#define SAT_ADDR_NEXT_QUEUE          0x0608E77Au
#define SAT_ADDR_SND_WORK_PTR        0x060CE5B8u
#define SAT_ADDR_BOT_ENTRY_TABLE     0x060D8030u
#define SAT_ADDR_SKIT_SCRIPT         0x060E3000u

/* Main game state IDs (SAT_ADDR_GAME_STATE) */
#define SAT_STATE_ATTRACT            0x0001u
#define SAT_STATE_TITLE              0x0002u
#define SAT_STATE_MODE_SELECT        0x000Eu
#define SAT_STATE_TOWER              0x0016u
#define SAT_STATE_TSUU_CHAR          0x0022u
#define SAT_STATE_TSUU_SAVE          0x0049u
#define SAT_STATE_OPTION1            0x005Eu

#endif /* PUYO2_SATURN_ADDRS_H */
