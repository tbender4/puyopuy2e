# Puyo Puyo 2: Sega Saturn In-Game Bot

An opt-in, on-hardware Dual-SH2 P1 bot for the [Sega Saturn English translation](README_SATURN.md).
It runs a 3-ply NEXT/DOUBLE-NEXT beam search on the Slave SH-2 while the Master SH-2 drives the
game and inputs with zero frame drops.

| 1P difficulty select (`Up + Start`) | Bot in-game |
|---|---|
| ![the 1P difficulty cards](screenshots/saturn/difficulty_en.png) | ![the bot in-game](screenshots/saturn/bot_ingame.png) |

## How to use

- On the 1P difficulty select screen (`PRACTICE`, `NORMAL`, or `TSUU`), hold **Up + Start** to
  confirm your mode. A chime confirms the bot is active.
- Menu navigation, Tower rival selection, and Tsuu character select remain manual; the bot plays
  P1 during matches.
- Returning to attract mode or soft-resetting (`A+B+C+Start`) turns the bot off.

## Build from source

The bot is opt-in and not included in default builds or CI/CD releases.

Build a bot-enabled Saturn disc image:
```sh
python3 make_puyopuy2e_saturn.py --bot
```

Or generate an opt-in BPS patch (`puyopuy2e-saturn-bot.bps`):
```sh
python3 make_ips.py --no-arcade --no-md --no-ps1 --saturn-bot --out dist/patches
```

Both commands use the checked-in SH-2 binary (`tools/saturn_bot/puyo_bot.bin`) and require only
the Python 3 standard library. To recompile `tools/saturn_bot/puyo_bot.c`, see the
[Saturn SDK](tools/saturn_sdk/README.md).
