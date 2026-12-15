# Puyo Puyo 2: PlayStation English Translation

English translation of **Puyo Puyo Tsuu: Ketteiban** (ぷよぷよ通 決定盤, `SLPS-00530`)
for the Sony PlayStation, porting [puyopuy2e](README.md) from the [arcade](README_ARCADE.md),
[Mega Drive](README_MD.md), and [Sega Saturn](README_SATURN.md) builds.

The PlayStation release is an arranged port of the Saturn version. It keeps the voiced story skits
and endings while adding Endless Puyo (Tokoton), three practice courses, new voice actors for Arle
and Schezo, and bonus video titles. Every menu, card, dialog, tutorial, match sprite, and ending
staff roll is redrawn in English.

![Title screen in BizHawk](screenshots/ps1/title_en.png)
![Difficulty select](screenshots/ps1/difficulty_en.png)

## Highlights

### Title logo and Definitive Edition stamp
- Replaces `ぷよぷよ通` with the arcade English `Puyo Puyo 通` logo
- Replaces the tilted `決定盤` stamp with an anti-aliased transparent `DEFINITIVE EDITION` stamp

| Original | English |
|---|---|
| ![Original title](screenshots/ps1/title_jp.png) | ![English title](screenshots/ps1/title_en.png) |

### PS1-only menus, cards, and options
- All six difficulty and practice cards: Saturn's `PRACTICE`, `NORMAL`, and `TSUU` plus the three
  PS1 practice courses (`BEGINNER`, `SKILLED`, `GRADUATE`)
- Memory card dialogs (`OPT/ERR`), Rule Editor (`OPT/EDIT`), and the full Act Against AIDS message
  page (`OPT/AAA`) plus its attract card (`OP/LOGO1`)
- OPTION 1/2 romaji, bonus video titles (`PUYO PUYO TSUU TV AD`, `HIGH-TECH STRATEGY`), and
  translation credits in the custom `SFONT.DAT` icon slots

| Practice courses | Act Against AIDS message |
|---|---|
| ![Practice courses](screenshots/ps1/practice_en.png) | ![Act Against AIDS message](screenshots/ps1/aaa_en.png) |

## What is translated

### Shared with the arcade, Mega Drive, and Saturn versions
- Level select
- Title logo (`Puyo Puyo 通`)
- The 12 attract tutorial pages (Spleen 8x16 text engine), tutorial titles, `ALL CLEAR` box, and
  `HERE` diagram labels
- Gameplay HUD (`PAUSE`, `ALL CLEAR!`, `CHAIN`, `OFFSET`, `YAY!`, `OH NO!`, curry heat labels `EXTRA MILD`
  to `EXTRA HOT`)
- Tower (`PICK YOUR RIVAL`), Nomi's `I'M HERE` portraits, center strips (`HOORAY!`, `OUCH!`), and
  blown-up battle sprites (`YAY!`, `OH NO!`)
- Continue screen (`CONTINUE?`) and Act Against AIDS attract card (`COURAGE AND LOVE` + three
  English bullets)

### Shared with the Mega Drive and Saturn versions
- Mode select (`1 PLAYER PUYO`, `2 PLAYER PUYO`, `ENDLESS PUYO`, `OPTIONS`), 2P rule select and
  descriptions, Rule Editor (`OPT/EDIT` + nuisance values), and OPTION 1/2 romaji (`OFFSET`,
  `RULE SET`, `STORY DEMO`, `CHAIN LIMIT`, `MAX CHAIN`, `COCKATRICE`)

### Shared with the Saturn version
- Difficulty cards (`PRACTICE`, `NORMAL`, `TSUU`), save file select and delete data, Tsuu character
  select (`START!`), bonus video titles (`PUYO PUYO TSUU TV AD`, `HIGH-TECH STRATEGY`), and
  `SHOW/SHOW.FLD` skit art (Nomi's six signs and Cockadoodle's two vertical caption strips)

### PlayStation only
- English captions for the Advanced Techniques bonus video (`HIGH-TECH STRATEGY` in the menu)
- Both Normal mode bad ending pictures in `OP/END.DAT`
- Tilted `DEFINITIVE EDITION` stamp (`OP/DEMO.DAT` 31)
- Practice course cards (`BEGINNER`, `SKILLED`, `GRADUATE`)
- Memory card messages (`OPT/ERR`) and save file title
- Act Against AIDS full message page (`OPT/AAA`) and OPTION item
- `BEST RECORDS` mode labels (`1 PLAYER PUYO`, `ENDLESS PUYO`) and in-match rule banners
  (`NORMAL RULES`, `POINT PUYO`, `HARD PUYO 1`, `HARD PUYO 2`)
- PlayStation-specific five-page ending staff roll across all five endings (`SHOW/SHOW.FLD`),
  reflecting the PS1 voice cast (Minako Ozawa as Arle, Yushiro Otsuka as Schezo) and developer
  (Cosmos Computer)

#### Skits
All 74 skits have timed subtitles, timed to the PlayStation's re-recorded voices. `STORY DEMO` offers:
  - `OFF`: no skits
  - `SUBTITLES`: English subtitles at the bottom (default)
  - `SPEAKER`: English subtitles next to whoever speaks
  - `SIGNS ONLY`: only the translated on-screen signs, no voice subtitles

Small signs and sound effects keep the Japanese artwork with English text alongside it.
Ending dialogue are also subtitled.

### Special Thanks

A bulk of the translations are from Domino054's [translated cutscene videos](https://youtu.be/aKZwf3sSVWM). Thank you for graciously permitting its use!

## Base disc

A raw `.bin`/`.cue` dump with one track (Redump 8314, `SLPS-00530` / `SLPS-91194`):

| File | Size | CRC32 |
|---|---|---|
| `Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin` | 502,810,560 | `45cdf1fa` |

## Patch

Each [release](https://github.com/tbender4/puyopuy2e/releases) has
`puyopuy2e-ps1-vX.Y.bps` (X.Y: the version number) and a patcher for convenience.

The release patch produces a US-region disc. To retain the Japanese region, [build from source](#build-from-source)
with `--region jp`.

### Linux/macOS
```sh
./patch.sh "Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin" puyopuy2e-ps1-vX.Y.bps
```

### Windows
```powershell
powershell -ExecutionPolicy Bypass -File .\patch.ps1 "Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).bin" puyopuy2e-ps1-vX.Y.bps
```

Both write `Puyo Puyo Tsuu - Definitive Edition (USA) (English) (Rev 1).bin` and a matching `.cue`
next to the original. Open the new `.cue` in your emulator.

Both patchers accept a custom output `.bin` as the third argument and write a single-track
MODE2/2352 cue sheet.

A BPS-capable patcher works as well. Copy the original cue sheet and change its `FILE` line
to the patched BIN name.

## Build From Source

A Python script is available (see [technical notes](docs/ps1.md)).

```sh
python3 make_puyopuy2e_ps1.py
```

The defaults are `ps1/` for input and `dist/ps1/` for output.
To use other paths, pass the BIN or its folder first, then the output folder.

### Options
- `--region` sets the disc region to `us` (default) or `jp`.
  - Output filenames use `(USA)` for `us` and `(Japan)` for `jp`.
- `--allow-modified` permits a different CRC32 or sector count for a compatible Rev 1 modification.
  - The BIN must still contain complete 2,352-byte sectors and all files listed in the disc directory.
  - Changes to executable instructions, archive layouts or movie data can prevent a build.

### Generate the release patch

With the Rev 1 BIN in `ps1/`, run this from the repository root.

```sh
python3 make_ips.py --no-arcade --no-md --no-saturn --out dist/patches
```

The output folder contains `puyopuy2e-ps1.bps`, both patchers, the font license and `SHA256SUMS.txt`.

- Use `--ps1 PATH` for a BIN outside `ps1/`.
- Release patches always use the original Japanese Rev 1 BIN and produce US-region output.
- For multi-platform builds, `--roms-dir` sets the parent of `ps1/`. Use `--no-ps1` to skip PlayStation.

## Test

```sh
python3 tools/test_ps1.py [ORIGINAL_BIN]
```

[Test coverage](docs/ps1.md#tests)

## Screenshots

| | Original | English |
|---|---|---|
| Title | ![](screenshots/ps1/title_jp.png) | ![](screenshots/ps1/title_en.png) |
| Act Against AIDS | ![](screenshots/ps1/aids_jp.png) | ![](screenshots/ps1/aids_en.png) |
| Mode select | ![](screenshots/ps1/mode_jp.png) | ![](screenshots/ps1/mode_en.png) |
| Difficulty select | ![](screenshots/ps1/difficulty_jp.png) | ![](screenshots/ps1/difficulty_en.png) |
| Practice courses | ![](screenshots/ps1/practice_jp.png) | ![](screenshots/ps1/practice_en.png) |
| AAA message | ![](screenshots/ps1/aaa_jp.png) | ![](screenshots/ps1/aaa_en.png) |
| Tower & Nomi | ![](screenshots/ps1/tower_jp.png) | ![](screenshots/ps1/tower_en.png) |
| 2P VS match | ![](screenshots/ps1/match_jp.png) | ![](screenshots/ps1/match_en.png) |
| 2P rule select | ![](screenshots/ps1/rules_jp.png) | ![](screenshots/ps1/rules_en.png) |
| Rule editor | ![](screenshots/ps1/editor_jp.png) | ![](screenshots/ps1/editor_en.png) |
| Cutscene caption & subtitles | ![](screenshots/ps1/skit_jp.png) | ![](screenshots/ps1/skit_en.png) |
| Tutorial | ![](screenshots/ps1/tutorial_jp.png) | ![](screenshots/ps1/tutorial_en.png) |
| Adv. Techniques | ![Original video about surviving an early attack](screenshots/ps1/video_jp.png) | ![English captions reading “How to survive an early attack” and “What do their opening moves tell us?”](screenshots/ps1/video_en.png) |
| Low-score ending | ![](screenshots/ps1/bad_end_jp.png) | ![](screenshots/ps1/bad_end_en.png) |

## Credits

- Original arcade translation and hacking: Zanac (Vanni Brutto).
- Mega Drive, Saturn, and PlayStation ports: thomasbender (tbender4).
- Character names: *Super Puyo Puyo 2* English translation by J2e Translations.
- Cutscene sign/caption wording: adapted from Domino054's
  [translated cutscene videos](https://youtu.be/aKZwf3sSVWM).
- Further proofreading and polish by Takaokun.
- Staff roll names: shared Compile staff matched to
  [MobyGames Saturn credits](https://www.mobygames.com/game/13047/puyo-puyo-2/credits/sega-saturn/);
  PS1-specific staff and voice cast (Minako Ozawa, Yushiro Otsuka, Takafumi Tanida, Cosmos
  Computer) taken from the disc's staff roll and cross-checked with VGMdb, Wikipedia, and Behind
  The Voice Actors.
- Text font: [Spleen](https://github.com/fcambus/spleen) 8x16 and 6x12 by Frederic Cambus
  (BSD 2-clause, `font/LICENSE-spleen`).
- *Puyo Puyo Tsuu: Ketteiban* © Compile 1996. No game data is distributed.
