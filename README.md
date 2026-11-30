# Puyo Puyo 2 English

English translation of *Puyo Puyo 2* (ぷよぷよ通, Compile 1994) for three Sega platforms
(**Sega C2 Arcade**, **Mega Drive / Genesis**, and **Sega Saturn**), built on
[Zanac's `puyopuy2e` arcade translation](README_ARCADE.md).

| Arcade (Sega C2) | Mega Drive / Genesis | Sega Saturn |
|---|---|---|
| ![Arcade title](screenshots/core_title.png) | ![Mega Drive character profile](screenshots/md/profile_en.png) | ![Saturn subtitled story skit](screenshots/saturn/skit_subtitles_en.png) |

## Quick start

Download the latest IPS / BPS patch and helper scripts (`patch.sh` / `patch.ps1`) from
[Releases](https://github.com/tbender4/puyopuy2e/releases). See each platform's guide for base
dump CRCs, patching steps, and emulator notes:

| Platform | Base ROM / Disc | Guide |
|---|---|---|
| **Arcade (Sega C2)** | `puyopuy2.zip` (MAME set) | [README_ARCADE.md](README_ARCADE.md) |
| **Mega Drive / Genesis** | `Puyo Puyo 2 (Japan) (v1.1).md` | [README_MD.md](README_MD.md) |
| **Sega Saturn** | `PUYO_PUYO_TSU____` (`T-6601G`, V1.200) | [README_SATURN.md](README_SATURN.md) |

## Build from source

Python scripts are available to build each platform's version from source. See the respective
guide above for usage.

### Logo customization
All three builders accept `--logo`:

| `no-red-puyos` (default) | `with-red-puyos` | `original` |
|---|---|---|
| ![no-red-puyos](screenshots/logo_no_red_puyos.png) | ![with-red-puyos](screenshots/logo_with_red_puyos.png) | ![original](screenshots/logo_original.png) |

## What is translated

### Shared across all three versions
- Title logo (`Puyo Puyo 通`, customizable via `--logo`)
- Attract mode tutorial pages
- Gameplay HUD (`CHAIN`, `ALL CLEAR!`, `OFFSET`, `OH NO!`, `JOIN IN!`)
- Tower, level select, win, and continue screens
- Act Against AIDS slogan (`COURAGE AND LOVE`)

### Platform highlights
- **Arcade** ([README_ARCADE.md](README_ARCADE.md))
  - All 58 character profiles (custom 8×16 text engine)
  - Entry and join-in screens
  - 3P/4P linked-cabinet screens (verified with [puyo2link](https://github.com/tbender4/puyo2link))
  - Service menu and recalculated EPROM checksums (`TEST SYSTEM -> MEMORY TEST` passes)
- **Mega Drive** ([README_MD.md](README_MD.md))
  - All 58 character profiles
  - Mode select, pause, 2P rule select and descriptions, Rule Editor, and game options
  - 2P join-in banner, ending record, and romanized staff roll
- **Sega Saturn** ([README_SATURN.md](README_SATURN.md))
  - Mode select, pause, 2P rule select, Rule Editor, and options
  - 1P difficulty cards, Tsuu character select, save/backup RAM and controller messages
  - Sound test video titles and romanized staff roll
  - **All 74 story skits and endings** with timed English subtitles (`SUBTITLES`, `SPEAKER`, `SIGNS ONLY`, `OFF`)

Technical notes on the game and tools: [docs/notes.md](docs/notes.md).

## Support

Original arcade translation by Zanac. Help him out for a couple of :beers: or a :coffee:!<br/>
[![coffee](https://www.buymeacoffee.com/assets/img/custom_images/black_img.png)](https://bmc.link/zanac)

## Credits and license

- Original arcade translation and hacking: Zanac (Vanni Brutto).
- Mega Drive and Saturn ports, arcade enhancements: thomasbender (tbender4).
- Character names: from the *Super Puyo Puyo 2* English translation by J2e Translations.
- Saturn skit subtitles: wording starts from Domino054's
  [translated cutscene videos](https://youtu.be/aKZwf3sSVWM).
- Staff names (Mega Drive and Saturn staff rolls): romanized as
  [MobyGames](https://www.mobygames.com/game/13047/puyo-puyo-2/credits/) credits them,
  cross-checked with [raido.moe](http://raido.moe/staff/md/md_puyo_puyo_2.html) and
  [VGMdb](https://vgmdb.net/product/13206).
- Text fonts: [Spleen](https://github.com/fcambus/spleen) 8×16 and 6×12 by Frederic Cambus,
  BSD 2-clause license (`font/LICENSE-spleen`).
- Big lettering of `assets/gfx`: drawn with Poppins Bold (SIL Open Font License); the font itself
  is not part of the project.
- *Puyo Puyo 2* © Compile 1994, Sega. No game data is distributed.
- License: Thomas Bender's contributions are MIT licensed. Zanac's upstream code has no license
  and is not covered; [LICENSE](LICENSE) lists what else it excludes.
