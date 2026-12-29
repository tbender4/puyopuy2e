/* AUTO-GENERATED from tools/ps1_sdk/symbols.json by gen_bindings.py - DO NOT EDIT. */
#ifndef PUYO2_PS1_ADDRS_H
#define PUYO2_PS1_ADDRS_H

/* Memory-map metadata */
#define PS1_EXE_LOAD_ADDR            0x80020000u
#define PS1_EXE_RAM_OFFSET           0x8001F800u
#define PS1_EXE_SIZE                 598016u
#define PS1_GP_VALUE                 0x800B0ED4u
#define PS1_SCRATCH_BASE             0x1F800000u
#define PS1_SCRATCH_SIZE             0x00000400u
#define PS1_ICACHE_SIZE              0x00001000u
#define PS1_BOT_LBA                  213630u
#define PS1_BOT_RAM_START            0x801F4000u
#define PS1_BOT_RAM_MAX              0x0000A000u

/* Verified SLPS_005.30 function addresses */
#define PS1_FN_CRT0_START            0x8003215Cu
#define PS1_FN_SFX_PLAY              0x80032280u
#define PS1_FN_PAIR_PAD_COPY         0x80033CACu
#define PS1_FN_PAIR_INPUT            0x80033D34u
#define PS1_FN_MODE_1P_START         0x80047308u
#define PS1_FN_STATE_DISPATCH        0x800473C4u
#define PS1_FN_ATTRACT_ENTRY         0x80047450u
#define PS1_FN_RECORDS_TASK          0x8004A634u
#define PS1_FN_CARD_MENU_SPAWN       0x8004FEB4u
#define PS1_FN_CARD_CONFIRM          0x800500B0u
#define PS1_FN_MAIN_LOOP             0x80057AA0u
#define PS1_FN_GAMEOVER_TASK         0x8005D2F8u
#define PS1_FN_PAIR_MOVE_LR          0x800611ECu
#define PS1_FN_PAIR_ROTATE           0x800612C4u
#define PS1_FN_PAIR_DROP             0x8006159Cu
#define PS1_FN_PAIR_TASK             0x80061C64u
#define PS1_FN_XA_PLAY               0x80063C10u
#define PS1_FN_CPU_AI_INPUT          0x800687ECu
#define PS1_FN_IS_CPU_CONTROLLED     0x80069310u
#define PS1_FN_TOWER_TASK            0x8006D20Cu
#define PS1_FN_TSUU_SEL_TASK         0x8006E47Cu
#define PS1_FN_CD_INIT               0x8006FB7Cu
#define PS1_FN_FILE_LOAD             0x8006FBF4u
#define PS1_FN_SHOW_LOAD             0x8006FD38u
#define PS1_FN_FRAME_RENDER          0x800733DCu
#define PS1_FN_PAD_READ              0x80076008u
#define PS1_FN_LZ_DECOMPRESS         0x80078B3Cu
#define PS1_FN_BGM_STOP              0x8007BC20u
#define PS1_FN_INIT_HEAP             0x8007D568u
#define PS1_FN_DRAW_SYNC             0x8007F8F4u
#define PS1_FN_LOAD_IMAGE            0x8007FB1Cu
#define PS1_FN_DRAW_OTAG             0x8007FE58u
#define PS1_FN_CD_SEARCH_FILE        0x8008603Cu
#define PS1_FN_VSYNC                 0x800884B4u

/* Verified SLPS_005.30 RAM addresses (KSEG0 0x80xxxxxx) */
#define PS1_ADDR_SFX_TABLE           0x80095E94u
#define PS1_ADDR_VSYNC_COUNT         0x800B0524u
#define PS1_ADDR_VSYNC_RC1_BASE      0x800B0534u
#define PS1_ADDR_SKIT_COUNTER        0x800B1328u
#define PS1_ADDR_MODE_MAIN           0x800B135Cu
#define PS1_ADDR_TOWER_EXP           0x800B1388u
#define PS1_ADDR_MODE_SUB            0x800B1390u
#define PS1_ADDR_ACT_HELD            0x800B13D4u
#define PS1_ADDR_ACT_EDGE            0x800B13D6u
#define PS1_ADDR_ACT_REP             0x800B13D8u
#define PS1_ADDR_RIVAL_ID            0x800B13DCu
#define PS1_ADDR_TOWER_NEXT_EXP      0x800B1424u
#define PS1_ADDR_PAD_SWAP            0x800B1498u
#define PS1_ADDR_STORY_VALUE         0x800B14FCu
#define PS1_ADDR_NAME_BUF            0x800B1510u
#define PS1_ADDR_CARD_SET            0x800B1518u
#define PS1_ADDR_P1_HELD             0x800B1534u
#define PS1_ADDR_P1_EDGE             0x800B1536u
#define PS1_ADDR_P2_HELD             0x800B153Cu
#define PS1_ADDR_P2_EDGE             0x800B153Eu
#define PS1_ADDR_MENU_CHOICE         0x800B15E0u
#define PS1_ADDR_FRAME_COUNTER       0x800B15F4u
#define PS1_ADDR_STAGE_NO            0x800B1634u
#define PS1_ADDR_STATE_PAUSED        0x800B16A4u
#define PS1_ADDR_PIECE_COUNT         0x800B450Au
#define PS1_ADDR_NEXT_QUEUE          0x800B4512u
#define PS1_ADDR_TASK_POOL_START     0x800B45A0u
#define PS1_ADDR_TASK_POOL_END       0x800B7000u
#define PS1_ADDR_GAME_STATE          0x800E128Cu
#define PS1_ADDR_KANJI_RAM           0x800E1308u
#define PS1_ADDR_P1_BOARD            0x800FE15Cu
#define PS1_ADDR_CPU_BOARD           0x8010D090u
#define PS1_ADDR_SKIT_SCRIPT         0x8011021Cu
#define PS1_ADDR_BOT_ENTRY_TABLE     0x801F4000u

/* Main game state IDs (PS1_ADDR_GAME_STATE) */
#define PS1_STATE_BOOT_INIT          0x0000u
#define PS1_STATE_ATTRACT            0x0001u
#define PS1_STATE_TITLE              0x0002u
#define PS1_STATE_MODE_SELECT_INIT   0x000Eu
#define PS1_STATE_MODE_SELECT        0x0010u
#define PS1_STATE_CARD_3_INIT        0x0011u
#define PS1_STATE_CARD_3_WAIT        0x004Fu
#define PS1_STATE_PRAC_COURSE_INIT   0x007Du
#define PS1_STATE_NORMAL_INIT        0x007Eu
#define PS1_STATE_OPTION_INIT        0x0088u

#endif /* PUYO2_PS1_ADDRS_H */
