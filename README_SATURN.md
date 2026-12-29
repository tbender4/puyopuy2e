# Puyo Puyo 2: Sega Saturn English Translation

Port of [puyopuy2e](README.md) to the Sega Saturn release **Puyo Puyo Tsuu** (`T-6601G`, V1.200).
Besides everything shared with [the arcade](README_ARCADE.md), [Mega Drive](README_MD.md),
and [PlayStation](README_PS1.md) versions, the Saturn menus, cards, dialogs, and subtitled
skits are redrawn in English.

![the title in BizHawk](screenshots/saturn/title_en.png)
![the 1P difficulty cards](screenshots/saturn/difficulty_en.png)

## What is translated

### Shared with the arcade, Mega Drive, and PlayStation versions
- title logo
- the 12 attract tutorial pages
- gameplay HUD
- the tower, the win and continue screens
- level select
- Act Against AIDS

### Shared with the Mega Drive and PlayStation versions
- mode select and pause
- 2P rule select and its rule descriptions
- Rule Editor
- options romaji

### Shared with the PlayStation version
- The 1P difficulty cards (`PRACTICE`, `NORMAL`, `TSUU`) and their descriptions
- Save file select and delete data
- Tsuu mode character select
- The sound test's two bonus video titles
- Skit signs and captions (Nomi's signs and Cockadoodle's captions)

### Saturn only
- Backup RAM and controller messages
- The ending staff roll
  - credits sourced from [MobyGames](https://www.mobygames.com/game/13047/puyo-puyo-2/credits/sega-saturn/)

#### Skits
The Saturn version has extensive skits (MANZAI DEMO, now `STORY DEMO`) in both Normal and Tsuu modes. All 74 skits now have timed subtitles with English sprites. Notably:
- Nomi's signs
- Schezo's ヘンタイ / タイヘン signs keep the Japanese (the swap is the joke) with `PERVERT` / `TERRIBLE` above them
- Small signs and sound effects keep the Japanese along with an English subtext

`STORY DEMO` on OPTION 2 has new values:
  - `OFF`: no skits
  - `SUBTITLES`: English subtitles at the bottom (default)
  - `SPEAKER`: English subtitles next to whoever speaks
  - `SIGNS ONLY`: only the translated on-screen signs, no voice subtitles

#### Endings
All endings are subtitled on the bottom like `SUBTITLES` mode.

### Special Thanks

A bulk of the translations are from Domino054's [translated cutscene videos](https://youtu.be/aKZwf3sSVWM). Thank you for graciously permitting its use!

## Base disc

A raw `.bin`/`.cue` dump with two tracks; only Track 1 is changed:

| File | Size | CRC32 |
|---|---|---|
| `PUYO_PUYO_TSU____ (Track 1).bin` | 606,498,480 | `3f966f9d` |
| `PUYO_PUYO_TSU____ (Track 2).bin` | 1,764,000 | |

## Patch

Each [release](https://github.com/tbender4/puyopuy2e/releases) has
`puyopuy2e-saturn-vX.Y.bps` (X.Y: the version number) and a patcher for convenience.

### Linux/macOS
```sh
./patch.sh "PUYO_PUYO_TSU____ (Track 1).bin" puyopuy2e-saturn-vX.Y.bps
```

### Windows
```powershell
powershell -ExecutionPolicy Bypass -File .\patch.ps1 "PUYO_PUYO_TSU____ (Track 1).bin" puyopuy2e-saturn-vX.Y.bps
```

Both write `Puyo Puyo 2 (English) (Track 1).bin` and `Puyo Puyo 2 (English).cue` next to
the original. Open the new `.cue` in your emulator. If you patch into another
folder, copy Track 2 beside the new cue sheet.

A BPS-capable patcher works as well.

## Build From Source

A Python script is available (see [technical notes](docs/saturn.md)).

```sh
python3 make_puyopuy2e_saturn.py ["PUYO_PUYO_TSU____ (Track 1).bin" | FOLDER] [OUT_DIR]
```

The default input is `saturn/` (the `.cue` and Track 2 must sit next to Track 1) and the
default output `dist/saturn/`. The builder copies Track 2 into the output folder.

### Options
- `--logo` picks the title logo as for the other versions (`no-red-puyos` default, `with-red-puyos`, `original`).
- `--region` sets the `IP.BIN` region letters from `JTUBKAEL` (default: `JTUBKAEL`, region-free).
- `--bot` enables the opt-in [Dual-SH2 in-game P1 bot](README_SATURN_BOT.md).
- `--fast` overlays onto an existing output Track 1 instead of copying 606 MB.

### Generate the release patch

With the original Track 1 BIN in `saturn/`, run this from the repository root.

```sh
python3 make_ips.py --no-arcade --no-md --no-ps1 --out dist/patches
```

The output folder contains `puyopuy2e-saturn.bps`, both patchers, the font license and `SHA256SUMS.txt`.

- Use `--saturn PATH` for a BIN outside `saturn/`.
- Add `--saturn-bot` to build a bot-enabled BPS patch (`puyopuy2e-saturn-bot.bps`).
- Repeat `--logo` to build multiple variants. All Saturn release patches are region-free.
- For multi-platform builds, `--roms-dir` sets the parent of `saturn/`. Use `--no-saturn` to skip Saturn.

## Test

```sh
python3 tools/test_saturn.py
```

Put Track 1 in `saturn/` for the disc tests. The optional Mega Drive comparison
uses the v1.1 ROM in the repository root. [Test coverage](docs/saturn.md#tests)

## Screenshots

| | Original | English |
|---|---|---|
| Title | ![](screenshots/saturn/title_jp.png) | ![](screenshots/saturn/title_en.png) |
| Mode select | ![](screenshots/saturn/mode_jp.png) | ![](screenshots/saturn/mode_en.png) |
| 1P difficulty: Normal | ![](screenshots/saturn/difficulty_jp.png) | ![](screenshots/saturn/difficulty_en.png) |
| Tsuu character select | ![](screenshots/saturn/charsel_jp.png) | ![](screenshots/saturn/charsel_en.png) |
| Tower | ![](screenshots/saturn/tower_jp.png) | ![](screenshots/saturn/tower_en.png) |
| Match won | ![](screenshots/saturn/yay_jp.png) | ![](screenshots/saturn/yay_en.png) |
| Continue | ![](screenshots/saturn/continue_jp.png) | ![](screenshots/saturn/continue_en.png) |
| 2P rule select | ![](screenshots/saturn/rules_jp.png) | ![](screenshots/saturn/rules_en.png) |
| Rule editor | ![](screenshots/saturn/editor_jp.png) | ![](screenshots/saturn/editor_en.png) |
| Options page 2: `STORY DEMO` | ![](screenshots/saturn/options2_jp.png) | ![](screenshots/saturn/options2_en.png) |
| Skit subtitles: `SUBTITLES` | ![](screenshots/saturn/skit_jp.png) | ![](screenshots/saturn/skit_subtitles_en.png) |
| Skit subtitles: `SPEAKER` | ![](screenshots/saturn/skit_jp.png) | ![](screenshots/saturn/skit_speaker_en.png) |
| Tutorial | ![](screenshots/saturn/tutorial_jp.png) | ![](screenshots/saturn/tutorial_en.png) |
| Staff roll | ![](screenshots/saturn/credits_jp.png) | ![](screenshots/saturn/credits_en.png) |

## Credits

- Upstream arcade patch and hacking by Zanac (Vanni Brutto).
- Saturn port by thomasbender (tbender4).
- Character names follow the *Super Puyo Puyo 2* English translation by J2e Translations.
- Skit subtitle wording adapted from [Domino054's translated cutscene videos](https://youtu.be/aKZwf3sSVWM).
- Further proofreading and polish by Takaokun.
- Staff roll names follow the [MobyGames Saturn credits](https://www.mobygames.com/game/13047/puyo-puyo-2/credits/sega-saturn/).
- Text fonts are [Spleen](https://github.com/fcambus/spleen) 8x16 and 6x12 by Frederic Cambus
  ([BSD 2-clause license](font/LICENSE-spleen)).
- No game data is distributed.
- [Project credits and license](README.md#credits-and-license)
