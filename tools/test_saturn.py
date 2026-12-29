#!/usr/bin/env python3
"""Self-contained stdlib-only tests for Sega Saturn modding helpers (saturn_iso, saturn_arch)."""
import os, shutil, stat, struct, sys, tempfile

# Prove pure Python 3 stdlib (no Pillow / external packages)
class _BlockPIL:
    def find_spec(self, name, path=None, target=None):
        if name == 'PIL' or name.startswith('PIL.'):
            raise ImportError('PIL blocked in stdlib-only test')

sys.meta_path.insert(0, _BlockPIL())

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import game_arts, gfx, logo, lz, saturn_arch, saturn_bot, saturn_build, saturn_credits, saturn_cutscenes, saturn_iso, saturn_ui
from saturn_sdk import gen_bindings, hawk as saturn_hawk, hooks as saturn_hooks, sat as saturn_sat, sh2_sim, toolchain as saturn_tc

SATURN_BIN = os.path.join(ROOT, 'saturn', 'PUYO_PUYO_TSU____ (Track 1).bin')
MD_ROM = os.path.join(ROOT, 'Puyo Puyo 2 (Japan) (v1.1).md')

BANKS = (
    'DEMO_G00.BIN', 'DEMO_G01.BIN', 'DEMO_G02.BIN', 'DEMO_G03.BIN', 'DEMO_G04.BIN',
    'DEMO_G05.BIN', 'DEMO_G06.BIN', 'GFILE08.BIN', 'GFILE09.BIN',
    'FACE_G00.BIN', 'FACE_G01.BIN', 'FACE_G02.BIN', 'FACE_G03.BIN',
)


def _make_mini_iso(bin_path, cue_path, track2_path, files):
    """Build a valid 32-sector Mode 1/2352 synthetic ISO-9660 disc + Track 2 + .cue."""
    sectors = [bytearray(saturn_iso.SECTOR_USER) for _ in range(32)]
    pvd = sectors[16]
    pvd[0:6] = b'\x01CD001'
    struct.pack_into('<I', pvd, 156 + 2, 20)
    struct.pack_into('<I', pvd, 156 + 10, 2048)

    pos, lba = 0, 22
    root = sectors[20]
    for name, data in files:
        raw_name = (name + ';1').encode('ascii')
        rec_len = 33 + len(raw_name) + ((33 + len(raw_name)) & 1)
        root[pos] = rec_len
        struct.pack_into('<I', root, pos + 2, lba)
        struct.pack_into('>I', root, pos + 6, lba)
        struct.pack_into('<I', root, pos + 10, len(data))
        struct.pack_into('>I', root, pos + 14, len(data))
        root[pos + 25] = 0
        root[pos + 32] = len(raw_name)
        root[pos + 33:pos + 33 + len(raw_name)] = raw_name
        pos += rec_len
        n_sec = (len(data) + saturn_iso.SECTOR_USER - 1) // saturn_iso.SECTOR_USER
        for i in range(n_sec):
            chunk = data[i * saturn_iso.SECTOR_USER:(i + 1) * saturn_iso.SECTOR_USER]
            sectors[lba + i][:len(chunk)] = chunk
        lba += n_sec

    with open(bin_path, 'wb') as f:
        for s_lba, user in enumerate(sectors):
            f.write(saturn_iso.encode_mode1_sector(s_lba, bytes(user)))
    with open(track2_path, 'wb') as f:
        f.write(b'\x00' * (saturn_iso.SECTOR_RAW * 2))
    with open(cue_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('REM comment mentioning FILE "ignored.bin" BINARY\n')
        f.write(f'FILE "{os.path.basename(bin_path)}" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n')
        f.write(f'FILE "{os.path.basename(track2_path)}" BINARY\n  TRACK 02 AUDIO\n    INDEX 01 00:00:00\n')


def test_mode1_and_iso_patcher():
    sec = saturn_iso.encode_mode1_sector(1234, bytes(range(256)) * 8)
    assert len(sec) == 2352
    assert saturn_iso.verify_mode1_sector(1234, sec)
    assert not saturn_iso.verify_mode1_sector(1235, sec)
    bad = bytearray(sec)
    bad[100] ^= 1
    assert not saturn_iso.verify_mode1_sector(1234, bytes(bad))

    with tempfile.TemporaryDirectory() as td:
        src_dir = os.path.join(td, 'src')
        out_dir = os.path.join(td, 'out')
        os.makedirs(src_dir)
        src_bin = os.path.join(src_dir, 'DISC (Track 1).bin')
        src_cue = os.path.join(src_dir, 'DISC.cue')
        src_t2 = os.path.join(src_dir, 'DISC (Track 2).bin')
        _make_mini_iso(src_bin, src_cue, src_t2, [
            ('A.BIN', b'A' * 5000),  # 3 sectors (6144 B cap)
            ('B.BIN', b'B' * 3000),  # 2 sectors (4096 B cap)
            ('C.BIN', b'C' * 100),   # 1 sector; test 5 points it past the track, as SEGACDDA into the audio
        ])
        # Mark source .bin read-only (common for Redump archival dumps)
        os.chmod(src_bin, stat.S_IREAD)
        try:
            out_bin = os.path.join(out_dir, 'MOD (Track 1).bin')
            out_cue = os.path.join(out_dir, 'MOD.cue')

            # 1. Fresh build from read-only source, shrinking A.BIN 3 -> 1 sector + .cue & Track 2
            #    (a shrunk file keeps its original recorded size, zero-padded)
            saturn_iso.patch_iso(src_bin, out_bin, {'a.bin;1': b'X' * 1000}, out_cue=out_cue)
            assert os.path.isfile(os.path.join(out_dir, 'DISC (Track 2).bin'))
            with open(out_cue, encoding='utf-8') as cf:
                cue_out = cf.read()
            assert 'REM comment mentioning FILE "ignored.bin" BINARY' in cue_out
            assert 'FILE "MOD (Track 1).bin" BINARY' in cue_out
            with open(out_bin, 'rb') as f:
                ents = saturn_iso.parse_iso(f)
                assert saturn_iso.read_iso_file(f, 'A.BIN', ents) == b'X' * 1000 + bytes(4000)
                assert saturn_iso.read_iso_file(f, 'B.BIN', ents) == b'B' * 3000
                for lba in (20, 22, 23, 24):
                    f.seek(lba * 2352)
                    raw = f.read(2352)
                    assert saturn_iso.verify_mode1_sector(lba, raw)
                    if lba in (23, 24):
                        assert raw[16:2064] == b'\x00' * 2048

            # 2. Incremental overlay (fresh=False) preserves A.BIN while patching B.BIN + supports empty file
            saturn_iso.patch_iso(src_bin, out_bin, {'B.BIN': b''}, fresh=False)
            with open(out_bin, 'rb') as f:
                ents = saturn_iso.parse_iso(f)
                assert saturn_iso.read_iso_file(f, 'A.BIN', ents) == b'X' * 1000 + bytes(4000)
                assert saturn_iso.read_iso_file(f, 'B.BIN', ents) == bytes(3000)

            # 3. Incremental overlay can grow A.BIN back up to src_bin's original 3-sector cap (6144 B)
            saturn_iso.patch_iso(src_bin, out_bin, {'A.BIN': b'Z' * 6000}, fresh=False)
            with open(out_bin, 'rb') as f:
                assert saturn_iso.read_iso_file(f, 'A.BIN') == b'Z' * 6000

            # 4. Default fresh=True resets omitted B.BIN cleanly back to vanilla
            saturn_iso.patch_iso(src_bin, out_bin, {'A.BIN': b'Q' * 500})
            with open(out_bin, 'rb') as f:
                ents = saturn_iso.parse_iso(f)
                assert saturn_iso.read_iso_file(f, 'A.BIN', ents) == b'Q' * 500 + bytes(4500)
                assert saturn_iso.read_iso_file(f, 'B.BIN', ents) == b'B' * 3000

            # 5. A file outgrowing its sectors moves to the end of the track, then a new gap; volume size follows
            big = bytes(range(256)) * 17                        # 4352 B > B.BIN's 2 sectors
            saturn_iso.patch_iso(src_bin, out_bin, {'B.BIN': big})
            assert os.path.getsize(out_bin) == (32 + 3 + saturn_iso.POSTGAP) * saturn_iso.SECTOR_RAW
            with open(out_bin, 'rb') as f:
                ents = saturn_iso.parse_iso(f)
                assert ents['B.BIN']['lba'] == 32 and saturn_iso.read_iso_file(f, 'B.BIN', ents) == big
                assert saturn_iso.read_iso_file(f, 'A.BIN', ents)[:5000] == b'A' * 5000
                f.seek(16 * saturn_iso.SECTOR_RAW + 16 + 80)
                pvd_volume = struct.unpack('<I', f.read(4))[0]
            with open(src_bin, 'rb') as f:
                f.seek(16 * saturn_iso.SECTOR_RAW + 16 + 80)
                assert pvd_volume == struct.unpack('<I', f.read(4))[0] + 3 + saturn_iso.POSTGAP
            # an entry past the track's end (SEGACDDA, into the audio track) moves with the growth
            past_bin = os.path.join(td, 'PAST (Track 1).bin')
            shutil.copyfile(src_bin, past_bin)
            os.chmod(past_bin, stat.S_IWRITE | stat.S_IREAD)
            with open(past_bin, 'r+b') as f:
                c = saturn_iso.parse_iso(f)['C.BIN']
                sec = bytearray(saturn_iso._read_sector_user(f, c['dir_sec']))
                struct.pack_into('<I', sec, c['dir_off'] + 2, 40)
                struct.pack_into('>I', sec, c['dir_off'] + 6, 40)
                f.seek(c['dir_sec'] * saturn_iso.SECTOR_RAW)
                f.write(saturn_iso.encode_mode1_sector(c['dir_sec'], bytes(sec)))
            saturn_iso.patch_iso(past_bin, out_bin, {'B.BIN': big})
            with open(out_bin, 'rb') as f:
                assert saturn_iso.parse_iso(f)['C.BIN']['lba'] == 40 + 3 + saturn_iso.POSTGAP

            # 6. Guardrails: overwrite src bin (incl. different casing), overwrite src cue (no orphan bin), bad cue dir
            orphan = os.path.join(src_dir, 'ORPHAN.bin')
            alt_case_src = os.path.join(src_dir, 'disc (track 1).bin')
            checks = [
                lambda: saturn_iso.patch_iso(src_bin, src_bin, {'A.BIN': b'1'}),
                lambda: saturn_iso.patch_iso(src_bin, orphan, {'A.BIN': b'1'}, out_cue=src_cue),
                lambda: saturn_iso.patch_iso(src_bin, out_bin, {'A.BIN': b'1'}, out_cue=os.path.join(td, 'bad.cue')),
            ]
            if os.name == 'nt':
                checks.append(lambda: saturn_iso.patch_iso(src_bin, alt_case_src, {'A.BIN': b'1'}, fresh=False))
            for fn in checks:
                try:
                    fn()
                except ValueError:
                    pass
                else:
                    raise AssertionError('expected ValueError guardrail')
            assert not os.path.exists(orphan), 'failed out_cue check should not leave orphan out_bin'
        finally:
            os.chmod(src_bin, stat.S_IWRITE | stat.S_IREAD)
    print('PASS Mode 1/2352 codec + ISO-9660 patcher (fresh, incremental, shrink, read-only, cue, guardrails)')


def test_lzss_arch_and_vdp1_units():
    # Edge cases: empty, 1-3 bytes, RLE overlap (dist=1), max match (66 B), ring wrap (>1024 B), bytearray input
    cases = [
        b'',
        b'A',
        b'AB',
        b'ABC',
        bytearray(b'XYZXYZXYZ123456'),
        b'A' * 200,
        b'ABCD' * 400,
        bytes((i * 37) & 0xFF for i in range(2500)) + b'\x00' * 130 + b'PUYO' * 40,
    ]
    for c in cases:
        comp = saturn_arch.bits_compress(c)
        dec, end = saturn_arch.bits_decompress(comp, 0)
        assert dec == bytes(c) and end == len(comp), f'LZSS round-trip failed for len={len(c)}'

    # Synthetic H_PUYODT archive: unpack -> untouched repack -> edit chunk -> 64 KB overflow check
    c0, c1 = saturn_arch.bits_compress(b'HELLO' * 10), saturn_arch.bits_compress(b'WORLD' * 8)
    hp_buf = bytearray(8)
    o0 = len(hp_buf); hp_buf.extend(c0); hp_buf.extend(b'\x00' * ((-len(hp_buf)) & 3))
    o1 = len(hp_buf); hp_buf.extend(c1); hp_buf.extend(b'\x00' * ((-len(hp_buf)) & 3))
    struct.pack_into('>II', hp_buf, 0, o0, o1)
    hp = saturn_arch.unpack_hpuyodt(bytes(hp_buf))
    assert saturn_arch.pack_hpuyodt(hp) == bytes(hp_buf)
    hp['chunks'][1] = bytearray(b'ENGLISH!' * 6)
    hp_mod = saturn_arch.unpack_hpuyodt(saturn_arch.pack_hpuyodt(hp))
    assert bytes(hp_mod['chunks'][0]) == b'HELLO' * 10 and bytes(hp_mod['chunks'][1]) == b'ENGLISH!' * 6
    try:
        hp['chunks'][0] = bytearray(os.urandom(70000))
        saturn_arch.pack_hpuyodt(hp)
    except ValueError:
        pass
    else:
        raise AssertionError('expected 64 KB overflow ValueError for H_PUYODT')

    # Synthetic .BIN bank: leading zero slot, shared descriptor list, LZSS chunks, 4-byte-aligned raw entry
    lz0 = saturn_arch.bits_compress(b'TILE' * 16)
    lz1 = saturn_arch.bits_compress(b'MAP!' * 20)
    raw_font = bytes(range(64))
    # Table (4 slots = 8 B): [0]=0, [1]=desc0, [2]=desc0 (shared), [3]=raw_font
    # desc0 at 8: (0xC000, 0x0100, lz0_off), (0xC000, 0x0200, lz1_off), 0xFFFF -> 14 B (ends at 22)
    b_buf = bytearray(22)
    lz0_off = len(b_buf); b_buf.extend(lz0)
    b_buf.extend(b'\x00' * ((-len(b_buf)) & 3))
    raw_off = len(b_buf); b_buf.extend(raw_font)
    lz1_off = len(b_buf); b_buf.extend(lz1)
    struct.pack_into('>4H', b_buf, 0, 0, 8, 8, raw_off)
    struct.pack_into('>HHHHHHH', b_buf, 8, 0xC000, 0x0100, lz0_off, 0xC000, 0x0200, lz1_off, 0xFFFF)
    bank = saturn_arch.unpack_bank(bytes(b_buf))
    assert bank['table'] == [None, ('desc', 0), ('desc', 0), ('raw', 0)]
    assert saturn_arch.pack_bank(bank) == bytes(b_buf)
    bank['chunks'][0] = bytearray(b'NEW!' * 16)
    bank['raw'][0] = bytearray(b'\xAA' * 32)
    repacked = saturn_arch.pack_bank(bank)
    assert struct.unpack_from('>H', repacked, 6)[0] % 4 == 0
    bank2 = saturn_arch.unpack_bank(repacked)
    assert bytes(bank2['chunks'][0]) == b'NEW!' * 16 and bytes(bank2['raw'][0]) == b'\xAA' * 32
    try:
        bank['raw'][0] = bytearray(70000)
        saturn_arch.pack_bank(bank)
    except ValueError:
        pass
    else:
        raise AssertionError('expected 64 KB overflow ValueError for bank')

    # Synthetic VDP1 <-> MD tiles round-trip across mixed sprite sizes
    specs = [(4, 4), (3, 2), (1, 1), (2, 3)]
    raw_tiles = bytes((i * 19 + 7) & 0xFF for i in range(sum(w * h * 32 for w, h in specs)))
    vdp1 = saturn_arch.tiles_to_sprites(raw_tiles, specs)
    back = saturn_arch.sprites_to_tiles(vdp1, specs)
    assert bytes(back) == raw_tiles
    print('PASS Bits Lab 10/6 LZSS + H_PUYODT/.BIN archive + per-sprite VDP1 unit tests')


def _sim_sh2_text_put(code_bytes, base_pc, mem, r4_task, r5_code):
    """Run saturn_build.assemble_text_put through the shared SH-2 simulator."""
    sh2_sim.run_sh2(code_bytes, base_pc, mem=mem, regs={4: r4_task, 5: r5_code}, sentinel_pr=0x06011794)


def test_sh2_text_put_sim():
    code = saturn_build.assemble_text_put()
    assert len(code) <= saturn_build.TEXT_PUT_END - saturn_build.TEXT_PUT
    mem = {}
    # Populate LUT at 0x0607726C (1bpp nibble -> 4bpp 0xF/0x0 u16)
    for nib in range(16):
        w = sum((0xF << (4 * (3 - b))) for b in range(4) if (nib >> (3 - b)) & 1)
        mem[0x0607726C + nib * 2], mem[0x0607726C + nib * 2 + 1] = w >> 8, w & 0xFF
    # Populate mock font at 0x00293000 with distinct patterns for 'A' (0x41) and 'B' (0x42)
    font_base = 0x00293000
    glyph_a = bytes([0x81, 0x42, 0x24, 0x18] * 4)
    glyph_b = bytes([0xFF, 0x00] * 8)
    for i, b in enumerate(glyph_a): mem[font_base + 0x41 * 16 + i] = b
    for i, b in enumerate(glyph_b): mem[font_base + 0x42 * 16 + i] = b
    # Init mock task struct at 0x06090000: cursor=(X=21,Y=6)=0x1506, count=0, font_base, tile_base=0x8780
    task = 0x06090000
    for off, fmt, val in ((0x18, '>H', 0x1506), (0x50, '>H', 0), (0x64, '>I', font_base), (0x6A, '>H', 0x8780)):
        for i, b in enumerate(struct.pack(fmt, val)): mem[task + off + i] = b

    def rd32(a): return struct.unpack('>I', bytes(mem.get(a + i, 0) for i in range(4)))[0]
    def rd16(a): return (mem.get(a, 0) << 8) | mem.get(a + 1, 0)
    nt = lambda x, y: 0x25E10000 + (((y << 6) + x) << 2)

    # 1. Draw 'A' at (21, 6): cache miss -> tiles 0x8780/0x8781, count -> 2, cursor -> (22, 6)
    _sim_sh2_text_put(code, saturn_build.RAM_BASE + saturn_build.TEXT_PUT, mem, task, ord('A'))
    assert rd16(task + 0x50) == 2 and rd16(task + 0x18) == 0x1606 and rd16(0x0608D774) == ord('A')
    assert rd32(nt(21, 6)) == 0x8780 and rd32(nt(21, 7)) == 0x8781
    assert rd32(0x25E0F000) == 0xF000000F and rd32(0x25E0F004) == 0x0F0000F0  # top tile rows 0..1
    assert rd32(0x25E0F03C) == 0x000FF000  # bottom tile row 15 (0x18)

    # 2. Draw space (0x20) at (22, 6): allocates all-zero transparent tiles 0x8782/0x8783, count -> 4
    _sim_sh2_text_put(code, saturn_build.RAM_BASE + saturn_build.TEXT_PUT, mem, task, 0x20)
    assert rd16(task + 0x50) == 4 and rd16(task + 0x18) == 0x1706 and rd16(0x0608D776) == 0x20
    assert rd32(nt(22, 6)) == 0x8782 and rd32(nt(22, 7)) == 0x8783
    assert all(mem.get(0x25E0F040 + i, 0) == 0 for i in range(64))

    # 3. Draw 'A' again at (23, 6): cache hit -> reuses 0x8780/0x8781, count stays 4
    _sim_sh2_text_put(code, saturn_build.RAM_BASE + saturn_build.TEXT_PUT, mem, task, ord('A'))
    assert rd16(task + 0x50) == 4 and rd16(task + 0x18) == 0x1806
    assert rd32(nt(23, 6)) == 0x8780 and rd32(nt(23, 7)) == 0x8781

    # 4. Draw 'B' at (24, 6): cache miss -> tiles 0x8784/0x8785 at 0x25E0F080, count -> 6
    _sim_sh2_text_put(code, saturn_build.RAM_BASE + saturn_build.TEXT_PUT, mem, task, ord('B'))
    assert rd16(task + 0x50) == 6 and rd16(task + 0x18) == 0x1906 and rd16(0x0608D778) == ord('B')
    assert rd32(nt(24, 6)) == 0x8784 and rd32(nt(24, 7)) == 0x8785
    assert rd32(0x25E0F080) == 0xFFFFFFFF and rd32(0x25E0F0BC) == 0x00000000  # top row 0 & bottom row 15
    print(f'PASS SH-2 text_put behavioral simulation ({len(code)} B, miss/space/hit/2nd-glyph verified)')


def test_sh2_skit_hook():
    """Simulate saturn_build.skit_hook across STORY_VALUE 0..3 and an unmarked script."""
    base = saturn_build.RAM_BASE + saturn_build.STORY_AT
    code = saturn_build.skit_hook(base)
    tramp_off = 0x20
    targets = (0x1111, 0x2222, 0x3333)

    def run(mode, marked=True):
        mem = {saturn_build.STORY_VALUE: mode}
        scr = saturn_build.SKIT_SCRIPT
        if marked:
            mem[scr + 5] = 0x02
            mem[scr + 6], mem[scr + 7] = tramp_off & 0xFF, tramp_off >> 8
            tramp = bytes([0x02, 0x99, 0x99]) + b''.join(struct.pack('<H', t) for t in targets) + saturn_cutscenes.SUBTITLE_MARK
            for i, b in enumerate(tramp):
                mem[scr + tramp_off + i] = b
        res = sh2_sim.run_sh2(code, base, mem=mem, mocks={saturn_build.SKIT_LOAD: lambda m, r: 0x42})
        assert res['regs'][0] == 0x42
        return (mem.get(scr + tramp_off + 1, 0) | (mem.get(scr + tramp_off + 2, 0) << 8)) if marked else None

    assert run(0) == 0x9999 and run(1) == targets[0] and run(2) == targets[1] and run(3) == targets[2]
    assert run(1, marked=False) is None
    print(f'PASS SH-2 skit_hook behavioral simulation ({len(code)} B, STORY_VALUE 0..3 + unmarked verified)')


def test_sh2_subtitle_sprite_hook():
    """Simulate saturn_build.subtitle_sprite_hook across normal sprite, screen-space subtitle, and TRACK_CAM_X."""
    base = saturn_build.RAM_BASE + saturn_build.SUBTITLE_SPRITE_AT
    code = saturn_build.subtitle_sprite_hook(base)
    assert saturn_build.SUBTITLE_SPRITE_AT + len(code) <= saturn_build.TUT_SCRIPT_AT
    s16 = lambda v: v - 65536 if v >= 32768 else v

    def run(prio, x, y, w, h, scale_x=0x00010000, cx1=0, cx2=0):
        mem = {}
        r15, param = 0x060FF000, 0x060F0000
        def w16(a, v): mem[a], mem[a + 1] = (v >> 8) & 0xFF, v & 0xFF
        def w32(a, v):
            for i in range(4):
                mem[a + i] = (v >> (24 - 8 * i)) & 0xFF
        def r16(a): return (mem.get(a, 0) << 8) | mem.get(a + 1, 0)
        w32(r15 + 0x14, param); w32(r15 + 0x08, w); w32(r15 + 0x04, h)
        w16(param + 2, x & 0xFFFF); w16(param + 4, y & 0xFFFF); w32(param + 8, scale_x)
        mem[param + 0x11] = prio
        w32(0x060D3320, cx1 & 0xFFFFFFFF); w32(0x060D3338, cx2 & 0xFFFFFFFF)
        res = sh2_sim.run_sh2(code, base, mem=mem, regs={15: r15})
        return res['dest'], res['regs'][4], tuple(s16(r16(0x0607B480 + 2 * i)) for i in range(4))

    # 1. Normal sprite (prio != 7): reproduces r4 = *cx1 + *cx2 and returns to 0x060544A4
    dest, r4, _ = run(prio=4, x=160, y=218, w=152, h=14, cx1=0x00100000, cx2=0x00050000)
    assert dest == 0x060544A4 and r4 == 0x00150000
    # 2. Screen-space subtitle (prio == 7, scale_x == 1.0): ignores camera, writes exact (x, y, w-1, h-1)
    dest, _, cmd = run(prio=7, x=160, y=218, w=152, h=14, scale_x=0x00010000, cx1=-48 << 16)
    assert dest == 0x06054542 and cmd == (160, 218, 151, 13), cmd
    # 3. TRACK_CAM_X subtitle (prio == 7, scale_x == 2.0): subtracts negative cam_x (-48 -> +48) and keeps 1:1
    dest, _, cmd = run(prio=7, x=160, y=218, w=200, h=14, scale_x=0x00020000, cx1=-48 << 16, cx2=0)
    assert dest == 0x06054542 and cmd == (208, 218, 199, 13), cmd
    print(f'PASS SH-2 subtitle_sprite_hook behavioral simulation ({len(code)} B, normal/screen-space/TRACK_CAM_X verified)')


def test_saturn_ui_units():
    # 1. patch_vdp2_screen: keeps untouched tiles/art intact, deduplicates glyphs, enforces VRAM cap
    tiles = bytearray(20 * 32)
    tiles[1 * 32:2 * 32] = b'\x77' * 32   # preserved border tile 1
    tiles[2 * 32:3 * 32] = b'\x88' * 32   # old Japanese text tile 2 (erased -> reusable)
    tmap = bytearray(10 * 4 * 2)
    struct.pack_into('>H', tmap, 0, 1)    # (0,0) kept border
    struct.pack_into('>H', tmap, 2, 2)    # (1,0) erased old text
    saturn_ui.patch_vdp2_screen(tiles, tmap, 10, 4, [(1, 0, 9, 4)], [(2, 1, 'AA')], outline=1)
    assert tiles[1 * 32:2 * 32] == b'\x77' * 32 and struct.unpack_from('>H', tmap, 0)[0] == 1
    assert struct.unpack_from('>H', tmap, 2)[0] == 0  # erased cell zeroed
    # Two 'A's with outline must share tiles (<= 4 unique tiles for 2x2 cells)
    t_a0 = struct.unpack_from('>H', tmap, (1 * 10 + 2) * 2)[0]
    t_a1 = struct.unpack_from('>H', tmap, (1 * 10 + 3) * 2)[0]
    assert t_a0 > 1 and t_a0 == t_a1
    # VRAM budget overflow must raise ValueError
    tiny_tiles = bytearray(3 * 32)
    tiny_map = bytearray(10 * 2 * 2)
    try:
        saturn_ui.patch_vdp2_screen(tiny_tiles, tiny_map, 10, 2, [(0, 0, 10, 2)], [(0, 0, 'ABCD')])
    except ValueError:
        pass
    else:
        raise AssertionError('expected VRAM overflow ValueError')

    # 2. _patch_hp0_hardness preserves digits 0..19 & curves 20..35, writes 36..75
    hp0 = bytearray(76 * 32)
    hp0[:36 * 32] = b'\x55' * (36 * 32)
    saturn_ui._patch_hp0_hardness(hp0)
    assert hp0[:36 * 32] == b'\x55' * (36 * 32) and any(hp0[36 * 32:])

    # 3. _patch_slot_label packs 2x2 row-major blocks with full 1px left outline when room exists
    s77 = bytearray(24 * 32)
    saturn_ui._patch_slot_label(s77, 'NEW GAME', 6)
    assert any(s77[:4 * 32]) and not any(s77[20 * 32:])  # trailing 2 blank blocks
    # First column of pixels in tile 0 (row 0..15) should include outline pixel (1) thanks to x_shift=1
    assert 1 in [b >> 4 for b in s77[0:32:4]]

    # 4. apply_demo_g02_start + apply_demo_g02_nomi preserve surrounding tiles, arrow cap/tip, & flea
    g2_t = bytearray(0xB0 * 32)
    g2_t[1 * 32:0x19 * 32] = b'\x33' * (0x18 * 32)
    g2_t[0x50 * 32:0xA1 * 32] = b'\x44' * (0x51 * 32)
    g2_t[0xAA * 32:] = b'\x66' * (0x06 * 32)
    # Seed Nomi bottom tiles (rows 16..23) with sentinel 0x55 so we verify arrow cap/tip kept & kana dust cleared
    g2_t[0xA7 * 32:0xAA * 32] = b'\x55' * (3 * 32)
    g2_m = bytearray(12 * 5 * 2)
    saturn_ui.apply_demo_g02_start(g2_t, g2_m)
    saturn_ui.apply_demo_g02_nomi(g2_t)
    assert g2_t[1 * 32:0x19 * 32] == b'\x33' * (0x18 * 32)
    assert g2_t[0x50 * 32:0xA1 * 32] == b'\x44' * (0x51 * 32) and g2_t[0xAA * 32:] == b'\x66' * (0x06 * 32)
    nomi_bot = [[0] * 24 for _ in range(8)]
    for tx in range(3):
        blk = gfx.tile_get(g2_t, 0xA7 + tx)
        for y in range(8):
            nomi_bot[y][tx * 8:tx * 8 + 8] = blk[y]
    # Row 17 (bot y=1): arrow cap (11..12) preserved (5); row 18 (bot y=2): arrow (10..12) preserved, kana dust (7..8, 15..18) cleared to 7
    assert all(nomi_bot[1][x] == 5 for x in (11, 12)) and all(nomi_bot[2][x] == 5 for x in (10, 11, 12))
    assert all(nomi_bot[2][x] == 7 for x in (7, 8, 15, 16, 17, 18))
    # Rows 19..23 (bot y=3..7) must remain completely untouched (5)
    assert all(nomi_bot[y][x] == 5 for y in range(3, 8) for x in range(24))
    used_ids = {struct.unpack_from('>H', g2_m, i)[0] for i in range(0, len(g2_m), 2)}
    assert used_ids <= ({0} | set(range(0x19, 0x50))) and len(used_ids) > 10
    # 5. apply_demo_g01_nomi preserves dot (0), arrows (1..3, 0x32), blank (0x16), and writes YAY!/OH NO!
    g1_t = bytearray(51 * 32)
    g1_t[0:4 * 32] = b'\xAA' * (4 * 32)
    g1_t[0x32 * 32:0x33 * 32] = b'\xBB' * 32
    g1_m = bytearray(struct.pack('>53H', *range(53)))
    saturn_ui.apply_demo_g01_nomi(g1_t, g1_m)
    assert g1_t[0:4 * 32] == b'\xAA' * (4 * 32) and g1_t[0x32 * 32:0x33 * 32] == b'\xBB' * 32
    assert not any(g1_t[0x16 * 32:0x17 * 32])
    m_words = struct.unpack('>53H', g1_m)
    assert m_words[:4] == (0, 1, 2, 3) and m_words[52] == 52
    assert set(m_words[4:52]) <= set(range(0x04, 0x32)) and len(set(m_words[4:52])) > 20
    print('PASS Milestone C saturn_ui synthetic unit tests (VDP2 screen, hardness, slot, START!, Nomi x2)')


def test_game_arts():
    """Game Arts codecs: synthetic LZSS/map round trips, then the real PUYOSHOW.FLD and
    EFFECT.DAT rebuilt byte for byte from their parsed parts."""
    for data in (b'', b'a', bytes(5000), bytes(range(256)) * 40, os.urandom(3000) + bytes(3000), os.urandom(4090) * 2):
        assert game_arts.lzss_decompress(game_arts.lzss_compress(data))[0] == data
        small = game_arts.lzss_compress_small(data)
        assert game_arts.lzss_decompress(small)[0] == data and len(small) <= len(game_arts.lzss_compress(data))
    cells = [0x00020001] * 70 + [0x00020002, 0x40020003] + [0] * 5
    w, h, back, _ = game_arts.map_decode(game_arts.map_encode(7, 11, cells), 0)
    assert (w, h, back) == (7, 11, cells)
    if not os.path.exists(SATURN_BIN):
        print('SKIP Game Arts real-disc round trip (no Track 1)')
        return
    with open(SATURN_BIN, 'rb') as f:
        entries = saturn_iso.parse_iso(f)
        show = saturn_iso.read_iso_file(f, 'PUYOSHOW.FLD', entries)
        effect = saturn_iso.read_iso_file(f, 'EFFECT.DAT', entries)
    ents = game_arts.fld_parse(show)
    assert len(ents) == 158 and game_arts.fld_pack(ents, 2048) == show
    for entry, (block, _) in saturn_credits.ENDINGS.items():
        head, blocks, order = game_arts.container_parse(ents[entry])
        assert game_arts.container_pack(head, blocks, order) == ents[entry]
        assert game_arts.scene_pack(game_arts.scene_parse(blocks[block])) == blocks[block]
    assert game_arts.scene_pack(game_arts.scene_parse(effect)) == effect
    # skit subtitles: offset 5 jumps to a trampoline: `02 bottom`, the targets bottom / speaker / moved
    # for saturn_build.skit_hook, the mark; each block spawns one actor per lane and goes on to the
    # moved first instructions, which jump back after themselves. A lane's code: the prefix, then per line
    # (10 first | 09 blank gap) 0A x y, then 09 frame n and/or (a pan) 27 n y 09 frame n, then 01.
    def check_splice(old_s, s, prefix):
        """the lanes' lines per placement: {block: [(first, last, x, y, frame)]}"""
        end = len(old_s)
        assert s[5:8] == struct.pack('<BH', 2, end) and s[:5] == old_s[:5]
        jump, bottom, speaker, moved = struct.unpack_from('<xHHHH', s, end)
        assert jump == bottom and s[end + 9:end + 11] == saturn_cutscenes.SUBTITLE_MARK
        n = {0x03: 8, 0x13: 3, 0x1B: 3, 0x3F: 8, 0x80: 10}[old_s[5]]   # 3F / 80 (2 bytes) move with what follows
        assert s[moved:moved + n + 3] == old_s[5:5 + n] + struct.pack('<BH', 2, 5 + n)
        assert s[5 + n:end] == old_s[5 + n:] and s[8:5 + n] == b'\x0d' * (n - 3)
        shown = {}
        for block in (bottom, speaker):
            k, out = block, []
            while s[k] == 3:
                actor, pc = struct.unpack_from('<BH', s, k + 1)
                assert actor in saturn_cutscenes.SUBTITLE_IDS_BY_ENTRY.get(entry, saturn_cutscenes.SUBTITLE_IDS) and s[pc:pc + len(prefix)] == prefix
                pc += len(prefix)
                at, blank = 0, None
                while s[pc] != 1:
                    if s[pc] == 0x10:
                        assert at == 0
                        at = struct.unpack_from('<H', s, pc + 1)[0]
                        pc += 3
                    elif s[pc] == 9:                    # (none when a line starts as the last one ends)
                        op, f, gap = struct.unpack_from('<BBH', s, pc)
                        assert op == 9 and blank in (None, f)
                        blank, at = f, at + gap + 1     # 09 f n waits n + 1 frames
                        pc += 4
                    if s[pc] == 0x22:                   # TRACK_CAM_X toggle (scale_x = 2.0)
                        pc += 9
                    op, x, y = struct.unpack_from('<Bhh', s, pc)
                    assert op == 0x0A
                    pc, first, frame = pc + 5, at, None
                    while s[pc] == 9 and frame in (None, s[pc + 1]):
                        frame, at, pc = s[pc + 1], at + struct.unpack_from('<H', s, pc + 2)[0] + 1, pc + 4
                    if s[pc] == 0x22:                   # restore scale_x = 1.0
                        pc += 9
                    out.append((first, at, x, y, frame))
                k += 8
            assert s[k:k + 3] == struct.pack('<BH', 2, moved)
            shown[block] = sorted(out)
        return list(shown.values())
    sub = list(ents)
    saturn_cutscenes.apply_subtitles(sub)
    def sets(show, k):
        """the sprite sets of entry k: itself, or every set of an ending's container"""
        if k in saturn_credits.ENDINGS:
            return [b for b in game_arts.container_parse(show[k])[1] if saturn_cutscenes._is_sprite_set(b)]
        return [show[k]]
    for entry, lines in saturn_cutscenes.SUBTITLES.items():
        old_n = max(len(game_arts.sprites_parse(b)[0]) for b in sets(ents, entry + 1))    # endings: padded to the largest
        n_sets = {len(game_arts.sprites_parse(b)[0]) for b in sets(sub, entry + 1)}
        extra = next(iter(n_sets)) - old_n - 1 - len(lines)                       # SPEAKER-only texts that fit
        assert 0 <= extra <= sum(len(l) > 4 for l in lines)
        assert n_sets == {old_n + 1 + len(lines) + extra}  # + the blank
        prefix = saturn_cutscenes.ENDING_PREFIX if entry + 1 in saturn_credits.ENDINGS else saturn_cutscenes.SUBTITLE_PREFIX
        at_bottom, by_speaker = check_splice(ents[entry], sub[entry], prefix)
        want = sorted(l[:2] for l in lines)
        assert [l[:2] for l in at_bottom] == want == [l[:2] for l in by_speaker]
        assert sorted(l[4] for l in at_bottom) == list(range(old_n + 1, old_n + 1 + len(lines)))
    # the skits cover the first instructions other than an 8-byte spawn: 13 (22), 3F + 40 (28), 1B (114),
    # the endings 80 (+ the 03 after it)
    assert {ents[e][5] for e in saturn_cutscenes.SUBTITLES} >= {0x03, 0x13, 0x3F, 0x1B, 0x80}
    print('PASS Game Arts LZSS/map units + PUYOSHOW.FLD/EFFECT.DAT byte-exact repack + subtitle splice')


def _check_redraw(old, new, parts, keep_rows=0):
    """after redrawing map parts (an int or a set): every tile another map shows holds the same
    pixels, and the first keep_rows cell rows of a single redrawn part look the same"""
    parts = {parts} if isinstance(parts, int) else parts
    t_old = game_arts.lzss_decompress(old['parts'][1])[0]
    t_new = game_arts.lzss_decompress(new['parts'][1])[0]
    for j, p in enumerate(old['parts'][2:], 2):
        if j not in parts:
            for c in saturn_credits.map_cells(p):
                t = (c & 0x7fff) * 32
                assert t_old[t:t + 32] == t_new[t:t + 32]
    if not keep_rows:
        return
    part, = parts
    w, h, c_old, _ = game_arts.map_decode(old['parts'][part], 0)
    c_new = game_arts.map_decode(new['parts'][part], 0)[2]
    assert saturn_cutscenes._map_pixels(t_old, w, h, c_old)[:8 * keep_rows] ==         saturn_cutscenes._map_pixels(t_new, w, h, c_new)[:8 * keep_rows]


def test_real_disc():
    if not os.path.isfile(SATURN_BIN):
        print('SKIP real Saturn disc tests (Track 1 .bin not found)')
        return
    with open(SATURN_BIN, 'rb') as f:
        for lba in (0, 15, 16, 20, 21, 25, 2167, 257864):
            f.seek(lba * saturn_iso.SECTOR_RAW)
            assert saturn_iso.verify_mode1_sector(lba, f.read(saturn_iso.SECTOR_RAW)), f'LBA {lba} mismatch'

        entries = saturn_iso.parse_iso(f)
        assert len(entries) == 210

        hp_raw = saturn_iso.read_iso_file(f, 'H_PUYODT.BIN', entries)
        hp = saturn_arch.unpack_hpuyodt(hp_raw)
        assert len(hp['chunks']) == 80
        assert saturn_arch.pack_hpuyodt(hp) == hp_raw
        hp_re = saturn_arch.pack_hpuyodt(dict(hp, _orig_uncomp=[None] * len(hp['chunks'])))
        assert len(hp_re) <= entries['H_PUYODT.BIN']['sectors'] * saturn_iso.SECTOR_USER
        assert saturn_arch.unpack_hpuyodt(hp_re)['chunks'] == hp['chunks']

        gfile08 = gfile09 = None
        for name in BANKS:
            raw = saturn_iso.read_iso_file(f, name, entries)
            b = saturn_arch.unpack_bank(raw)
            assert saturn_arch.pack_bank(b) == raw, f'{name} untouched repack not bit-for-bit identical'
            b_re = saturn_arch.pack_bank(dict(b, _orig_uncomp=[None] * len(b['chunks'])))
            sec_cap = entries[name]['sectors'] * saturn_iso.SECTOR_USER
            assert len(b_re) <= saturn_arch.LOW_WRAM_SLOT and len(b_re) <= sec_cap, (
                f'{name} repacked {len(b_re)} B exceeds cap {sec_cap} B'
            )
            b2 = saturn_arch.unpack_bank(b_re)
            assert b2['chunks'] == b['chunks'] and b2['raw'] == b['raw']
            if name == 'DEMO_G03.BIN':
                assert [i for i, r in enumerate(b['table']) if r is None] == [0, 1, 10, 11]
            if name == 'GFILE08.BIN':
                gfile08 = b
            if name == 'GFILE09.BIN':
                gfile09 = b
                assert b['table'][7] == ('raw', 0) and len(b['raw'][0]) == 8224
                font_off = struct.unpack_from('>H', b_re, 7 * 2)[0]
                assert font_off % 4 == 0, f'GFILE09[7] font offset {font_off:#x} not 4-byte aligned'
    print('PASS real disc Mode 1/2352 + all 14 .BIN archives bit-for-bit & forced-recompress round-trip')

    if os.path.isfile(MD_ROM):
        with open(MD_ROM, 'rb') as mf:
            md = mf.read()
        md_ko, _ = lz.decompress(md, 0x086A7F)
        sat_ko = bytes(gfile08['chunks'][14])
        assert saturn_arch.tiles_to_sprites(md_ko, saturn_build.KO_BIG_SPECS) == sat_ko
        assert bytes(saturn_arch.sprites_to_tiles(sat_ko, saturn_build.KO_BIG_SPECS)) == md_ko
        assert bytes(gfile09['raw'][0]) == md[0x093D60:0x093D60 + 8224]
        print('PASS real MD v1.1 <-> Saturn VDP1 sprite proof (KO Big) + 1bpp font identity')
    else:
        print('SKIP MD <-> Saturn proof (MD v1.1 ROM not found)')

    # 5. Milestone A+B+C build verification across all 3 logo modes (caps, invariants, blank tiles, VRAM budgets)
    with open(SATURN_BIN, 'rb') as f:
        orig_0 = saturn_iso.read_iso_file(f, '0', entries)
        orig_g04 = saturn_iso.read_iso_file(f, 'DEMO_G04.BIN', entries)
        orig_logo = bytes(saturn_arch.unpack_bank(orig_g04)['chunks'][7])
        orig_hp_lens = [len(c) for c in hp['chunks']]
        orig_show = game_arts.fld_parse(saturn_iso.read_iso_file(f, 'PUYOSHOW.FLD', entries))
        orig_effect = saturn_iso.read_iso_file(f, 'EFFECT.DAT', entries)
        orig_g01_b = saturn_arch.unpack_bank(saturn_iso.read_iso_file(f, 'DEMO_G01.BIN', entries))
        orig_g01_t6, orig_g01_m7 = bytes(orig_g01_b['chunks'][6]), bytes(orig_g01_b['chunks'][7])
        orig_g02_t12 = bytes(saturn_arch.unpack_bank(saturn_iso.read_iso_file(f, 'DEMO_G02.BIN', entries))['chunks'][12])
    groups0 = logo.read_groups(orig_0, saturn_build.LOGO_TABLES[0])
    for mode in logo.MODES:
        repl = saturn_build.build(SATURN_BIN, logo_mode=mode)
        assert len(repl['0']) == entries['0']['size']
        assert repl['0'][0x6d3a6:0x6d3b0] == b'RULE SET  '
        assert repl['0'][0x6d294:0x6d29e] == b'COCKATRICE'
        unpacked = {}
        for name, data in repl.items():
            cap = entries[name]['sectors'] * saturn_iso.SECTOR_USER
            # PUYOSHOW.FLD grows with the skit subtitles: saturn_iso.patch_iso moves it to the end of the track
            assert len(data) <= cap or name == 'PUYOSHOW.FLD', f'{mode} {name}: {len(data)} B exceeds ISO cap {cap} B'
            if name == 'H_PUYODT.BIN':
                assert len(data) <= saturn_arch.LOW_WRAM_SLOT
                hp_new = saturn_arch.unpack_hpuyodt(data)
                assert [len(c) for c in hp_new['chunks']] == orig_hp_lens
                # Verify the Practice (6,7), Normal (16,7) and Tsuu (26,7) cards are translated with intact borders
                for cx, expect_same in ((6, False), (16, False), (26, False)):
                    orig_c = gfx.block_pixels(hp['chunks'][19], hp['chunks'][20], (7 * 40 + cx) * 2, 8, 8, 40)
                    new_c = gfx.block_pixels(hp_new['chunks'][19], hp_new['chunks'][20], (7 * 40 + cx) * 2, 8, 8, 40)
                    assert (new_c == orig_c) == expect_same
                    # outer frame untouched, inner border a solid black line (restored on Tsuu)
                    assert new_c[:2] == orig_c[:2] and new_c[62:] == orig_c[62:]
                    assert all(nr[:2] == or_[:2] and nr[62:] == or_[62:] for nr, or_ in zip(new_c, orig_c))
                    assert all(new_c[i][j] == 1 for i in (2, 61) for j in range(2, 62))
                    assert all(new_c[j][i] == 1 for i in (2, 61) for j in range(2, 62))
            elif name == 'PUYOSHOW.FLD':
                # staff roll: each ending entry fits its 832 KB work RAM slot, credit maps stay 40x50
                show = game_arts.fld_parse(data)
                for entry, (block, first) in saturn_credits.ENDINGS.items():
                    assert len(show[entry]) <= 851968
                    scene = game_arts.scene_parse(game_arts.container_parse(show[entry])[1][block])
                    for p in range(saturn_credits.PAGES):
                        assert game_arts.map_decode(scene['parts'][first + p], 0)[:2] == (40, 50)
                    # every tile a non-credit map shows is untouched
                    old = game_arts.scene_parse(game_arts.container_parse(orig_show[entry])[1][block])
                    _check_redraw(old, scene, set(range(first, first + saturn_credits.PAGES)))
                # cutscenes: the AIDS card's art above the text is unchanged; Schezo's
                # signs grow (style b: 80x40) with their original pixels kept as a prefix
                old = game_arts.scene_parse(game_arts.container_parse(orig_show[157])[1][0])
                new = game_arts.scene_parse(game_arts.container_parse(show[157])[1][0])
                _check_redraw(old, new, 2, keep_rows=18)    # the card's art above the text
                t107, p107 = game_arts.sprites_parse(show[107])
                o107 = game_arts.sprites_parse(orig_show[107])[1]
                assert p107[:len(o107)] == o107
                assert all(t107[k][1:3] == (80, 40) for k in (52, 53))   # style b: small English above the kana
                assert len(show[107]) <= 45056
            elif name == 'EFFECT.DAT':
                old = game_arts.scene_parse(orig_effect)
                new = game_arts.scene_parse(data)
                assert game_arts.map_decode(new['parts'][3], 0)[:2] == (64, 15)
                _check_redraw(old, new, 3)
            elif name != '0':
                assert len(data) <= saturn_arch.LOW_WRAM_SLOT
                unpacked[name] = saturn_arch.unpack_bank(data)
        # Verify DEMO_G01[6]+[7] preserved dot/arrows (0..3, 0x32) & blank (0x16) while translating YAY!/OH NO!
        g01_t6 = bytes(unpacked['DEMO_G01.BIN']['chunks'][6])
        g01_m7 = bytes(unpacked['DEMO_G01.BIN']['chunks'][7])
        assert len(g01_t6) == len(orig_g01_t6) and len(g01_m7) == len(orig_g01_m7)
        assert g01_t6[:4 * 32] == orig_g01_t6[:4 * 32] and g01_t6[0x32 * 32:] == orig_g01_t6[0x32 * 32:]
        assert not any(g01_t6[0x16 * 32:0x17 * 32])
        assert g01_m7[:8] == orig_g01_m7[:8] and g01_m7[-2:] == orig_g01_m7[-2:]
        assert g01_t6[4 * 32:0x32 * 32] != orig_g01_t6[4 * 32:0x32 * 32]
        # Verify DEMO_G02[12] preserved bg stripes (0x00..0x18) & other 35 portraits (only 0x19..0x4f & Nomi 0xA1..0xA9 patched)
        g02_new = bytes(unpacked['DEMO_G02.BIN']['chunks'][12])
        assert g02_new[:0x19 * 32] == orig_g02_t12[:0x19 * 32]
        assert g02_new[0x50 * 32:0xA1 * 32] == orig_g02_t12[0x50 * 32:0xA1 * 32]
        assert g02_new[0xA1 * 32:0xAA * 32] != orig_g02_t12[0xA1 * 32:0xAA * 32]
        assert g02_new[0xAA * 32:] == orig_g02_t12[0xAA * 32:]
        # Verify blank tiles stay all-zero after replace_blocks
        assert not any(unpacked['DEMO_G06.BIN']['chunks'][13][0x04 * 32:0x05 * 32])
        assert not any(unpacked['DEMO_G03.BIN']['chunks'][17][0x9c * 32:0x9d * 32])
        assert not any(unpacked['GFILE09.BIN']['chunks'][4][0x08 * 32:0x09 * 32])
        # Verify per-mode logo invariants on DEMO_G04[7] and LOGO_TABLES
        logo_chunk = bytes(unpacked['DEMO_G04.BIN']['chunks'][7])
        g0_cnt = struct.unpack_from('>H', repl['0'], groups0[0][0])[0]
        if mode == 'original':
            assert repl['DEMO_G04.BIN'] == orig_g04 and g0_cnt == 4
        elif mode == 'no-red-puyos':
            assert logo_chunk[:0x8a0] != orig_logo[:0x8a0] and logo_chunk[0x8a0:] == orig_logo[0x8a0:]
            assert g0_cnt == 3
            for g in logo.RED_X:
                assert struct.unpack_from('>h', repl['0'], groups0[g][0] + 2)[0] == logo.OFFSCREEN_Y
        else:
            assert logo_chunk[:0x8a0] != orig_logo[:0x8a0] and logo_chunk[0x8a0:0xc00] != orig_logo[0x8a0:0xc00]
            assert logo_chunk[0xc00:] == orig_logo[0xc00:]
            for g in logo.RED_X:
                at = groups0[g][0]
                assert struct.unpack_from('>hB', repl['0'], at + 2) == (logo.RED_Y, (2 << 2) | 1)
        # Verify Milestone B: 2,048 B Spleen font in GFILE09[7] (4-byte aligned) + 12 English tutorial pages
        assert len(unpacked['GFILE09.BIN']['raw'][0]) == 2048
        assert struct.unpack_from('>H', repl['GFILE09.BIN'], 7 * 2)[0] % 4 == 0
        p1_ram = struct.unpack_from('>I', repl['0'], 0x043834)[0]
        p2_ram = struct.unpack_from('>I', repl['0'], 0x043E74)[0]
        assert saturn_build.RAM_BASE + saturn_build.TUT_SCRIPT_AT == p1_ram < p2_ram
        # Walk both rebuilt scripts to verify every op03 resume pointer matches 0xFFFF end
        total_pages = 0
        for start_ram in (p1_ram, p2_ram):
            p = start_ram - saturn_build.RAM_BASE
            while True:
                op = repl['0'][p]
                if op == 0x0D: p += 4
                elif op == 0x03:
                    res = struct.unpack_from('>I', repl['0'], p + 2)[0] - saturn_build.RAM_BASE
                    words = struct.unpack(f'>{(res - (p + 6)) // 2}H', repl['0'][p + 6:res])
                    assert words[-1] == 0xFFFF
                    row_offs = [words[i + 1] for i in range(len(words) - 1) if words[i] == 0xFF02]
                    assert row_offs == [0x01A4 + 0x0180 * r for r in range(len(row_offs))]
                    total_pages += 1; p = res
                elif op == 0x0A: break
                else: p += 2
        assert total_pages == 12
        # Verify STORY DEMO values, SKIT_LOAD_LITS, and OPTION 1/2 credits + Sound Test tile relocation
        prog0 = repl['0']
        assert prog0[saturn_build.STORY_MAX - saturn_build.RAM_BASE] == len(saturn_build.STORY_VALUES) - 1
        hook_ram = saturn_build.RAM_BASE + saturn_build.STORY_AT
        for lit in saturn_build.SKIT_LOAD_LITS:
            assert struct.unpack_from('>I', prog0, lit - saturn_build.RAM_BASE)[0] == hook_ram
        recs_ram = struct.unpack_from('>I', prog0, saturn_build.STORY_SHOW + 0x60 - saturn_build.RAM_BASE)[0]
        for k, v in enumerate(saturn_build.STORY_VALUES):
            s_ram = struct.unpack_from('>I', prog0, recs_ram + 16 * k + 4 - saturn_build.RAM_BASE)[0]
            assert prog0[s_ram - saturn_build.RAM_BASE:s_ram - saturn_build.RAM_BASE + 12] == v.ljust(10) + bytes(2)
        import menu_credits, versions
        want_cred = [versions.VERSIONS['saturn'].upper().replace('.', '{').encode('ascii') + b'\0']
        want_cred += [bytes([0x78 + k]) + h + b'\0' for k, h in enumerate(menu_credits.HANDLES)]
        for tail in saturn_build.CREDIT_TAILS:
            t = tail - saturn_build.RAM_BASE
            assert prog0[t + 64] == 0xff
            for k, want_s in enumerate(want_cred):
                s_off = struct.unpack_from('>I', prog0, t + 8 * (4 + k) + 4)[0] - saturn_build.RAM_BASE
                assert prog0[s_off:s_off + len(want_s)] == want_s
        hp_new = saturn_arch.unpack_hpuyodt(repl['H_PUYODT.BIN'])
        assert len(repl['H_PUYODT.BIN']) == len(saturn_arch.pack_hpuyodt(hp_new))  # default build omits bot tail
        for lit_ram, orig in (saturn_bot.LIT_BOOT_LOAD, saturn_bot.LIT_CARD_SFX,
                              saturn_bot.LIT_ATTRACT_BGM, saturn_bot.LIT_IS_CPU):
            assert struct.unpack_from('>I', prog0, lit_ram - saturn_build.RAM_BASE)[0] == orig
        hp_t51, hp_m52 = hp_new['chunks'][51], hp_new['chunks'][52]
        for k, icon in enumerate((*menu_credits.ICONS, menu_credits.DOT)):
            want_t = bytearray(32)
            gfx.tile_put(want_t, 0, menu_credits.pixels(icon, saturn_build.CREDIT_RED if k == 2 else menu_credits.FILL))
            assert hp_t51[(1 + k) * 32:(2 + k) * 32] == want_t
        assert any(hp_t51[75 * 32:79 * 32])
        assert not any(1 <= struct.unpack_from('>H', hp_m52, i)[0] <= 4 for i in range(0, len(hp_m52), 2))

    # Opt-in bot build: appends puyo_bot.bin, patches the 4 hook literals, and appends "b" to OPTION version
    repl_std = saturn_build.build(SATURN_BIN, logo_mode=logo.DEFAULT_MODE, bot=False)
    repl_bot = saturn_build.build(SATURN_BIN, logo_mode=logo.DEFAULT_MODE, bot=True)
    blob, meta = saturn_bot.load_bot_payload()
    assert len(repl_bot['H_PUYODT.BIN']) <= saturn_bot.HPUYODT_MAX_SIZE
    assert repl_bot['H_PUYODT.BIN'].endswith(blob)
    assert struct.unpack_from('>I', repl_bot['0'], saturn_bot.LIT_CARD_SFX[0] - saturn_build.RAM_BASE)[0] == meta['entries']['bot_on_card_confirm']
    for lit_ram, orig in (saturn_bot.LIT_BOOT_LOAD, saturn_bot.LIT_ATTRACT_BGM, saturn_bot.LIT_IS_CPU):
        patched = struct.unpack_from('>I', repl_bot['0'], lit_ram - saturn_build.RAM_BASE)[0]
        assert saturn_build.RAM_BASE + saturn_build.TUT_SCRIPT_AT <= patched < saturn_build.RAM_BASE + saturn_build.TUT_SCRIPT_END and patched != orig
    want_bot_ver = (versions.VERSIONS['saturn'] + 'b').upper().replace('.', '{').encode('ascii') + b'\0'
    for tail in saturn_build.CREDIT_TAILS:
        t = tail - saturn_build.RAM_BASE
        s_off = struct.unpack_from('>I', repl_bot['0'], t + 8 * 4 + 4)[0] - saturn_build.RAM_BASE
        assert repl_bot['0'][s_off:s_off + len(want_bot_ver)] == want_bot_ver
    for name in repl_std:
        if name not in ('0', 'H_PUYODT.BIN'):
            assert repl_bot[name] == repl_std[name]
    print('PASS Milestone A+B+C Saturn build (3/3 logo modes, SH-2 text/12 tuts, 23 H_PUYODT UIs, START!, opt-in bot)')


def test_ip_region():
    assert saturn_iso.normalize_regions('uj') == 'JU'
    assert saturn_iso.normalize_regions('jtuu') == 'JTU'
    for bad in ('', ' ', 'X', 'JX'):
        try:
            saturn_iso.normalize_regions(bad)
            raise AssertionError(f'accepted bad region {bad!r}')
        except ValueError:
            pass

    # Synthetic 3-sector IP.BIN (2 original regions JT, one mov.l literal pool entry at 0x0e44 -> 0x06002e48)
    ip = bytearray(0x1800)
    ip[0:15] = b'SEGA SEGASATURN'
    ip[0x0040:0x0050] = b'JT              '
    struct.pack_into('>I', ip, 0x00E0, 0x1800)
    ip[0x0E00:0x0E20] = saturn_iso._AREA_BRA + saturn_iso._AREA_MAP['J']
    ip[0x0E20:0x0E40] = saturn_iso._AREA_BRA + saturn_iso._AREA_MAP['T']
    struct.pack_into('>H', ip, 0x0E40, 0xD000)         # mov.l @(0,PC),r0 -> 0x0e44
    struct.pack_into('>I', ip, 0x0E44, 0x06002E48)     # relocated pointer inside SYS_INIT
    struct.pack_into('>H', ip, 0x0E48, 0xD100)         # mov.l @(0,PC),r1 -> 0x0e4c
    struct.pack_into('>I', ip, 0x0E4C, 0x06002000)     # fixed IP base (must NOT move)

    rf = saturn_iso.patch_ip_region(bytes(ip))
    assert rf[0x0040:0x0050] == b'JTUBKAEL        '
    assert struct.unpack_from('>I', rf, 0x0F04)[0] == 0x06002F08
    assert struct.unpack_from('>I', rf, 0x0F0C)[0] == 0x06002000
    assert saturn_iso.patch_ip_region(rf, 'JT') == bytes(ip)

    us = saturn_iso.patch_ip_region(bytes(ip), 'U')
    assert us[0x0040:0x0050] == b'U               '
    assert us[0x0E00:0x0E20] == saturn_iso._AREA_BRA + saturn_iso._AREA_MAP['U']
    assert struct.unpack_from('>I', us, 0x0E24)[0] == 0x06002E28
    assert saturn_iso.patch_ip_region(us, 'JT') == bytes(ip)

    for bad_ip in (
        bytes(ip[:0x17FF]) + b'\x01',                                    # no trailing padding
        bytes(ip[:0x00E0]) + struct.pack('>I', 17 * 2048) + bytes(ip[0x00E4:]),  # overlaps PVD at LBA 16
    ):
        try:
            saturn_iso.patch_ip_region(bad_ip)
            raise AssertionError('accepted invalid IP.BIN')
        except ValueError:
            pass

    # Verify patch_iso(..., region=...) writes valid Mode 1/2352 sectors 0..2 and --fast overlays cleanly
    with tempfile.TemporaryDirectory() as td:
        src_bin = os.path.join(td, 'src.bin')
        out_bin = os.path.join(td, 'out.bin')
        _make_mini_iso(src_bin, os.path.join(td, 'src.cue'), os.path.join(td, 'src2.bin'), [('A.BIN', b'A' * 10)])
        with open(src_bin, 'r+b') as f:
            for lba in range(3):
                f.seek(lba * saturn_iso.SECTOR_RAW)
                f.write(saturn_iso.encode_mode1_sector(lba, bytes(ip[lba * 2048:(lba + 1) * 2048])))
        saturn_iso.patch_iso(src_bin, out_bin, {}, region=saturn_iso.REGION_FREE)
        with open(out_bin, 'rb') as f:
            for lba in range(3):
                f.seek(lba * saturn_iso.SECTOR_RAW)
                raw = f.read(saturn_iso.SECTOR_RAW)
                assert saturn_iso.verify_mode1_sector(lba, raw)
            assert saturn_iso._read_sector_user(f, 0)[0x0040:0x0050] == b'JTUBKAEL        '
        saturn_iso.patch_iso(src_bin, out_bin, {}, fresh=False, region='U')
        with open(out_bin, 'rb') as f:
            assert saturn_iso._read_sector_user(f, 0)[0x0040:0x0050] == b'U               '

    # Real disc IP.BIN round-trip
    if os.path.isfile(SATURN_BIN):
        with open(SATURN_BIN, 'rb') as f:
            orig_ip = b''.join(saturn_iso._read_sector_user(f, lba) for lba in range(3))
        rf_real = saturn_iso.patch_ip_region(orig_ip, saturn_iso.REGION_FREE)
        assert rf_real[0x0040:0x0050] == b'JTUBKAEL        '
        assert rf_real[0x0050:0x0060] == orig_ip[0x0050:0x0060]  # peripherals untouched
        for i, (_, label) in enumerate(saturn_iso.SATURN_AREAS):
            assert rf_real[0x0E00 + i * 32:0x0E00 + (i + 1) * 32] == saturn_iso._AREA_BRA + label
        assert saturn_iso.patch_ip_region(rf_real, 'JT') == orig_ip
    print('PASS Saturn IP.BIN region-free patching and relocation')


def test_saturn_bot_units():
    # SDK bindings must stay in sync with symbols.json, and VERSIONS['saturn'] must not hardcode a 'b' suffix
    import versions
    assert not versions.VERSIONS['saturn'].lower().endswith('b'), versions.VERSIONS['saturn']
    assert gen_bindings.sync(check_only=True) == 0

    blob, meta = saturn_bot.load_bot_payload()
    assert meta['load_addr'] == 0x060D8030
    assert len(blob) == meta['bin_size'] and len(blob) % 4 == 0
    assert meta['bss_start'] % 4 == 0 and meta['bss_size'] % 4 == 0
    assert meta['total_ram'] <= 0x6FD0, f'bot RAM too large: {meta["total_ram"]}'
    ent = meta['entries']
    for name in ('bot_on_card_confirm', 'bot_on_attract', 'bot_on_pair_input'):
        assert meta['load_addr'] <= ent[name] < meta['load_addr'] + meta['bin_size']
    assert meta['bss_start'] <= ent['g_master'] < meta['bss_start'] + meta['bss_size']

    # Verify hook assembly and literal patching on a synthetic /0;1 + H_PUYODT.BIN
    prog = bytearray(0x78000)
    for lit_ram, orig in (saturn_bot.LIT_BOOT_LOAD, saturn_bot.LIT_CARD_SFX,
                          saturn_bot.LIT_ATTRACT_BGM, saturn_bot.LIT_IS_CPU):
        struct.pack_into('>I', prog, lit_ram - saturn_bot.RAM_BASE, orig)
    hp_in = b'\x00\x00\x00\x04' + b'\xAA' * 100
    hp_out = saturn_bot.apply(prog, hp_in, 0x00C500, saturn_build.TUT_SCRIPT_END)
    assert len(hp_out) == len(hp_in) + len(blob) and hp_out.endswith(blob)
    assert struct.unpack_from('>I', prog, saturn_bot.LIT_CARD_SFX[0] - saturn_bot.RAM_BASE)[0] == ent['bot_on_card_confirm']
    for lit_ram, orig in (saturn_bot.LIT_BOOT_LOAD, saturn_bot.LIT_ATTRACT_BGM, saturn_bot.LIT_IS_CPU):
        patched = struct.unpack_from('>I', prog, lit_ram - saturn_bot.RAM_BASE)[0]
        assert 0x06014500 <= patched < saturn_bot.RAM_BASE + saturn_build.TUT_SCRIPT_END and patched != orig

    # Behavioral SH-2 simulation of boot_stub, attract_stub, and pair_stub via unified sh2_sim
    sim_meta = {
        'load_addr': 0x060D8030, 'bin_size': 12, 'bss_start': 0x060D803C, 'bss_size': 8,
        'entries': {'bot_on_card_confirm': 0x060D8040, 'bot_on_attract': 0x060D8050, 'bot_on_pair_input': 0x060D8060},
    }
    stubs, addrs = saturn_bot.assemble_hooks(0x06014500, 0x00221000, sim_meta)

    def smpc_sf_read(mem, a):
        v = mem.get(a, 0)
        if v == 1:
            mem[a] = 0  # SMPC clears SF after 1 poll
        return v

    mmio_r = {saturn_bot.SMPC_SF_ADDR: smpc_sf_read}
    mmio_w = {saturn_bot.SMPC_COMREG_ADDR: lambda mem, a, v, calls: calls.append(('SMPC', v))}

    # 1) boot_stub: file_load -> SSHOFF -> copy payload -> zero BSS -> CCR=0x11
    src_bytes = b'\x11\x22\x33\x44\x55\x66\x77\x88\x99\xAA\xBB\xCC'
    init_boot = {0x00221000 + i: b for i, b in enumerate(src_bytes)}
    init_boot.update({0x060D803C + i: 0xFF for i in range(8)})
    init_boot[saturn_bot.SMPC_SF_ADDR] = 1
    bres = sh2_sim.run_sh2(stubs, 0x06014500, start_pc=addrs['boot'], mem=init_boot, regs={4: 0}, mmio_read=mmio_r, mmio_write=mmio_w)
    assert bres['calls'] == [(saturn_bot.LIT_BOOT_LOAD[1], 0), ('SMPC', 3)]
    assert bytes(bres['mem'][0x060D8030 + i] for i in range(12)) == src_bytes
    assert bytes(bres['mem'][0x060D803C + i] for i in range(8)) == b'\x00' * 8
    assert bres['mem'][saturn_bot.CCR_ADDR] == 0x11

    # 2) attract_stub: calls bot_on_attract, then tail-jumps to bgm_stop
    ares = sh2_sim.run_sh2(stubs, 0x06014500, start_pc=addrs['attract'], regs={4: 0})
    assert ares['calls'] == [(0x060D8050, 0), ('TAIL', saturn_bot.LIT_ATTRACT_BGM[1])]

    # 3) pair_stub: CPU task (r0=1) skips bot_on_pair_input; human task (r0=0) calls it with r4 preserved & returns 0
    cres = sh2_sim.run_sh2(stubs, 0x06014500, start_pc=addrs['pair'], regs={4: 0x06089900},
                           mocks={saturn_bot.LIT_IS_CPU[1]: lambda m, r: 1})
    assert cres['regs'][0] == 1 and cres['calls'] == [(saturn_bot.LIT_IS_CPU[1], 0x06089900)]
    hres = sh2_sim.run_sh2(stubs, 0x06014500, start_pc=addrs['pair'], regs={4: 0x06089900}, mocks={
        saturn_bot.LIT_IS_CPU[1]: lambda m, r: 0,
        0x060D8060: lambda m, r: 0x12345678,  # clobbered r0 must be overwritten with 0
    })
    assert hres['regs'][0] == 0 and hres['calls'] == [(saturn_bot.LIT_IS_CPU[1], 0x06089900), (0x060D8060, 0x06089900)]

    # 4) Verify every hook site in symbols.json against real JP /0;1 (exact loader count)
    if os.path.isfile(SATURN_BIN):
        syms = gen_bindings.load_symbols()
        with open(SATURN_BIN, 'rb') as f:
            real_prog = saturn_iso.read_iso_file(f, '0', saturn_iso.parse_iso(f))
        for name, info in syms['hook_sites'].items():
            saturn_hooks.verify_literal_hook(
                real_prog, int(info['lit_addr'], 16), int(info['expected'], 16),
                expected_loaders=info['expected_loaders'],
            )
    print(f'PASS Saturn Dual-SH2 bot payload ({len(blob)} B + {meta["bss_size"]} B BSS), 6 verified hook sites & unified sh2_sim')


def test_saturn_sdk_units():
    # 1) sh2_sim negative checks: missing PR save around JSR, stack imbalance, callee clobber, unaligned access
    bad_pr = saturn_hooks._sh2(0x06014000, [('L', 3, 'fn'), 0x430B, 0x0009, 0x000B, 0x0009], {'fn': 0x06040000})
    bad_sp = saturn_hooks._sh2(0x06014000, [0x7FFC, 0x000B, 0x0009], {})
    bad_r8 = saturn_hooks._sh2(0x06014000, [0xE801, 0x000B, 0x0009], {})
    bad_al = saturn_hooks._sh2(0x06014000, [0xE101, 0x6012, 0x000B, 0x0009], {})
    for label, blob in (('missing PR save', bad_pr), ('stack imbalance', bad_sp),
                        ('callee clobber', bad_r8), ('unaligned r32', bad_al)):
        try:
            sh2_sim.run_sh2(blob, 0x06014000)
        except AssertionError:
            pass
        else:
            raise AssertionError(f'sh2_sim failed to catch {label}')

    # 2) hooks.verify_literal_hook: exact loader count rejects 2-caller literal when 1 expected, catches OOB/unaligned
    syn = bytearray(0x40)
    # Two mov.l @(disp, PC), r1 at +0x00 and +0x02 loading literal at +0x08 (disp=1 for both!)
    struct.pack_into('>HHI', syn, 0x00, 0xD101, 0xD201, 0)
    struct.pack_into('>I', syn, 0x08, 0x06046D00)
    assert len(saturn_hooks.verify_literal_hook(syn, 0x06008008, 0x06046D00, expected_loaders=2)) == 2
    for bad_call in (
        lambda: saturn_hooks.verify_literal_hook(syn, 0x06008008, 0x06046D00, expected_loaders=1),
        lambda: saturn_hooks.verify_literal_hook(syn, 0x0600800A, 0x06046D00, expected_loaders=1),
        lambda: saturn_hooks.verify_literal_hook(syn, 0x06007FFC, 0x06046D00, expected_loaders=1),
    ):
        try:
            bad_call()
        except ValueError:
            pass
        else:
            raise AssertionError('verify_literal_hook failed to reject invalid hook site')

    # 3) toolchain ELF ISA flag & SH-4 mnemonic checks
    def _mk_elf(isa, mach=42):
        h = bytearray(52)
        h[:6] = b'\x7fELF\x01\x02'
        struct.pack_into('>H', h, 18, mach)
        struct.pack_into('>I', h, 36, isa)
        return bytes(h)
    assert saturn_tc.check_elf_is_sh2(_mk_elf(2)) == 2
    for bad_elf in (_mk_elf(9), _mk_elf(3), _mk_elf(2, mach=8)):
        try:
            saturn_tc.check_elf_is_sh2(bad_elf)
        except ValueError:
            pass
        else:
            raise AssertionError('check_elf_is_sh2 accepted non-SH2 ELF')
    assert saturn_tc.check_no_sh4_opcodes(' 60d8030: 40 0c  shad r0,r0\n 60d8032: f0 00  fadd fr0,fr0\n')
    assert not saturn_tc.check_no_sh4_opcodes(' 60d8030: 60 12  mov.l @r1,r0\n 60d8032: 00 0b  rts\n')

    # 4) hawk tag validation, dump spec mapping, and UTF-8 Lua string encoding
    for bad_tag in ("a'b", 'a*b', '../x', ''):
        try:
            saturn_hawk._validate_tag(bad_tag)
        except ValueError:
            pass
        else:
            raise AssertionError(f'_validate_tag accepted {bad_tag!r}')
    assert saturn_hawk._resolve_dump_spec('avi', '/out')[0] == 'ffmpeg'
    assert saturn_hawk._resolve_dump_spec('avi', '/out')[2].endswith('av.avi')
    assert saturn_hawk._resolve_dump_spec('wav', '/out')[0] == 'wave'
    assert saturn_hawk._resolve_dump_spec('wav', '/out')[2].endswith('av.wav')
    assert saturn_hawk._resolve_dump_spec('nut', '/out')[0] == 'nut'
    assert saturn_hawk._resolve_dump_spec('nut', '/out')[2].endswith('av_0000.nut')
    lua_lit = saturn_hawk._lua_str("C:/Users/Jos\u00e9/O'Brien/")
    assert '\\u' not in lua_lit and 'Jos\u00e9' in lua_lit and "O'Brien" in lua_lit
    old_bh = os.environ.get('BIZHAWK_DIR')
    try:
        with tempfile.TemporaryDirectory() as td:
            fake_exe = os.path.join(td, 'EmuHawk.exe')
            open(fake_exe, 'wb').close()
            os.environ['BIZHAWK_DIR'] = td
            assert saturn_hawk._resolve_hawk() == (os.path.abspath(td), os.path.abspath(fake_exe))
            # _build_cfg works with no config.ini and when overlaying an existing config.ini
            cfg_empty = saturn_hawk._build_cfg(td, os.path.join(td, 'sram'))
            assert cfg_empty['SoundEnabled'] is False and cfg_empty['VSync'] is False
            paths = cfg_empty['PathEntries']['Paths']
            assert any(p['Type'] == 'Firmware' and p['System'] == 'Global_NULL' for p in paths)
            assert any(p['Type'] == 'Save RAM' and p['System'] == 'SAT' and p['Path'].endswith('/sram') for p in paths)
            os.environ['BIZHAWK_DIR'] = os.path.join(td, 'missing')
            try:
                saturn_hawk._resolve_hawk()
                raise AssertionError('accepted missing BIZHAWK_DIR')
            except SystemExit:
                pass
    finally:
        if old_bh is None:
            os.environ.pop('BIZHAWK_DIR', None)
        else:
            os.environ['BIZHAWK_DIR'] = old_bh

    # 5) sat._parse_esb_voice1_layers reads PCM8B & SA[19:16] from byte +3 (not +2)
    esb = bytearray(64)
    struct.pack_into('>H', esb, 10, 16)  # v1_off = 16
    esb[18] = 0                          # 1 layer
    esb[20], esb[21] = 0x30, 0x30        # note lo/hi
    esb[22], esb[23] = 0x00, 0x13        # PCM8B=1 (0x10), SA[19:16]=3 -> SA hi = 0x30000
    struct.pack_into('>HHH', esb, 24, 0x1234, 0, 500)
    ly = saturn_sat._parse_esb_voice1_layers(bytes(esb))[0]
    assert ly['pcm8'] is True and ly['sa'] == 0x31234 and ly['lea'] == 500
    print('PASS Saturn SDK unit & negative checks (sh2_sim, hooks, ELF/SH-4, hawk, ESB)')


if __name__ == '__main__':
    test_mode1_and_iso_patcher()
    test_ip_region()
    test_lzss_arch_and_vdp1_units()
    test_sh2_text_put_sim()
    test_sh2_skit_hook()
    test_sh2_subtitle_sprite_hook()
    test_saturn_bot_units()
    test_saturn_sdk_units()
    test_saturn_ui_units()
    test_game_arts()
    test_real_disc()
    print('All Saturn tests passed (stdlib-only).')
