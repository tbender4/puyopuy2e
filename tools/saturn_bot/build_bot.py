#!/usr/bin/env python3
"""Compile tools/saturn_bot/puyo_bot.c using tools/saturn_sdk/toolchain.py."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(HERE)
sys.path.insert(0, TOOLS_DIR)
from saturn_sdk import gen_bindings, toolchain

C_SRC = os.path.join(HERE, 'puyo_bot.c')
OUT_BIN = os.path.join(HERE, 'puyo_bot.bin')
OUT_META = os.path.join(HERE, 'puyo_bot.json')
ENTRIES = ('bot_on_card_confirm', 'bot_on_attract', 'bot_on_pair_input', 'g_master')


def main():
    if gen_bindings.sync(check_only=True) != 0:
        raise SystemExit(1)
    print(toolchain.run_host_tests(C_SRC))
    meta = toolchain.build_module(C_SRC, OUT_BIN, OUT_META, ENTRIES)
    ent = meta['entries']
    print(f'Built SH-2 {OUT_BIN}: bin={meta["bin_size"]} B, bss={meta["bss_size"]} B, total={meta["total_ram"]} B / {0x6FD0} B (0 SH-4 ops)')
    print(f'  entries: card={ent["bot_on_card_confirm"]:#010x} attract={ent["bot_on_attract"]:#010x} pair={ent["bot_on_pair_input"]:#010x} g_master={ent["g_master"]:#010x}')


if __name__ == '__main__':
    main()
