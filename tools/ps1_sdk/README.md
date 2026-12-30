# PlayStation 1 Puyo Puyo 2 Hacking SDK (`tools/ps1_sdk/`)

Deterministic, stdlib-only toolchain, symbol registry, RE CLI, MIPS-I R3000A C SDK, and dual-emulator (BizHawk Nymashock + PCSX-Redux) harness for PlayStation 1 *Puyo Puyo Tsuu: Ketteiban* (`SLPS-00530` Rev 1).

> **Build/CI contract:** `make_puyopuy2e_ps1.py`, `make_ips.py`, and `tools/test_ps1.py` stay 100% pure Python 3 stdlib with zero external packages. Precompiled R3000A payloads (`tools/ps1_bot/puyo_bot.bin`) are checked in; `toolchain.py`, `psx.py`, and `hawk.py` are developer-time tools.

## Quick Commands

```powershell
# 1. Inspect / reverse-engineer the PS1 disc & SLPS_005.30
py tools/ps1_sdk/psx.py ls --disc diff
py tools/ps1_sdk/psx.py memmap
py tools/ps1_sdk/psx.py disasm pair_input 64
py tools/ps1_sdk/psx.py xrefs sfx_play
py tools/ps1_sdk/psx.py archive GM/MENU.DAT -v
py tools/ps1_sdk/psx.py audio table

# 2. Update symbols.json -> regenerate C & Lua bindings
py tools/ps1_sdk/gen_bindings.py
py tools/ps1_sdk/gen_bindings.py --check

# 3. Compile & verify R3000A C modules (host -DHOST_TEST + MIPS-I GCC + opcode/I-cache/Scratchpad gates)
py tools/ps1_bot/build_bot.py

# 4. Run deterministic BizHawk E2E tests / audio comparisons / PCSX-Redux CLI traces
py tools/ps1_sdk/hawk.py e2e --jobs 4
py tools/ps1_sdk/hawk.py run my_probe.lua --disc en --tag probe1
py tools/ps1_sdk/hawk.py trace my_trace.lua --disc jp --tag trace1
py tools/ps1_sdk/hawk.py rec my_rec.lua --disc en --frames 6400 --type wav
py tools/ps1_sdk/hawk.py audio-diff a.wav b.wav --window "SFX:10.0:10.0:1.5"

# 5. One-command verification
py tools/ps1_sdk/check.py --quick
py tools/ps1_sdk/check.py --full --e2e
```

## Layout

| File | Role |
|---|---|
| `symbols.json` | Single source of truth for `SLPS_005.30` functions, RAM globals, states, hook sites, and memory regions. |
| `gen_bindings.py` | Generates `include/puyo2_ps1_addrs.h` and `lua/ps1_syms.lua` (`--check` fails tests on drift). |
| `include/ps1_hw.h` | 1 KB Scratchpad attributes (`PSX_SCRATCH`), `.text.hot` (`PSX_HOT`), Root Counter 1 (`ps1_hblank_elapsed`), VSync counter. |
| `include/vsync_scheduler.h` | Hardware-timer-bounded cooperative `VSync`-idle slicer (`ps1_sched_run_idle`) with scanline cutoff & telemetry. |
| `include/puyo2_ps1.h` | Typed `PuyoPairTask` / `PuyoPlayerTask` structs with `_Static_assert` offset checks, config-safe pad bits, `puyo_read_board()`. |
| `memmap.ld` | Canonical Main RAM (`0x801F4000`, capped at `0xA000` below 8 KB stack guard) + `.text.hot` (`<= 4 KB`) + `.scratch` (`0x1F800000`, `<= 1 KB`). |
| `toolchain.py` | Auto-detects native `mipsel-none-elf-*` / `mipsel-linux-gnu-*` or pinned `ps1-mips-sdk:24.04` Docker image; enforces strict `EF_MIPS_ARCH_1`, 0 PIC, 0 MIPS-II+/FPU ops, 0 undefs, `.text.hot <= 4096 B`, `.scratch <= 1024 B`. |
| `hooks.py` | Wraps `tools/ps1_mips.py` with verified `jal` patching for `SLPS_005.30`. |
| `mips_sim.py` | Pure-stdlib MIPS-I R3000A behavioral simulator for `test_ps1.py` (alignment, load-delay hazards, branch delay slots, O32 ABI, BIOS `A(0x44)` `FlushCache`). |
| `psx.py` | RE & asset inspection CLI (`ls`, `disasm`, `xrefs`, `strings`, `archive`, `audio`, `memmap`). |
| `hawk.py` | Thin PS1 wrapper around `tools/bizhawk_sdk.py` (Nymashock) + PCSX-Redux CLI runner (isolated per-tag blank PSX memory card, outputs to `dist/ps1_e2e/`). |
| `../bizhawk_drive.lua` | Shared fail-fast BizHawk frame/input/screenshot/error driver used by `hawk.py`. |
| `lua/ps1_lib.lua` | Coroutine-based state-driven BizHawk test library (`wait_state`, `enter_1p_card`, `watch_battle`, dynamic `bot_state`). |
| `e2e/*.lua` | Permanent PS1 E2E regression tests (`bot_normal`, `bot_practice`, `bot_tsuu`, `bot_human_off`, `bot_attract_off`). |

## Critical PlayStation 1 Hardware Invariants (Encoded in the SDK)

1. **Never point `$sp` into 1 KB Scratchpad (`0x1F800000..0x1F8003FF`) with IRQs enabled:** The PS1 BIOS exception handler pushes a ~144-byte context frame onto the active `$sp` on VBlank/SPU/CD interrupts, overflowing into Scratchpad data. Use `.scratch` strictly for hot data (`g_sp`), keeping `$sp` in Main RAM (`0x801FE000..0x80200000`).
2. **Preserve `$gp` (`-G 0`):** `SLPS_005.30` uses `$gp = 0x800B0ED4` for small-data globals. Compiled payloads must build with `-G 0 -mno-abicalls -fno-pic` so `$gp` is never read as payload-relative or clobbered.
3. **BIOS `FlushCache()` after CD payload load:** R3000A has a 4 KB instruction cache that is not coherent with CD-ROM DMA loads. Boot hooks must call BIOS `A(0x44)` (`FlushCache`) after `file_load("PUYOBOT.BIN", 0x801F4000)` and BSS zeroing.
4. **Memory boundaries:** `SLPS_005.30` BSS ends at `0x801F3C30` (with an unused `InitHeap` header at `0x801F3C34`; `malloc` is never called) and the observed stack low-water mark across intro FMV, menus, skits, and matches is `0x801FFB20` (~1.2 KB). Resident payloads live strictly in `0x801F4000..0x801FDFFF` (40 KB), preserving an 8 KB stack guard (`0x801FE000..0x80200000`).
5. **3-card menu reuse (`CARD_SET` at `0x800B1518`):** `card_confirm` (`0x800500B0`) handles *both* the 1P difficulty select (`CARD_SET == 0`: Practice/Normal/Tsuu) and the Practice course sub-screen (`CARD_SET == 3`: Beginner/Skilled/Graduate). Always gate activation toggling on `CARD_SET == 0` so choosing a Practice course preserves bot state.
6. **Hardware-bounded `VSync` idle slicing:** Run search slices inside the `DrawSync(0)` (`0x800733F4`) hook before `VSync(0)` while GPU DMA Channel 2 rasterizes in parallel, guarding each slice with Root Counter 1 (`0x1F801110 - *(0x800B0534) < 180`) and `VSYNC_COUNT` (`0x800B0524`) so no slice crosses NTSC VBlank (~line 262).
