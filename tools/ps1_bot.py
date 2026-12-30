"""tools/ps1_bot.py - Installs the opt-in PlayStation 1 in-game P1 bot (hidden code: Up+Start on 3-card screen).

Loads the precompiled little-endian MIPS-I R3000A bot binary (tools/ps1_bot/puyo_bot.bin) as
\\PUYOBOT.BIN;1 in unused trailing Form 1 sectors (LBA 213630..), and installs six verified
instruction hooks in SLPS_005.30 plus ~296 B of MIPS glue in the dead Japanese tutorial script
region (0x8002C468..0x8002C884, 1,052 B freed once apply_text redirects TUT_REFS):

  1. 0x80057AB8 (boot cd_init):          calls cd_init(), file_load("PUYOBOT.BIN", 0x801F4000),
                                         zeroes BSS, calls BIOS FlushCache() A(0x44).
  2. 0x80050150 (3-card confirm SFX):    direct jal bot_on_card_confirm (Up+Start on CARD_SET==0 -> bot on + SFX 0x7B).
  3. 0x80047464 (State 0x01 Attract):    calls bot_on_attract (bot off), tail-jumps to bgm_stop (0x8007BC20).
  4. 0x800476EC (State 0x0E/0x0F Mode):  calls bot_on_attract (bot off), tail-jumps to clear_tasks (0x8004A148).
  5. 0x80033D48 (pair_input is_cpu):     when is_cpu_controlled == 0, calls bot_on_pair_input(task).
  6. 0x800733F4 (frame_render DrawSync): calls bot_on_frame_idle() (VSync-idle Scratchpad slicer),
                                         then tail-jumps to DrawSync(0) (0x8007F8F4).

Pure Python 3 stdlib only at build time; recompile C source via tools/ps1_bot/build_bot.py."""
import json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from ps1_sdk import hooks

BOT_DIR = os.path.join(HERE, 'ps1_bot')
BOT_BIN = os.path.join(BOT_DIR, 'puyo_bot.bin')
BOT_META = os.path.join(BOT_DIR, 'puyo_bot.json')

EXE_RAM_OFF = 0x8001F800
# Dead Japanese tutorial script slot (freed by ps1_build.apply_text; zero overlap with ps1_subs/movie_subs)
STUB_FILE_START = 0xCC68
STUB_FILE_END   = 0xD084

BOT_FILE_NAME = 'PUYOBOT.BIN'
BOT_LBA       = 213630
BOT_RAM_MAX   = 0xA000         # 0x801F4000..0x801FDFFF (below 8 KB stack guard 0x801FE000)

# Verified single-site MIPS `jal` instructions in SLPS_005.30
HOOK_BOOT_CD   = (0x80057AB8, 0x0C01BEDF, 0x8006FB7C)  # jal cd_init in main()
HOOK_CARD_SFX  = (0x80050150, 0x0C00C8A0, 0x80032280)  # jal sfx_play(0x52) in card_confirm
HOOK_ATTRACT   = (0x80047464, 0x0C01EF08, 0x8007BC20)  # jal bgm_stop in State 0x01 Attract
HOOK_MODE_SEL  = (0x800476EC, 0x0C012852, 0x8004A148)  # jal clear_tasks in State 0x0E/0x0F Mode Select
HOOK_PAIR_CPU  = (0x80033D48, 0x0C01A4C4, 0x80069310)  # jal is_cpu_controlled in pair_input
HOOK_DRAW_SYNC = (0x800733F4, 0x0C01FE3D, 0x8007F8F4)  # jal DrawSync(0) in frame_render

FN_FILE_LOAD   = 0x8006FBF4


def load_bot_payload():
    """Load precompiled MIPS-I R3000A bot binary and link metadata."""
    with open(BOT_BIN, 'rb') as f:
        blob = f.read()
    with open(BOT_META, 'r', encoding='utf-8') as f:
        meta = json.load(f)
    if len(blob) != meta['bin_size'] or len(blob) % 4 != 0:
        raise ValueError(f'puyo_bot.bin size mismatch or unaligned: {len(blob)} vs {meta["bin_size"]}')
    if ((len(blob) + 2047) & ~2047) > BOT_RAM_MAX:
        raise ValueError(f'sector-rounded puyo_bot.bin exceeds BOT_RAM_MAX ({BOT_RAM_MAX} B)')
    ram_end = meta['bss_start'] + meta['bss_size']
    if meta['bss_start'] < meta['load_addr'] + len(blob) or ram_end - meta['load_addr'] > BOT_RAM_MAX:
        raise ValueError(f'puyo_bot RAM footprint ({ram_end - meta["load_addr"]} B) exceeds BOT_RAM_MAX ({BOT_RAM_MAX} B)')
    e0, e1, e2, e3, e4, magic = struct.unpack_from('<6I', blob, 0)
    ent = meta['entries']
    assert magic == 0x50533142, f'bad PS1B magic: {magic:#010x}'
    assert (e0, e1, e2, e3, e4) == (
        ent['bot_on_card_confirm'], ent['bot_on_attract'],
        ent['bot_on_pair_input'], ent['bot_on_frame_idle'], ent['g_master'],
    ), 'puyo_bot.bin entry table does not match puyo_bot.json'
    return blob, meta


def assemble_hooks(base_ram, meta):
    """Assemble the 5 MIPS-I hook stubs + filename string. Returns (bytes, addrs_dict)."""
    load_addr = meta['load_addr']
    bss_start = meta['bss_start']
    bss_end = bss_start + meta['bss_size']
    assert meta['bss_size'] > 0 and meta['bss_size'] % 4 == 0
    ent = meta['entries']

    a = hooks.Asm(base_ram)

    # 1. boot_hook(): cd_init(), file_load("PUYOBOT.BIN", load_addr), zero BSS, BIOS FlushCache A(0x44)
    a.label('boot')
    a.addiu('sp', 'sp', -24)
    a.sw('ra', 16, 'sp')
    a.jal(HOOK_BOOT_CD[2]); a.nop()
    a.la('a0', 'fname')
    a.la('a1', load_addr)
    a.jal(FN_FILE_LOAD); a.nop()
    a.la('t0', bss_start)
    a.la('t1', bss_end)
    a.label('bss_loop')
    a.sw('zero', 0, 't0')
    a.addiu('t0', 't0', 4)
    a.bne('t0', 't1', 'bss_loop'); a.nop()
    # BIOS FlushCache() = A(0x44): $t1=0x44, call 0x000000A0
    a.ori('t1', 'zero', 0x44)
    a.ori('t2', 'zero', 0xA0)
    a.jalr('t2'); a.nop()
    a.lw('ra', 16, 'sp')
    a.addiu('sp', 'sp', 24)
    a.jr('ra'); a.nop()

    # 2. attract_hook(): bot_on_attract(), tail-jump bgm_stop
    a.label('attract')
    a.addiu('sp', 'sp', -24)
    a.sw('ra', 16, 'sp')
    a.jal(ent['bot_on_attract']); a.nop()
    a.lw('ra', 16, 'sp')
    a.addiu('sp', 'sp', 24)
    a.j(HOOK_ATTRACT[2]); a.nop()

    # 2b. mode_sel_hook(): bot_on_attract(), tail-jump clear_tasks (State 0x0E/0x0F Mode Select)
    a.label('mode_sel')
    a.addiu('sp', 'sp', -24)
    a.sw('ra', 16, 'sp')
    a.jal(ent['bot_on_attract']); a.nop()
    a.lw('ra', 16, 'sp')
    a.addiu('sp', 'sp', 24)
    a.j(HOOK_MODE_SEL[2]); a.nop()

    # 3. pair_hook(a0=task): if is_cpu_controlled(task) == 0, call bot_on_pair_input(task) and return 0
    a.label('pair')
    a.addiu('sp', 'sp', -24)
    a.sw('ra', 20, 'sp')
    a.sw('s0', 16, 'sp')
    a.move('s0', 'a0')
    a.jal(HOOK_PAIR_CPU[2]); a.nop()
    a.bne('v0', 'zero', 'pair_ret'); a.nop()
    a.move('a0', 's0')
    a.jal(ent['bot_on_pair_input']); a.nop()
    a.move('v0', 'zero')
    a.label('pair_ret')
    a.lw('s0', 16, 'sp')
    a.lw('ra', 20, 'sp')
    a.addiu('sp', 'sp', 24)
    a.jr('ra'); a.nop()

    # 4. idle_hook(a0=mode): run VSync-idle Scratchpad slices, then tail-jump DrawSync(a0)
    a.label('idle')
    a.addiu('sp', 'sp', -24)
    a.sw('ra', 20, 'sp')
    a.sw('s0', 16, 'sp')
    a.move('s0', 'a0')
    a.jal(ent['bot_on_frame_idle']); a.nop()
    a.move('a0', 's0')
    a.lw('s0', 16, 'sp')
    a.lw('ra', 20, 'sp')
    a.addiu('sp', 'sp', 24)
    a.j(HOOK_DRAW_SYNC[2]); a.nop()

    # Null-terminated 4-byte-padded filename string "PUYOBOT.BIN\0"
    a.label('fname')
    code = hooks.asm_bytes(a) + BOT_FILE_NAME.encode('ascii') + b'\x00'
    pad = (-len(code)) & 3
    if pad:
        code += b'\x00' * pad

    addrs = {
        'boot': a.labels['boot'],
        'attract': a.labels['attract'],
        'mode_sel': a.labels['mode_sel'],
        'pair': a.labels['pair'],
        'idle': a.labels['idle'],
        'card': ent['bot_on_card_confirm'],
        'fname': a.labels['fname'],
    }
    return code, addrs


def apply(exe_buf):
    """Patch SLPS_005.30 bytearray in place and return extra_files list [(name, lba, bytes)]."""
    blob, meta = load_bot_payload()
    stub_ram = EXE_RAM_OFF + STUB_FILE_START
    stubs, addrs = assemble_hooks(stub_ram, meta)
    if STUB_FILE_START + len(stubs) > STUB_FILE_END:
        raise ValueError(f'PS1 bot stubs ({len(stubs)} B) overflow dead tutorial slot ({STUB_FILE_END - STUB_FILE_START} B)')
    exe_buf[STUB_FILE_START:STUB_FILE_START + len(stubs)] = stubs

    for (ram_addr, expected, _), target in (
        (HOOK_BOOT_CD,   addrs['boot']),
        (HOOK_CARD_SFX,  addrs['card']),
        (HOOK_ATTRACT,   addrs['attract']),
        (HOOK_MODE_SEL,  addrs['mode_sel']),
        (HOOK_PAIR_CPU,  addrs['pair']),
        (HOOK_DRAW_SYNC, addrs['idle']),
    ):
        hooks.patch_jal(exe_buf, ram_addr, expected, target)

    return [(BOT_FILE_NAME, BOT_LBA, blob)]
