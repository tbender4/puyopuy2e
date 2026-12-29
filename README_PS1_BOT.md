# Puyo Puyo 2: PlayStation 1 In-Game Bot

An opt-in, on-hardware R3000A P1 bot for the [PlayStation 1 English translation](README_PS1.md).
It runs the same 3-ply NEXT/DOUBLE-NEXT beam search as the [Saturn bot](README_SATURN_BOT.md) with
zero slowdowns (60 fps, 0 lag frames) by exploiting PlayStation 1 hardware:

- **1 KB zero-wait-state CPU Scratchpad (`0x1F800000`)** for active boards, BFS flood-fill queues,
  seen bitmasks, and column tables (`764 B / 1,024 B`).
- **4 KB dedicated R3000A instruction cache** discipline (`.text.hot` verified `<= 4,096 B`).
- **Hardware Root Counter 1 (HBlank scanline) bounded `VSync` idle slicing**, running fine-grained
  search slices while GPU DMA Channel 2 rasterizes in parallel and yielding well before VBlank.

## How to use

- On the 1P difficulty select screen (`PRACTICE`, `NORMAL`, or `TSUU`), hold **Up + Start** to
  confirm your mode (`Start` natively confirms on PS1 menus). A rising chime confirms the bot is active.
- Menu navigation, Practice course select (`BEGINNER` / `SKILLED` / `GRADUATE`), Tower rival
  selection, and Tsuu character select remain manual; the bot plays P1 during matches.
- Returning to attract mode or starting a 1P mode without holding Up turns the bot off.

## Build from source

The bot is opt-in and not included in default builds or CI/CD releases.

Build a bot-enabled PlayStation 1 disc image:
```sh
python3 make_puyopuy2e_ps1.py --bot
```

Or generate an opt-in BPS patch (`puyopuy2e-ps1-bot.bps`):
```sh
python3 make_ips.py --no-arcade --no-md --no-saturn --ps1-bot --out dist/patches
```

Both commands use the checked-in R3000A binary (`tools/ps1_bot/puyo_bot.bin`) and require only
the Python 3 standard library. To recompile `tools/ps1_bot/puyo_bot.c`, see the
[PlayStation 1 SDK](tools/ps1_sdk/README.md).
