"""tools/ps1_credits.py - PlayStation staff roll (SHOW/SHOW.FLD endings 149/151/153/155/157).

All five endings share the same five-page PAT/TBL roll (four 320x400 pages + one 320x224 page),
redrawn with ps1_screens.apply (outline=1, Spleen 8x16 strips). Names matching Saturn keep Saturn's
spellings (tools/saturn_credits.py); PS1-only names were verified against Compile / Puyo Puyo credits."""
import struct
import ps1_lz, ps1_screens

# SHOW/SHOW.FLD container entry -> first PAT entry of the 5-page roll (each page is PAT k, TBL k+1)
ENDINGS = ((149, 17), (151, 9), (153, 35), (155, 28), (157, 2))

# Five pages of (row, x, text) lines on the 16-px row grid (320 px wide = 40 chars)
PAGES = (
    ((0, 16, 'Producer'), (1, 32, 'MOO Niitani'),
     (3, 16, 'Director'), (4, 32, 'Takafumi Tanida'),
     (7, 16, 'Scenario'),
     (8, 32, 'Uemizo'), (8, 184, 'Kasumi Hakuryuho'),
     (9, 32, 'Kenji Kawakita'), (9, 184, 'Guts Nakamatsu'),
     (11, 16, 'Storyboard'),
     (12, 32, 'Kenji Kawakita'), (12, 184, 'RIU'),
     (13, 32, 'Gennosuke Yumi'), (13, 184, 'Nekonyan'),
     (14, 32, 'Jusaburo Sawatari'), (14, 184, 'Kemi'),
     (16, 16, 'Drawings'),
     (17, 32, 'Kenji Kawakita'), (17, 184, 'RIU'),
     (18, 32, 'Dai Gattai Kodama PS'), (18, 208, 'Nekonyan'),
     (19, 32, 'Jusaburo Sawatari'), (19, 184, 'Kemi'),
     (21, 16, 'Music'), (22, 32, 'OHBAYASHI'), (23, 32, 'SATO-SHI')),
    ((0, 32, 'Einosuke Nagao'), (1, 32, 'TAISHOW'), (2, 32, 'Tsuyoshi Matsushima'),
     (4, 16, 'Voice Actors'),
     (5, 24, 'Arle'), (6, 40, 'Minako Ozawa'),
     (7, 24, 'Schezo'), (8, 40, 'Yushiro Otsuka'),
     (10, 24, 'Enemy Voices'),
     (11, 32, 'Kemi'), (11, 184, 'Teruaki Kuji'),
     (12, 32, 'Kagetora'), (12, 184, 'Jemini'),
     (13, 32, 'Guts Nakamatsu'), (13, 184, 'Risakichi'),
     (14, 32, 'Winner'), (14, 184, 'Kyoryu Tansha'),
     (15, 32, 'Wa-kun'), (15, 184, 'Soncho Sawa'),
     (16, 32, 'Tachibana'), (16, 184, 'Kenji Daoh'),
     (17, 32, 'Takin'), (17, 184, 'Inazo Kizukuri'),
     (18, 32, 'Dai Gattai Kodama PS'), (18, 208, 'Migaku'),
     (19, 32, 'Kenji Kawakita'), (19, 184, 'Kerol'),
     (20, 32, 'Kasumi Hakuryuho'), (20, 184, 'Murasaki Syu'),
     (21, 32, 'Yasutoshi Akiyama PS'),
     (22, 32, 'Gallery Glico'), (22, 184, 'Ayame Kizuki'),
     (23, 32, 'TAISHOW'), (23, 184, 'RIU'),
     (24, 32, 'Sakanaya-san')),
    ((1, 16, 'Opening'),
     (2, 32, 'JANUS'), (2, 184, 'Takuya Hirata'),
     (3, 32, 'RIU'),
     (5, 16, 'Ending'),
     (6, 32, 'Kenji Kawakita'), (6, 184, 'RIU'),
     (8, 16, 'Recording & Lighting'),
     (9, 32, 'Studio M'), (10, 32, 'Shinomoto Lighting'),
     (12, 16, 'Casting'), (13, 32, 'Yasutoshi Akiyama PS'),
     (15, 16, 'Manual'),
     (16, 32, 'Rainbow PAPA'),
     (17, 32, 'Kazuto Hisoku'), (17, 184, 'Amon'),
     (18, 32, 'Soncho Sawa'), (18, 184, 'Akira Minazuki'),
     (20, 16, 'Package'), (21, 32, 'Ichi'),
     (23, 16, 'Production Cooperation'), (24, 32, 'Cosmos Computer')),
    ((0, 32, 'Takayuki Hagiwara'), (1, 32, 'Takanori Higashida'),
     (2, 32, 'Michihiro Tsuboi'), (3, 32, 'Bakushi'), (4, 32, 'Masayoshi Sekine'),
     (6, 16, 'Video Production'),
     (7, 32, 'Koji Harimaru'), (8, 32, 'Takuya Hirata'), (9, 32, 'Tatsuo Nakanishi'),
     (11, 16, 'Cooperation'),
     (12, 32, 'Tomotaka Hirajo'), (13, 32, 'Sue -SPS- Tomokazu'),
     (14, 32, 'JUNDU'), (14, 184, 'Zombie Hashizume'),
     (15, 32, 'Yoshito Tezuka'), (15, 184, 'Yusuke Kawatoko'),
     (16, 32, 'UMA*Yunma'), (17, 32, 'Hajime Kagesaki Risa'),
     (18, 32, 'Kasei Komusume Mia'), (19, 32, 'MoMoMo.MoToKi'),
     (20, 32, 'Kentaro "Panotti" Takahashi'),
     (21, 32, 'Tsukasa Soyo (Hungry)'),
     (22, 32, 'Benji Yashiro Lucifer'),
     (23, 32, 'Toshihide "PHANTOM" Kobayashi'),
     (24, 32, 'Koji Miyanoo (M-yanoo)')),
    ((0, 32, 'Noriko "CHARLING" Sato'), (1, 32, 'Cosplayer Kanno'),
     (2, 32, 'Kawasaki SUBZERO'),
     (3, 32, 'Anego Fujimura'), (3, 184, 'LUC Ishii'),
     (4, 32, 'ALDIS'), (4, 184, 'MC YOU'),
     (5, 32, 'Junichi Kitamura'), (5, 184, 'Mai Sakurazuka'),
     (6, 32, 'Shinji Oda'), (6, 184, 'K Takahashi'),
     (7, 32, 'Hige Puyo-man'), (7, 184, 'Sonmin Sawa'),
     (8, 32, 'Hideyuki Kanemoto'), (8, 184, 'Yasuhiro Yoneoka'),
     (9, 32, 'Schezo-o Abe'), (9, 184, 'Koshipi'),
     (10, 32, 'Anii Suzuki')),
)


def page_lines(page, h):
    return [(0, 16 * r, '', 320) for r in range(h)] + [(x, 16 * r, text, 0) for r, x, text in page]


def apply(fld):
    """redraw the five-page staff roll in all five SHOW/SHOW.FLD endings (same-size in place)"""
    out = bytearray(fld)
    off0, sz0 = struct.unpack_from('<2I', out, ENDINGS[0][0] * 8)
    arc0 = bytes(out[off0:off0 + sz0])
    built = []
    for i, page in enumerate(PAGES):
        k = ENDINGS[0][1] + 2 * i
        pat, tbl = ps1_lz.entry(arc0, k), ps1_lz.entry(arc0, k + 1)
        _, _, h = ps1_screens.maps(tbl)[0]
        pat, tbl = ps1_screens.apply(pat, tbl, [page_lines(page, h)], 1, whole_outline=False)
        built.extend((ps1_lz.compress(pat), ps1_lz.compress(tbl)))
    for entry, first in ENDINGS:
        off, sz = struct.unpack_from('<2I', out, entry * 8)
        arc = bytes(out[off:off + sz])
        parts = [arc[e[0]:e[0] + e[1]] if e else None for e in ps1_lz.entries(arc)]
        parts[first:first + len(built)] = built
        packed = ps1_lz.build(parts)
        assert len(packed) <= sz, 'SHOW.FLD %d grows by %d bytes' % (entry, len(packed) - sz)
        out[off:off + sz] = packed + bytes(sz - len(packed))
    return bytes(out)
