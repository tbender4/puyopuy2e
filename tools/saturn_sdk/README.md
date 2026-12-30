# Sega Saturn Puyo Puyo 2 Hacking SDK (`tools/saturn_sdk/`)

Deterministic, stdlib-only toolchain, symbol registry, RE CLI, SH-2 C SDK, and BizHawk E2E harness for Sega Saturn Puyo Puyo 2 (`T-6601G V1.200`).

> **Build/CI contract:** `make_puyopuy2e_saturn.py`, `make_ips.py`, and `tools/test_saturn.py` stay 100% pure Python 3 stdlib with zero external packages. Precompiled SH-2 payloads (`tools/saturn_bot/puyo_bot.bin`) are checked in; `toolchain.py` and `hawk.py` are developer-time tools.

## Quick Commands

```powershell
# 1. Inspect / reverse-engineer the Saturn disc
py tools/saturn_sdk/sat.py ls --disc diff
py tools/saturn_sdk/sat.py memmap
py tools/saturn_sdk/sat.py disasm card_confirm 64
py tools/saturn_sdk/sat.py xrefs sfx_play
py tools/saturn_sdk/sat.py bank H_PUYODT.BIN -v
py tools/saturn_sdk/sat.py audio table
py tools/saturn_sdk/sat.py audio seq 42

# 2. Update symbols.json -> regenerate C & Lua bindings
py tools/saturn_sdk/gen_bindings.py
py tools/saturn_sdk/gen_bindings.py --check

# 3. Compile & verify SH-2 C modules (host -DHOST_TEST + sh2eb-elf-gcc + 0 SH-4 ops check)
py tools/saturn_bot/build_bot.py

# 4. Run deterministic BizHawk jobs / audio comparisons / parallel E2E suite
py tools/saturn_sdk/hawk.py e2e --jobs 4
py tools/saturn_sdk/hawk.py run my_probe.lua --disc en --tag probe1
py tools/saturn_sdk/hawk.py rec my_rec.lua --disc en --frames 6400 --type wav
py tools/saturn_sdk/hawk.py audio-diff a.wav b.wav --window "BGM:90.8:92.1:2.0"

# 5. One-command verification
py tools/saturn_sdk/check.py --quick
py tools/saturn_sdk/check.py --full --e2e
```

## Layout

| File | Role |
|---|---|
| `symbols.json` | Single source of truth for `/0;1` functions, RAM globals, states, single-caller hook sites, and memory regions. |
| `gen_bindings.py` | Generates `include/puyo2_saturn_addrs.h` and `lua/saturn_syms.lua` (`--check` fails tests on drift). |
| `include/saturn_hw.h` | VBlank `INTBACK`-safe `sat_smpc_issue()`, IRQ mask/restore, cache purge/enable, `SAT_UNCACHED()`. |
| `include/slave_runtime.h` | Plug-and-play 28.6 MHz Slave SH-2 trampoline (`SAT_SLAVE_TRAMPOLINE`), `sat_slave_start/stop()`. |
| `include/puyo2_saturn.h` | Typed `PuyoPairTask` / `PuyoPlayerTask` structs with `_Static_assert` offset checks, pad bits, `puyo_read_board()`. |
| `memmap.ld` | Canonical High WRAM linker script (`0x060D8030`, capped at `0x6FD0`, `ALIGN(4)` on every section, 16 KB reserved for Slave stack). |
| `toolchain.py` | Native `sh2eb-elf-*` or WSL Docker fallback (`SATURN_JANUS_DIR` / `SATURN_SH2_BIN`); enforces 0 undefined symbols, 0 SH-4 ops, 4-byte alignment, RAM cap. |
| `hooks.py` | Shared `_sh2` mini-assembler and `verify_literal_hook()` xref checker. |
| `sh2_sim.py` | Unified SH-2 CPU simulator for `test_saturn.py` (alignment, delay slots, `r8..r15`/`pr` ABI checks). |
| `sat.py` | RE & asset inspection CLI (`ls`, `disasm`, `xrefs`, `strings`, `bank`, `audio`, `memmap`). |
| `hawk.py` | Thin Saturn wrapper around `tools/bizhawk_sdk.py` (`BIZHAWK_DIR` or `PATH`; generates per-run config from BizHawk's `config.ini`, outputs to `dist/saturn_e2e/`). |
| `../bizhawk_drive.lua` | Shared BizHawk frame/input/screenshot/error driver used by `hawk.py`. |
| `lua/saturn_lib.lua` | Coroutine-based state-driven BizHawk test library (`wait_state`, `enter_1p_card`, `soft_reset`, `watch_battle`, dynamic `bot_state`). |
| `e2e/*.lua` | Permanent Saturn E2E regression tests (`option_version`, `bot_normal`, `bot_practice_reset`, `bot_tsuu`). |

## Critical Saturn Hardware Invariants (Encoded in the SDK)

1. **SMPC `INTBACK` safety:** Never poll `SMPC_SF & 1` with IRQs masked — SBL VBlank `INTBACK` requires its interrupt to clear `SF`. Always use `sat_smpc_issue()`.
2. **Soft reset (`A+B+C+Start`) safety:** Soft reset jumps straight to `0x060082A8` without stopping Slave SH-2. Boot stubs must issue `SMPC_SSHOFF` (`0x03`) before touching `0x060D8030` or zeroing BSS.
3. **Dual-SH2 cache coherency:** Keep Master-only, Slave-only, and mailbox structs `SAT_ALIGN16` on separate cache lines; access the mailbox exclusively via `SAT_UNCACHED()`.
4. **Memory boundaries:** `0x060D6F50..0x060D802F` is SCSP sound driver work RAM (`0x060CE5B8`) — never grow below `0x060D8030`. `0x060DF000..0x060E2FFF` is reserved for the Slave stack (top `0x060E2FF0`).
5. **Task slot reuse:** Saturn's task allocator (`0x0600E1B4`) is linear first-fit and immediately reuses freed slots on consecutive P1 pieces; never detect new pieces by `task_addr` alone.
