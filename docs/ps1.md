# PlayStation build and release notes

See the [PlayStation guide](../README_PS1.md) for base disc and patch instructions.
Both output regions use a single MODE2/2352 track. The builder regenerates Form 1 EDC
and ECC for each changed sector. The shell helper uses Perl with Compress::Zlib or
Python 3 for CRC checks.

## Emulator notes

- Tested in **BizHawk 2.11.1** (Nymashock core) and **Mednafen** with a US PlayStation BIOS
  (`scph5501.bin`, v3.0A, MD5 `490f666e1afb15b7362b406ed1cea246`). BizHawk accepts only the v3.0
  BIOSes. A `--region jp` build needs a Japanese BIOS (`scph5500.bin`, v3.0J,
  MD5 `8dd7d5296a650fac7319bce665a6a53c`).
- Because every modified Form 1 sector has regenerated EDC and ECC, the disc boots cleanly in
  strict emulators (BizHawk Nymashock, Mednafen, DuckStation, PCSX-Redux) without ECC correction
  reverting patched sectors.

Patched discs on original hardware require a modchip or an optical drive emulator.

## Test

```sh
python3 tools/test_ps1.py [ORIGINAL_BIN]
```

- Verifies the Form 1 EDC/ECC encoder against the original sectors, including the license sector
- Confirms only replaced-file sectors and the license sector change, and that they read back cleanly
- Checks the 12 relocated tutorial pages
- Verifies every rendered screen and staff-roll line
- Validates sprite record bounds and VRAM non-overlap
- Checks subtitle placement, script size, and the STORY DEMO options

## Generate the release patch

With the Rev 1 BIN in `ps1/`, run this from the repository root.

```sh
python3 make_ips.py --no-arcade --no-md --no-saturn --out dist/patches
```

This verifies the patch by applying it and writes `puyopuy2e-ps1.bps`, both helpers,
the font license and SHA256SUMS.txt. Use `--ps1 PATH` for a BIN elsewhere.
The full release build expects `ps1/` under `--roms-dir`. Pass `--no-ps1` to skip it.
Add `--region jp` to generate `puyopuy2e-ps1-jp.bps` instead. Both regions use the same
Japanese Rev 1 source BIN and one fixed logo regardless of `--logo`.

### Automated releases

Pushes to `main` build the US patch. For a manual GitHub Actions release, select
`us` or `jp` under **PlayStation output region**. The choice applies only to PlayStation.
Automatic JP tags end in `-jp` so both builds can coexist for the same commit.
If you supply your own tag, use a separate one for each region.
Discord shows the selected region and links to the run or release. The runner reads
the Japanese Rev 1 BIN from `$ROM_DIR/ps1/` for both builds.

## Credits

- Original arcade translation and hacking: Zanac (Vanni Brutto).
- Mega Drive, Saturn, and PlayStation ports: thomasbender (tbender4).
- Character names: *Super Puyo Puyo 2* English translation by J2e Translations.
- Cutscene sign/caption wording: adapted from Domino054's
  [translated cutscene videos](https://youtu.be/aKZwf3sSVWM).
- Staff roll names: shared Compile staff matched to
  [MobyGames Saturn credits](https://www.mobygames.com/game/13047/puyo-puyo-2/credits/sega-saturn/);
  PS1-specific staff and voice cast (Minako Ozawa, Yushiro Otsuka, Takafumi Tanida, Cosmos
  Computer) taken from the disc's staff roll and cross-checked with VGMdb, Wikipedia, and Behind
  The Voice Actors.
- Text font: [Spleen](https://github.com/fcambus/spleen) 8x16 and 6x12 by Frederic Cambus
  (BSD 2-clause, `font/LICENSE-spleen`).
- *Puyo Puyo Tsuu: Ketteiban* © Compile 1996. No game data is distributed.
