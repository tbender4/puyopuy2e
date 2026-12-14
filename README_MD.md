# Puyo Puyo 2: Mega Drive / Genesis English Translation

Port of [puyopuy2e](README.md) to the Mega Drive release **Puyo Puyo 2** (Japan, v1.1).
Besides everything shared with [the arcade](README_ARCADE.md), [Saturn](README_SATURN.md),
and [PlayStation](README_PS1.md) versions, the Mega Drive menus and screens, which exist
only on this cartridge, are redrawn in English.

![the title in BizHawk](screenshots/md/title_en.png)
![a character profile](screenshots/md/profile_en.png)

## Base ROM

A raw 2 MB dump (no header):

| File | Size | CRC32 |
|---|---|---|
| `Puyo Puyo 2 (Japan) (v1.1).md` | 2,097,152 | `25b7b2aa` |

## Patch

Each [release](https://github.com/tbender4/puyopuy2e/releases) has
`puyopuy2e-md-vX.Y.ips` (X.Y: the version number) and a patcher for convenience.

### Linux/macOS
```sh
./patch.sh "Puyo Puyo 2 (Japan) (v1.1).md" puyopuy2e-md-vX.Y.ips
```

### Windows
```powershell
powershell -ExecutionPolicy Bypass -File .\patch.ps1 "Puyo Puyo 2 (Japan) (v1.1).md" puyopuy2e-md-vX.Y.ips
```

Both write `Puyo Puyo 2 (English) (v1.1).md` next to the original.

An IPS-capable patcher works as well.

## Build From Source

A Python script is available:

```sh
python3 make_puyopuy2e_md.py ["Puyo Puyo 2 (Japan) (v1.1).md" | FOLDER] [OUT_ROM]
```

The default input is this folder and the default output `Puyo Puyo 2 (English) (v1.1).md`
next to the input.

### Logo Customization
- `--logo` picks the title logo as for the other versions (`no-red-puyos` default, `with-red-puyos`, `original`).

### 4P Link
[puyo2mdlink](https://github.com/tbender4/puyo2mdlink) adds four-player link play over the EXT port.
Give the script the ROM it builds to translate it:

```sh
python3 make_puyopuy2e_md.py puyo2_link.md [OUT_ROM]
```

The default output is `Puyo Puyo 2 (English) (v1.1) [4P Link].md` next to the input.
puyo2mdlink is still changing, so there is no patch for this one in the releases.

## What is translated

### Shared with the arcade, Saturn, and PlayStation versions
- title logo
- the 12 attract tutorial pages
- gameplay HUD
- the tower, the win and continue screens
- level select
- Act Against AIDS

### Shared with the arcade version
- the 58 character profiles

### Shared with the Saturn and PlayStation versions
- mode select and pause
- 2P rule select and its rule descriptions
- Rule Editor
- game options

### Mega Drive only
- The 2P join-in banner
- The ending record
- The ending staff roll

## Screenshots

| | Original | English |
|---|---|---|
| Title | ![](screenshots/md/title_jp.png) | ![](screenshots/md/title_en.png) |
| Act Against AIDS | ![](screenshots/md/aids_jp.png) | ![](screenshots/md/aids_en.png) |
| Mode select | ![](screenshots/md/mode_jp.png) | ![](screenshots/md/mode_en.png) |
| Character profile | ![](screenshots/md/profile_jp.png) | ![](screenshots/md/profile_en.png) |
| Continue | ![](screenshots/md/continue_jp.png) | ![](screenshots/md/continue_en.png) |
| 2P rule select | ![](screenshots/md/rules_jp.png) | ![](screenshots/md/rules_en.png) |
| Rule editor | ![](screenshots/md/editor_jp.png) | ![](screenshots/md/editor_en.png) |
| Options | ![](screenshots/md/options_jp.png) | ![](screenshots/md/options_en.png) |
| Tutorial | ![](screenshots/md/tutorial_jp.png) | ![](screenshots/md/tutorial_en.png) |
| Staff roll | ![](screenshots/md/credits_jp.png) | ![](screenshots/md/credits_en.png) |

## Credits and license

- English character profiles from [SEGA AGES Puyo Puyo 2](https://www.nintendo.com/us/store/products/sega-ages-puyo-puyo-2-switch/).
- Upstream arcade patch and hacking by Zanac (Vanni Brutto).
- Mega Drive port by thomasbender (tbender4).
- Character names follow the *Super Puyo Puyo 2* English translation by J2e Translations.
- Staff roll romanization by [MobyGames](https://www.mobygames.com/game/13047/puyo-puyo-2/credits/genesis/).
- Font by Frederic Cambus, [Spleen](https://github.com/fcambus/spleen) 8x16,
  licensed under the [BSD 2-Clause License](font/LICENSE-spleen).
- The title logo uses the "Puyo Puyo" lettering from `assets/puyopuyo_logo.jpg`
  (`logo_puyo.png`, in the colours of the original logo).
- Large lettering in `assets/gfx` was drawn with Poppins Bold (SIL Open Font License).
- *Puyo Puyo 2* © Compile 1994, Sega. No game data is distributed.
- Thomas Bender's contributions are MIT licensed. See [LICENSE](LICENSE) for exclusions,
  including Zanac's upstream code, which has no license.
