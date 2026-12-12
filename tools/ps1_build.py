"""tools/ps1_build.py - Builds the English files for PlayStation Puyo Puyo Tsuu Ketteiban (SLPS-00530).

So far: the romaji of the ASCII menus (OPTION, sound test, ending record) and the COCKATRICE
spelling, as on Saturn, and the memory card title."""
import ps1_iso

EXE = 'SLPS_005.30'

# In-place same-length replacements in the EXE (file offsets; the old bytes are checked)
PS1_STRINGS = (
    (0x13b2, b'SOUSAI',        b'OFFSET'),
    (0x13da, b'RULE HENKA',    b'RULE SET  '),
    (0x16ca, b'MANZAI DEMO',   b'STORY DEMO '),
    (0x171a, b'RENSA SHIBARI', b'CHAIN LIMIT  '),
    (0x1bda, b'MANZAI',        b'STORY '),          # sound test voice group
    (0x1d28, b'MAX RENSA',     b'MAX CHAIN'),
    (0x2c48, b'COOKATRICE',    b'COCKATRICE'),
    (0x7ab41, b'COOK',         b'COCK'),
    (0x7b6e8, b'COOKA',        b'COCKA'),
)

# Memory card title (Shift-JIS, 64-byte field) in the save buffer's header and in the new-file template.
# Loading skips the header, so Japanese and English saves stay interchangeable.
TITLE_JP = 'ぷよぷよ通　決定盤　ＳＡＶＥ　ＤＡＴＡ'.encode('cp932').ljust(64, b'\0')
TITLE_EN = 'ＰＵＹＯ　ＰＵＹＯ　ＴＳＵＵ　ＳＡＶＥ　ＤＡＴＡ'.encode('cp932').ljust(64, b'\0')
PS1_STRINGS += ((0x77914, TITLE_JP, TITLE_EN), (0x7d258, TITLE_JP, TITLE_EN))


def apply_strings(exe):
    for off, old, new in PS1_STRINGS:
        assert len(old) == len(new) and exe[off:off + len(old)] == old, 'string at 0x%x' % off
        exe[off:off + len(new)] = new


def build(src_bin):
    """{disc file name: new contents}"""
    with open(src_bin, 'rb') as f:
        exe = bytearray(ps1_iso.read_file(f, EXE, ps1_iso.parse_iso(f)))
    apply_strings(exe)
    return {EXE: bytes(exe)}
