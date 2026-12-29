#!/usr/bin/env python3
"""tools/saturn_sdk/check.py - One-command Saturn SDK build & verification runner.

Usage:
  py tools/saturn_sdk/check.py --quick   # bindings + host C tests + SH-2 build + test_saturn.py (~30s)
  py tools/saturn_sdk/check.py --full    # --quick + Saturn disc build + test_ips.py (~2 min)
  py tools/saturn_sdk/check.py --e2e     # run permanent parallel BizHawk Saturn E2E suite (~1 min)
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
    ap = argparse.ArgumentParser(description='Saturn SDK verification pipeline')
    ap.add_argument('--quick', action='store_true', help='Bindings + SH-2 build + test_saturn.py')
    ap.add_argument('--full', action='store_true', help='--quick + disc build + test_ips.py')
    ap.add_argument('--e2e', action='store_true', help='Parallel BizHawk E2E suite')
    ap.add_argument('--jobs', type=int, default=4, help='Parallel BizHawk workers for --e2e')
    args = ap.parse_args()
    if not (args.quick or args.full or args.e2e):
        args.quick = True

    py = sys.executable
    if args.quick or args.full:
        _step('1. Verify generated bindings (symbols.json)', [py, 'tools/saturn_sdk/gen_bindings.py', '--check'])
        _step('2. Host C self-tests + SH-2 build + SH-4 opcode check', [py, 'tools/saturn_bot/build_bot.py'])
        _step('3. Saturn stdlib unit & real-disc tests (incl. sh2_sim)', [py, 'tools/test_saturn.py'])
    if args.full:
        _step('4. Build English Saturn disc (bot-enabled)', [py, 'make_puyopuy2e_saturn.py', '--bot'])
        _step('5. IPS/BPS round-trip tests (Saturn + MD + Arcade)', [py, 'tools/test_ips.py', '--no-ps1'])
    if args.e2e:
        _step('6. Parallel BizHawk Saturn E2E suite', [py, 'tools/saturn_sdk/hawk.py', 'e2e', '--jobs', str(args.jobs)])
    print('ALL REQUESTED SATURN SDK CHECKS PASSED.')


if __name__ == '__main__':
    main()
