# Puyo Puyo 2 (Sega Saturn) technical notes

The Saturn patch is for *Puyo Puyo Tsuu* (`T-6601G`, V1.200).
The [Saturn guide](../README_SATURN.md) lists the original disc checksums and patch instructions.

## Disc layout

Track 1 holds the game data in `MODE1/2352` sectors. Track 2 contains the audio
and stays unchanged.

The English subtitles make `PUYOSHOW.FLD` too large for its original location.
`tools/saturn_iso.py` moves it to the end of Track 1, updates the disc directory
and recalculates error detection and correction data (EDC/ECC) for the changed sectors.

### Region

The Saturn reads the region codes from `IP.BIN`. The release patch includes
all eight codes (`JTUBKAEL`), so the disc is region-free.

## Text and graphics

The Saturn game still has space reserved for the Mega Drive character profiles.
`tools/saturn_build.py` puts the two English tutorial scripts there (9 pages and
3 pages) and patches the SH-2 text routine to draw 8×16 letters.

- `tools/saturn_arch.py` converts VDP1 sprites to tiles the arcade and Mega Drive tools can edit.
- `tools/saturn_ui.py` draws the menus and difficulty cards in `H_PUYODT.BIN`.
- `tools/saturn_credits.py` joins five maps into one 320×2,000-pixel staff roll.

## Skits and subtitles

`tools/saturn_cutscenes.py` reads the dialogue, timing and speaker positions from
`text/subtitles_en.py`. It renders the captions as sprites during the build and
packs them into `PUYOSHOW.FLD`.

The game can show two captions at once, either at the bottom of the screen or
near the speakers. Each script must fit in 4,096 bytes. A regular skit has
45,056 bytes for compressed sprites.

The [PlayStation version](ps1.md#skits-and-subtitles) uses the same artwork,
fonts and placement rules, but draws the captions during playback.

## Emulator notes

The cue sheet identifies Track 1 as game data and Track 2 as audio. It refers
to Track 2 by filename, so the emulator looks for it beside the cue sheet.

## Tests

`tools/test_saturn.py` runs additional checks when the original game files are available.

- Mode 1 sectors, region codes, compression, sprites and the SH-2 text routine can be tested without a disc.
- The original Track 1 allows checks of cutscene archives, subtitle scripts and all three logo variants.
- With the Mega Drive v1.1 ROM as well, the tests compare sprites and fonts across both versions.

## Patch helpers

`make_ips.py` applies each BPS patch to a copy of the original data and verifies
the result. Both patchers check the CRC32 of the patch, the source BIN and the
patched BIN.

- `patch.ps1` uses PowerShell and .NET.
- `patch.sh` uses Perl (`Compress::Zlib` and `autodie`) or Python 3 (`zlib`).
  If neither is available, it stops before writing any files.

The Saturn helpers patch only Track 1. They write a two-track cue sheet
that points to the original Track 2 without copying it.
