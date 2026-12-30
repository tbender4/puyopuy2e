#!/usr/bin/env python3
"""tools/saturn_sdk/hawk.py - Deterministic BizHawk runner, audio comparator & Saturn E2E harness.

Usage:
  py tools/saturn_sdk/hawk.py run <job.lua> --disc en|jp|<path> --tag <tag> [--blank-save] [--timeout 180]
  py tools/saturn_sdk/hawk.py rec <job.lua> --disc en|jp --tag <tag> --frames N [--type wav|avi|nut]
  py tools/saturn_sdk/hawk.py audio-diff <a.wav> <b.wav> --window LABEL:SS_A:SS_B:DUR ...
  py tools/saturn_sdk/hawk.py e2e [--disc en] [--jobs 2] [--only name1,name2]
"""
import argparse, os, sys

SDK_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SDK_DIR)
ROOT = os.path.dirname(TOOLS_DIR)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import bizhawk_sdk as bh

E2E_OUT_ROOT = os.path.join(ROOT, 'dist', 'saturn_e2e')
WORK_DIR = os.path.join(E2E_OUT_ROOT, '_work')
E2E_DIR = os.path.join(SDK_DIR, 'e2e')

DISCS = {
    'jp': os.path.join(ROOT, 'saturn', 'PUYO_PUYO_TSU____.cue'),
    'en': os.path.join(ROOT, 'dist', 'saturn', 'Puyo Puyo 2 (English).cue'),
}

# Re-exported helpers for tools/test_saturn.py
_resolve_hawk = bh.resolve_hawk
_lua_str = bh.lua_str
_resolve_dump_spec = bh.resolve_dump_spec
_validate_tag = bh.validate_tag
measure_wav_db = bh.measure_wav_db


def _build_cfg(hawk_dir, sram_dir=None):
    return bh.build_cfg(hawk_dir, sram_dir, system='SAT')


def resolve_disc(spec):
    p = DISCS.get(spec.lower(), spec)
    if not os.path.isfile(p):
        raise SystemExit(f'Disc not found: {p}')
    return os.path.abspath(p)


def run_job(job_path, disc='en', tag=None, out_dir=None, blank_save=True,
            timeout=180, load_state=None, dump_frames=None, dump_type=None):
    """Run a Saturn BizHawk Lua job deterministically."""
    rom = resolve_disc(disc)
    job_abs = os.path.abspath(job_path)
    tag = bh.validate_tag(tag or f'sdk_{os.path.splitext(os.path.basename(job_abs))[0]}')
    out_dir = os.path.abspath(out_dir or os.path.join(E2E_OUT_ROOT, f'sdk_{tag}'))
    return bh.run_job(
        job_abs, rom, tag=tag, out_dir=out_dir, work_dir=WORK_DIR, sdk_dir=SDK_DIR,
        system='SAT', poke_dom='Work Ram High', dump_dom='Work Ram High',
        blank_save=blank_save, timeout=timeout, load_state=load_state,
        dump_frames=dump_frames, dump_type=dump_type,
    )


def cmd_run(args):
    bh.print_result(run_job(
        args.job, disc=args.disc, tag=args.tag, out_dir=args.out,
        blank_save=args.blank_save, timeout=args.timeout, load_state=args.load_state,
    ))


def cmd_rec(args):
    bh.print_result(run_job(
        args.job, disc=args.disc, tag=args.tag, out_dir=args.out,
        blank_save=args.blank_save, timeout=args.timeout,
        dump_frames=args.frames, dump_type=args.type,
    ))


def cmd_e2e(args):
    bh.run_e2e_suite('Saturn', E2E_DIR, E2E_OUT_ROOT, 'e2e_', run_job,
                     disc=args.disc, jobs=args.jobs, only=args.only, timeout=args.timeout)


def main():
    ap = argparse.ArgumentParser(description='Deterministic Saturn BizHawk runner & E2E harness')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p_run = sub.add_parser('run', help='Run a single BizHawk Lua job')
    p_run.add_argument('job')
    p_run.add_argument('--disc', default='en')
    p_run.add_argument('--tag', default=None)
    p_run.add_argument('--out', default=None)
    p_run.add_argument('--blank-save', action='store_true', default=True)
    p_run.add_argument('--keep-save', dest='blank_save', action='store_false')
    p_run.add_argument('--load-state', default=None)
    p_run.add_argument('--timeout', type=int, default=180)
    p_run.set_defaults(fn=cmd_run)

    p_rec = sub.add_parser('rec', help='Record WAV/AVI/NUT from a BizHawk Lua job')
    p_rec.add_argument('job')
    p_rec.add_argument('--disc', default='en')
    p_rec.add_argument('--tag', default=None)
    p_rec.add_argument('--out', default=None)
    p_rec.add_argument('--frames', type=int, required=True)
    p_rec.add_argument('--type', choices=('wav', 'avi', 'nut', 'ffmpeg'), default='wav')
    p_rec.add_argument('--blank-save', action='store_true', default=True)
    p_rec.add_argument('--keep-save', dest='blank_save', action='store_false')
    p_rec.add_argument('--timeout', type=int, default=240)
    p_rec.set_defaults(fn=cmd_rec)

    p_ad = sub.add_parser('audio-diff', help='Compare FFmpeg volumedetect loudness between two WAVs')
    p_ad.add_argument('wav_a')
    p_ad.add_argument('wav_b')
    p_ad.add_argument('--window', action='append', required=True, help='LABEL:SS_A:SS_B:DUR')
    p_ad.set_defaults(fn=bh.cmd_audio_diff)

    p_e2e = sub.add_parser('e2e', help='Run all permanent Saturn E2E regression tests')
    p_e2e.add_argument('--disc', default='en')
    p_e2e.add_argument('--jobs', type=int, default=2)
    p_e2e.add_argument('--only', default=None)
    p_e2e.add_argument('--timeout', type=int, default=180)
    p_e2e.set_defaults(fn=cmd_e2e)

    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
