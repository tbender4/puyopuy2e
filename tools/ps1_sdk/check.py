#!/usr/bin/env python3
"""tools/ps1_sdk/check.py - One-command PS1 SDK build & verification runner.

Usage:
  py tools/ps1_sdk/check.py --quick   # bindings + host C tests + R3000A build + test_ps1.py (~25s)
  py tools/ps1_sdk/check.py --full    # --quick + PS1 --bot disc build + test_ips.py
  py tools/ps1_sdk/check.py --e2e     # run permanent parallel BizHawk PS1 E2E suite (~30s)
"""
import argparse, os, subprocess, sys

SDK_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SDK_DIR)
ROOT = os.path.dirname(TOOLS_DIR)


def _step(label, argv):
    print(f'=== {label} ===')
    r = subprocess.run(argv, cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit(r.returncode)


def main():
    ap = argparse.ArgumentParser(description='PS1 SDK verification pipeline')
    ap.add_argument('--quick', action='store_true', help='Bindings + R3000A build + test_ps1.py')
    ap.add_argument('--full', action='store_true', help='--quick + PS1 --bot disc build + test_ips.py')
    ap.add_argument('--e2e', action='store_true', help='Parallel BizHawk PS1 E2E suite')
    ap.add_argument('--jobs', type=int, default=4, help='Parallel BizHawk workers for --e2e')
    args = ap.parse_args()
    if not (args.quick or args.full or args.e2e):
        args.quick = True

    py = sys.executable
    if args.quick or args.full:
        _step('1. Verify generated bindings (symbols.json)', [py, 'tools/ps1_sdk/gen_bindings.py', '--check'])
        _step('2. Host C self-tests + R3000A build + opcode/I-cache/Scratchpad gates', [py, 'tools/ps1_bot/build_bot.py'])
        _step('3. PS1 stdlib unit & real-disc tests (incl. mips_sim)', [py, 'tools/test_ps1.py'])
    if args.full:
        _step('4. Build English PS1 disc (bot-enabled)', [py, 'make_puyopuy2e_ps1.py', '--bot'])
        _step('5. IPS/BPS round-trip tests (PS1 + MD + Arcade)', [py, 'tools/test_ips.py', '--no-saturn'])
    if args.e2e:
        _step('6. Parallel BizHawk PS1 E2E suite', [py, 'tools/ps1_sdk/hawk.py', 'e2e', '--jobs', str(args.jobs)])
    print('ALL REQUESTED PS1 SDK CHECKS PASSED.')


if __name__ == '__main__':
    main()
