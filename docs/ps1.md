# Puyo Puyo 2 (PlayStation) technical notes

The PlayStation patch is for *Puyo Puyo Tsuu: Ketteiban* (`SLPS-00530`, Japanese Rev 1).
The [PlayStation guide](../README_PS1.md) lists the original disc checksum and patch instructions.

## Disc layout

The disc has one `MODE2/2352` track. All translated files fit in their original
sectors.

`tools/ps1_iso.py` recalculates error detection and correction data (EDC/ECC)
for each changed Form 1 sector. This keeps emulators such as DuckStation and
PCSX-Redux from treating the translated data as a read error.

### Region

The US build replaces the license text in sector 4. The Japanese build leaves
that sector intact. Both use the same Japanese Rev 1 disc.

## Text and graphics

`tools/ps1_build.py` patches `SLPS_005.30` to draw 8×16 letters in place of 16×16
characters. The two English tutorial scripts (9 pages and 3 pages) fit in space
reserved for unused character profiles.

- `.PAT` files hold the tiles. `.TBL` files tell the game where to draw them.
- `tools/ps1_screens.py` draws letters in strips so a 16-pixel tile can show two adjacent letters.
- `tools/ps1_credits.py` updates the five staff-roll pages in `SHOW/SHOW.FLD`.

## Skits and subtitles

`tools/ps1_build.py` updates the signs in `SHOW/SHOW.FLD` before adding cues
from `text/subtitles_ps1.py`. Each script and its cues must fit in 4,096 bytes.

Subtitle timing is being checked against the PlayStation XA audio.
Skit 84 and ending 152 still use Saturn frame numbers.

`tools/ps1_subs.py` stores the font in unused slots in `KANJI.DAT`. The game
draws up to two captions at a time during playback.

These tools also run during the [Saturn build](saturn.md#skits-and-subtitles).

- `tools/skit_art.py` draws the signs and captions that appear in the artwork.
- `tools/font.py` supplies the lettering.
- `tools/subtitles.py` handles placement and overlapping dialogue.

## Emulator notes

BizHawk 2.11.1 (Nymashock) and Mednafen were tested with the US BIOS.
BizHawk requires a v3.0 BIOS. A `--region jp` build needs the Japanese BIOS.

| Region | BIOS | Version | MD5 |
|---|---|---|---|
| US | `scph5501.bin` | v3.0A | `490f666e1afb15b7362b406ed1cea246` |
| Japan | `scph5500.bin` | v3.0J | `8dd7d5296a650fac7319bce665a6a53c` |

Every modified Form 1 sector gets regenerated EDC and ECC, so the disc boots in strict emulators
(BizHawk Nymashock, Mednafen, DuckStation, PCSX-Redux) without ECC correction reverting patched sectors.

Patched discs on original hardware require a modchip or an optical drive emulator.

## Tests

`tools/test_ps1.py` checks the rebuilt disc and the files inside it.

- The Form 1 encoder must reproduce the original sectors, including sector 4.
- Only the license sector and sectors belonging to replaced files may change. Each file must read back exactly.
- Graphics checks cover all 12 tutorial pages, screens, staff-roll text, sprite bounds and video memory overlap.
- Subtitle checks cover placement, script size and the `STORY DEMO` options.

## Patch helpers

`make_ips.py` applies each BPS patch to a copy of the original data and verifies
the result. Both patchers check the CRC32 of the patch, the source BIN and the
patched BIN.

- `patch.ps1` uses PowerShell and .NET.
- `patch.sh` uses Perl (`Compress::Zlib` and `autodie`) or Python 3 (`zlib`).
  If neither is available, it stops before writing any files.

The PlayStation helpers write a single-track cue sheet named after the output BIN.

## Build and release

Build the English disc directly with the Japanese Rev 1 BIN:

~~~sh
python3 make_puyopuy2e_ps1.py [--region jp] [BIN | FOLDER] [OUT_DIR]
~~~

The default input is ps1/ and output is dist/ps1/. The US build replaces the
license sector. The JP build retains it. Both use the same output filenames, so
use separate output folders when keeping both regions.

Build release patches from the repository root:

~~~sh
python3 make_ips.py --no-arcade --no-md --no-saturn --out dist/patches
~~~

Use --ps1 PATH for a BIN outside ps1/. Add --region jp for the Japanese-license
patch. For multi-platform builds, --roms-dir points to the parent directory
containing ps1/. The full release build expects the Rev 1 BIN at $ROM_DIR/ps1/.

Pushes to main build the US patch. Manual GitHub Actions releases can select US
or JP output. Automatic JP release tags end in -jp so the regional patches can
share a commit. The choice applies only to PlayStation.

## Detailed test coverage

Run python3 tools/test_ps1.py [ORIGINAL_BIN]. It verifies the Form 1 EDC/ECC
encoder, checks that only intended sectors change and replaced files read back
correctly, checks all 12 relocated tutorial pages, rendered screens and staff
roll text, sprite bounds and VRAM overlap, and subtitle placement, buffer size
and STORY DEMO options.

The release patch test applies each BPS to a copy of the source BIN and checks
the patch, source and target CRC32. Use python3 tools/test_ips.py --no-saturn
when Saturn output is untouched. The PS1 round trip is skipped if the source BIN
is unavailable.

## Credits and sources

- Original arcade translation and hacking: Zanac.
- Console ports: thomasbender (tbender4).
- Character names follow J2e Translations' English version of Super Puyo Puyo 2.
- Cutscene signs and captions adapt Domino054's translated cutscene videos.
- Shared staff names were matched to MobyGames Saturn credits. PS1 staff and voice
  cast names were read from the disc and cross-checked with VGMdb, Wikipedia, and
  Behind The Voice Actors.
- Text font: Spleen 8x16 and 6x12 by Frederic Cambus. See font/LICENSE-spleen.
- Puyo Puyo Tsuu: Ketteiban © Compile 1996. No game data is distributed.
