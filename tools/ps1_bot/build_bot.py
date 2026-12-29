#!/usr/bin/env python3
"""Compile tools/ps1_bot/puyo_bot.c using tools/ps1_sdk/toolchain.py."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(HERE)
sys.path.insert(0, TOOLS_DIR)
from ps1_sdk import gen_bindings, toolchain

C_SRC = os.path.join(HERE, 'puyo_bot.c')
OUT_BIN = os.path.join(HERE, 'puyo_bot.bin')
OUT_META = os.path.join(HERE, 'puyo_bot.json')
ENTRIES = ('bot_on_card_confirm', 'bot_on_attract', 'bot_on_pair_input', 'bot_on_frame_idle', 'g_master')


def main():
    if gen_bindings.sync(check_only=True) != 0:
        raise SystemExit(1)
    syms = gen_bindings.load_symbols()
    load_addr = int(syms['meta']['bot_ram_start'], 16)
    max_ram = int(syms['meta']['bot_ram_max'], 16)
    print(toolchain.run_host_tests(C_SRC))
    meta = toolchain.build_module(
        C_SRC, OUT_BIN, OUT_META, ENTRIES,
        load_addr=load_addr, max_total_ram=max_ram,
        max_hot_bytes=4096, max_scratch_bytes=1024,
    )
    ent = meta['entries']
    print(
        f'Built R3000A {OUT_BIN}: bin={meta["bin_size"]} B, bss={meta["bss_size"]} B, '
        f'total={meta["total_ram"]} B / {max_ram} B, .text.hot={meta["hot_size"]} B / 4096 B, '
        f'.scratch={meta["scratch_size"]} B / 1024 B (0 illegal MIPS-II+/FPU ops)'
    )
    print(
        f'  entries: card={ent["bot_on_card_confirm"]:#010x} attract={ent["bot_on_attract"]:#010x} '
        f'pair={ent["bot_on_pair_input"]:#010x} idle={ent["bot_on_frame_idle"]:#010x} g_master={ent["g_master"]:#010x}'
    )


if __name__ == '__main__':
    main()
