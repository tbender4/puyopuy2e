"""tools/saturn_bot.py - Installs the in-game Sega Saturn P1 bot (hidden code: Up+Start on 3-card screen).

Appends the precompiled big-endian SH-2 bot binary (tools/saturn_bot/puyo_bot.bin) to the tail of
H_PUYODT.BIN (still well below its original 43,636 B size) and installs four verified 4-byte literal
hooks in /0;1 plus ~120 B of SH-2 glue in the free tail of the dead MD profile region:

  1. 0x06008314 (boot H_PUYODT.BIN load): copies puyo_bot.bin -> 0x060D8030, zeroes BSS, purges cache.
  2. 0x0603E3B4 (3-card confirm SFX):     direct jump to bot_on_card_confirm (Up+Start -> bot on + SFX 0x7B).
  3. 0x0600B10C (State 0x01 Attract):     calls bot_on_attract (bot off), tail-jumps to bgm_stop.
  4. 0x06016530 (0x06016494 pair input):  when is_cpu_controlled == 0, calls bot_on_pair_input(task).

Pure Python stdlib only at build time; recompile C source via tools/saturn_bot/build_bot.py."""
import json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from saturn_sdk import hooks

_sh2 = hooks._sh2
BOT_DIR = os.path.join(HERE, 'saturn_bot')
BOT_BIN = os.path.join(BOT_DIR, 'puyo_bot.bin')
BOT_META = os.path.join(BOT_DIR, 'puyo_bot.json')

RAM_BASE = 0x06008000
HPUYODT_RAM = 0x00220000
HPUYODT_MAX_SIZE = 43636       # original H_PUYODT.BIN size (stays in-place & below 0x0022B800 BUP RAM)

# Verified single-caller literal pool slots in /0;1
LIT_BOOT_LOAD   = (0x06008314, 0x060462F0)  # file_load("H_PUYODT.BIN", 0x00220000) @ 0x060082A8
LIT_CARD_SFX    = (0x0603E3B4, 0x06046D00)  # sfx_play(0x52) on 3-card confirm @ 0x0603E374
LIT_ATTRACT_BGM = (0x0600B10C, 0x060469D8)  # bgm_stop() on State 0x01 Attract entry @ 0x0600B074
LIT_IS_CPU      = (0x06016530, 0x0601C7B4)  # is_cpu_controlled(task) in 0x06016494 @ 0x060164A2

CCR_ADDR = 0xFFFFFE92          # SH-2 Cache Control Register (0x11 = cache purge + enable)
SMPC_SF_ADDR = 0x20100063      # SMPC status flag (bit 0 = busy)
SMPC_COMREG_ADDR = 0x2010001F  # SMPC command register (0x03 = SSHOFF)


def load_bot_payload():
    """Load precompiled SH-2 bot binary and link metadata."""
    with open(BOT_BIN, 'rb') as f:
        blob = f.read()
    with open(BOT_META, 'r') as f:
        meta = json.load(f)
    if len(blob) != meta['bin_size'] or len(blob) % 4 != 0:
        raise ValueError(f'puyo_bot.bin size mismatch or unaligned: {len(blob)} vs {meta["bin_size"]}')
    # Cross-check embedded entry table against JSON metadata
    e0, e1, e2, e3 = struct.unpack_from('>4I', blob, 0)
    ent = meta['entries']
    assert (e0, e1, e2, e3) == (ent['bot_on_card_confirm'], ent['bot_on_attract'], ent['bot_on_pair_input'], ent['g_master'])
    return blob, meta


def assemble_hooks(base, src_addr, meta):
    """Assemble the 3 SH-2 hook stubs (boot copy, attract reset, pair input). Returns (bytes, addrs)."""
    load_addr = meta['load_addr']
    bin_longs = meta['bin_size'] // 4
    bss_start = meta['bss_start']
    bss_longs = meta['bss_size'] // 4
    assert bin_longs > 0 and bss_longs > 0, f'empty bot payload or BSS: {bin_longs}, {bss_longs}'
    ent = meta['entries']

    # 1. boot_load_hook(r4=fname, r5=dst): load H_PUYODT.BIN, halt Slave SH-2 (soft-reset safe),
    #    copy bot to High WRAM, zero BSS, purge+enable cache
    boot_addr = base
    boot_stub = _sh2(boot_addr, [
        0x4F22,                                      # sts.l pr, @-r15
        ('L', 3, 'file_load'), 0x430B, 0x0009,       # jsr file_load; nop
        ('L', 1, 'smpc_sf'), ('L', 2, 'smpc_cmd'),   # halt Slave SH-2 before touching 0x060D8030
        'sf_wait1:',
        0x6010, 0xC801, ('BF', 'sf_wait1'),          # mov.b @r1, r0; tst #1, r0; bf sf_wait1
        0xE001, 0x2100,                              # mov #1, r0; mov.b r0, @r1 (SMPC_SF = 1)
        0xE003, 0x2200,                              # mov #3, r0; mov.b r0, @r2 (SMPC_CMD_SSHOFF)
        'sf_wait2:',
        0x6010, 0xC801, ('BF', 'sf_wait2'),          # wait for SSHOFF completion
        ('L', 1, 'src'), ('L', 2, 'dst'),            # r1 = HPUYODT_RAM + tail_off, r2 = 0x060D8030
        ('L', 3, 'n_copy'),                          # r3 = bin_longs
        'cp_loop:',
        0x6016, 0x2202,                              # mov.l @r1+, r0; mov.l r0, @r2
        0x4310, ('BFS', 'cp_loop'), 0x7204,          # dt r3; bf/s cp_loop; add #4, r2
        ('L', 2, 'bss'), ('L', 3, 'n_bss'), 0xE000,  # r2 = bss_start, r3 = bss_longs, r0 = 0
        'bss_loop:',
        0x2202, 0x4310, ('BFS', 'bss_loop'), 0x7204, # mov.l r0, @r2; dt r3; bf/s bss_loop; add #4, r2
        ('L', 1, 'ccr'), 0xE011, 0x2100,             # *(u8*)0xFFFFFE92 = 0x11 (purge+enable cache)
        0x4F26, 0x000B, 0x0009,                      # lds.l @r15+, pr; rts; nop
    ], {
        'file_load': LIT_BOOT_LOAD[1],
        'smpc_sf': SMPC_SF_ADDR,
        'smpc_cmd': SMPC_COMREG_ADDR,
        'src': src_addr,
        'dst': load_addr,
        'n_copy': bin_longs,
        'bss': bss_start,
        'n_bss': bss_longs,
        'ccr': CCR_ADDR,
    })

    # 2. attract_hook(): call bot_on_attract(), then tail-jump to bgm_stop (0x060469D8)
    attract_addr = boot_addr + len(boot_stub)
    assert attract_addr % 4 == 0
    attract_stub = _sh2(attract_addr, [
        0x4F22,                                      # sts.l pr, @-r15
        ('L', 3, 'on_att'), 0x430B, 0x0009,          # jsr bot_on_attract; nop
        ('L', 3, 'bgm_stop'), 0x4F26,                # mov.l bgm_stop, r3; lds.l @r15+, pr
        0x432B, 0x0009,                              # jmp @r3; nop
    ], {
        'on_att': ent['bot_on_attract'],
        'bgm_stop': LIT_ATTRACT_BGM[1],
    })

    # 3. pair_input_hook(r4=task): call is_cpu_controlled(task); if 0 (human), call bot_on_pair_input(task)
    pair_addr = attract_addr + len(attract_stub)
    assert pair_addr % 4 == 0
    pair_stub = _sh2(pair_addr, [
        0x4F22, 0x2F46,                              # sts.l pr, @-r15; mov.l r4, @-r15
        ('L', 3, 'is_cpu'), 0x430B, 0x0009,          # jsr is_cpu_controlled; nop
        0x2008, ('BF', 'is_cpu_ret'),                # tst r0, r0; bf is_cpu_ret (CPU -> keep r0=1)
        0x64F2,                                      # mov.l @r15, r4 (reload task)
        ('L', 3, 'on_pair'), 0x430B, 0x0009,         # jsr bot_on_pair_input; nop
        0xE000,                                      # mov #0, r0 (return 0 = human, skip 0x0601BE8C)
        'is_cpu_ret:',
        0x7F04, 0x4F26, 0x000B, 0x0009,              # add #4, r15; lds.l @r15+, pr; rts; nop
    ], {
        'is_cpu': LIT_IS_CPU[1],
        'on_pair': ent['bot_on_pair_input'],
    })

    stubs = boot_stub + attract_stub + pair_stub
    return stubs, {
        'boot': boot_addr,
        'attract': attract_addr,
        'pair': pair_addr,
        'card': ent['bot_on_card_confirm'],
    }


def apply(prog, hp_bytes, hook_off, hook_end):
    """Patch /0;1 bytearray and append puyo_bot.bin to H_PUYODT.BIN bytes. Returns new H_PUYODT.BIN bytes."""
    blob, meta = load_bot_payload()

    # 1. Append 4-byte-aligned puyo_bot.bin to H_PUYODT.BIN
    hp_out = bytearray(hp_bytes)
    pad = (-len(hp_out)) & 3
    if pad:
        hp_out.extend(b'\x00' * pad)
    tail_off = len(hp_out)
    hp_out.extend(blob)
    if len(hp_out) > HPUYODT_MAX_SIZE:
        raise ValueError(f'H_PUYODT.BIN + bot ({len(hp_out)} B) exceeds {HPUYODT_MAX_SIZE} B original size')

    # 2. Place SH-2 hook stubs inside free /0;1 region (4-byte aligned)
    if hook_off & 3:
        hook_off = (hook_off + 3) & ~3
    stubs, addrs = assemble_hooks(RAM_BASE + hook_off, HPUYODT_RAM + tail_off, meta)
    if hook_off + len(stubs) > hook_end:
        raise ValueError(f'bot hooks ({len(stubs)} B) overflow free slot {hook_off:#x}..{hook_end:#x}')
    prog[hook_off:hook_off + len(stubs)] = stubs

    # 3. Redirect the four verified single-caller literal pool entries
    for (lit_ram, expected), target in (
        (LIT_BOOT_LOAD,   addrs['boot']),
        (LIT_CARD_SFX,    addrs['card']),
        (LIT_ATTRACT_BGM, addrs['attract']),
        (LIT_IS_CPU,      addrs['pair']),
    ):
        at = lit_ram - RAM_BASE
        cur = struct.unpack_from('>I', prog, at)[0]
        if cur != expected:
            raise ValueError(f'/0;1 literal at {lit_ram:#x}: expected {expected:#x}, got {cur:#x}')
        struct.pack_into('>I', prog, at, target)

    return bytes(hp_out)
