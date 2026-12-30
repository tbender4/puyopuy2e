#!/usr/bin/env python3
"""tools/ps1_sdk/hawk.py - Deterministic PS1 BizHawk (Nymashock) + PCSX-Redux runner & E2E harness.

Usage:
  py tools/ps1_sdk/hawk.py run <job.lua> --disc en|jp|<path> --tag <tag> [--blank-save] [--timeout 180]
  py tools/ps1_sdk/hawk.py rec <job.lua> --disc en|jp --tag <tag> --frames N [--type wav|avi|nut]
  py tools/ps1_sdk/hawk.py audio-diff <a.wav> <b.wav> --window LABEL:SS_A:SS_B:DUR ...
  py tools/ps1_sdk/hawk.py e2e [--disc en] [--jobs 2] [--only name1,name2]
  py tools/ps1_sdk/hawk.py trace <script.lua> --disc jp|en|<path> --tag <tag> [--timeout 180]
"""
import argparse, os, shutil, subprocess, sys, time

SDK_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SDK_DIR)
ROOT = os.path.dirname(TOOLS_DIR)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import bizhawk_sdk as bh

E2E_OUT_ROOT = os.path.join(ROOT, 'dist', 'ps1_e2e')
WORK_DIR = os.path.join(E2E_OUT_ROOT, '_work')
E2E_DIR = os.path.join(SDK_DIR, 'e2e')

DISCS = {
    'jp': os.path.join(ROOT, 'ps1', 'Puyo Puyo Tsuu - Ketteiban (Japan) (Rev 1).cue'),
    'en': os.path.join(ROOT, 'dist', 'ps1', 'Puyo Puyo Tsuu - Definitive Edition (USA) (English) (Rev 1).cue'),
    'en_jp': os.path.join(ROOT, 'dist', 'ps1', 'Puyo Puyo Tsuu - Definitive Edition (Japan) (English) (Rev 1).cue'),
}

BIOS = {
    'jp': os.path.join(ROOT, 'ps1', 'SCPH-5500.bin'),
    'en': os.path.join(ROOT, 'ps1', 'SCPH-5501.bin'),
    'en_jp': os.path.join(ROOT, 'ps1', 'SCPH-5500.bin'),
}

# Re-exported helpers for unit tests
_resolve_hawk = bh.resolve_hawk
_lua_str = bh.lua_str
_resolve_dump_spec = bh.resolve_dump_spec
_validate_tag = bh.validate_tag
measure_wav_db = bh.measure_wav_db


def _build_cfg(hawk_dir, sram_dir=None):
    return bh.build_cfg(hawk_dir, sram_dir, system='PSX', preferred_core='Nymashock')


def resolve_disc(spec):
    p = DISCS.get(spec.lower(), spec)
    if not os.path.isfile(p):
        raise SystemExit(f'Disc not found: {p}')
    return os.path.abspath(p)


def resolve_bios(spec, bios_override=None):
    if bios_override:
        if not os.path.isfile(bios_override):
            raise SystemExit(f'BIOS not found: {bios_override}')
        return os.path.abspath(bios_override)
    key = spec.lower()
    cand = BIOS[key] if key in BIOS else (BIOS['jp'] if 'Japan' in spec else BIOS['en'])
    if os.path.isfile(cand):
        return os.path.abspath(cand)
    raise SystemExit(f'PS1 v3.0 BIOS not found: {cand}')


def _resolve_redux():
    """Locate PCSX-Redux via PCSX_REDUX_DIR (folder or executable) or PATH."""
    d = os.environ.get('PCSX_REDUX_DIR')
    if d:
        exe = os.path.join(d, 'pcsx-redux.exe') if os.path.isdir(d) else d
        if os.path.isfile(exe):
            exe = os.path.abspath(exe)
            return os.path.dirname(exe), exe
        raise SystemExit(f'PCSX_REDUX_DIR does not contain pcsx-redux.exe: {d}')
    exe = shutil.which('pcsx-redux.exe') or shutil.which('pcsx-redux')
    if exe:
        exe = os.path.abspath(exe)
        return os.path.dirname(exe), exe
    raise SystemExit('PCSX-Redux not found: set PCSX_REDUX_DIR or add pcsx-redux to PATH')


def _kill_redux_tag(tag):
    bh.validate_tag(tag)
    if os.name != 'nt':
        return
    cmd = (
        f"Get-CimInstance Win32_Process | "
        f"Where-Object {{ ($_.Name -eq 'pcsx-redux.exe' -or $_.Name -eq 'pcsx-redux.main') "
        f"-and $_.CommandLine -like '*trace_{tag}.lua*' }} | "
        f"ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}"
    )
    subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True)


def run_job(job_path, disc='en', tag=None, out_dir=None, blank_save=True,
            timeout=180, load_state=None, dump_frames=None, dump_type=None):
    """Run a PS1 BizHawk (Nymashock) Lua job deterministically."""
    rom = resolve_disc(disc)
    job_abs = os.path.abspath(job_path)
    tag = bh.validate_tag(tag or f'ps1_{os.path.splitext(os.path.basename(job_abs))[0]}')
    out_dir = os.path.abspath(out_dir or os.path.join(E2E_OUT_ROOT, f'sdk_{tag}'))
    return bh.run_job(
        job_abs, rom, tag=tag, out_dir=out_dir, work_dir=WORK_DIR, sdk_dir=SDK_DIR,
        system='PSX', preferred_core='Nymashock', poke_dom='System Bus', dump_dom='MainRAM',
        blank_save=blank_save, timeout=timeout, load_state=load_state,
        dump_frames=dump_frames, dump_type=dump_type,
    )


def run_trace(script_path, disc='jp', tag=None, out_dir=None, bios=None, timeout=180, fastboot=False):
    """Run a deterministic PCSX-Redux CLI Lua trace (with hardware breakpoints & cycle profiling)."""
    rom = resolve_disc(disc)
    bios_path = resolve_bios(disc, bios)
    script_abs = os.path.abspath(script_path)
    if not os.path.isfile(script_abs):
        raise SystemExit(f'Trace script not found: {script_abs}')
    tag = bh.validate_tag(tag or f'trace_{os.path.splitext(os.path.basename(script_abs))[0]}')
    out_dir = os.path.abspath(out_dir or os.path.join(E2E_OUT_ROOT, f'trace_{tag}'))

    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    _kill_redux_tag(tag)

    redux_dir, redux_exe = _resolve_redux()
    wrap_lua = os.path.join(WORK_DIR, f'trace_{tag}.lua')
    out_lua = bh.lua_path(out_dir).rstrip('/') + '/'
    sdk_lua = bh.lua_path(SDK_DIR).rstrip('/') + '/'
    done_path = wrap_lua + '.done'
    err_path = wrap_lua + '.err'
    for p in (done_path, err_path, os.path.join(out_dir, 'log.txt')):
        if os.path.exists(p):
            os.remove(p)

    with open(wrap_lua, 'w', encoding='utf-8', newline='\n') as f:
        f.write(
            f'CTX = {{ OUT = {bh.lua_str(out_lua)}, TAG = {bh.lua_str(tag)}, '
            f'SDK = {bh.lua_str(sdk_lua)}, DONE = {bh.lua_str(bh.lua_path(done_path))}, '
            f'ERR = {bh.lua_str(bh.lua_path(err_path))} }}\n'
            f'local ok, err = pcall(dofile, {bh.lua_str(bh.lua_path(script_abs))})\n'
            f'if not ok then\n'
            f'  local ef = io.open(CTX.ERR, "w"); ef:write(tostring(err)); ef:close()\n'
            f'  PCSX.quit(1)\n'
            f'end\n'
        )

    argv = [
        redux_exe, '-cli', '-run', '-interpreter', '-debugger',
        '-bios', bios_path, '-iso', rom, '-dofile', wrap_lua,
    ]
    if fastboot:
        argv.append('-fastboot')

    t0 = time.time()
    proc = subprocess.Popen(argv, cwd=redux_dir, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        return {'ok': False, 'err': f'PCSX-Redux TIMEOUT after {timeout}s ({tag})', 'out_dir': out_dir, 'elapsed': time.time() - t0}
    finally:
        _kill_redux_tag(tag)

    elapsed = time.time() - t0
    if os.path.isfile(err_path):
        with open(err_path, 'r', encoding='utf-8', errors='replace') as f:
            return {'ok': False, 'err': f.read().strip(), 'out_dir': out_dir, 'elapsed': elapsed}
    log_path = os.path.join(out_dir, 'log.txt')
    log_txt = ''
    if os.path.isfile(log_path):
        with open(log_path, 'r', encoding='utf-8', errors='replace') as f:
            log_txt = f.read().strip()
    if proc.returncode != 0:
        return {'ok': False, 'err': f'PCSX-Redux exit {proc.returncode}: {(stderr or stdout).strip()}', 'out_dir': out_dir, 'elapsed': elapsed, 'log': log_txt}
    if not os.path.isfile(done_path):
        return {'ok': False, 'err': f'PCSX-Redux exited before Lua completed (no .done marker for {tag})', 'out_dir': out_dir, 'elapsed': elapsed, 'log': log_txt}
    return {'ok': True, 'err': '', 'out_dir': out_dir, 'elapsed': elapsed, 'log': log_txt}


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


def cmd_trace(args):
    bh.print_result(run_trace(
        args.script, disc=args.disc, tag=args.tag, out_dir=args.out,
        bios=args.bios, timeout=args.timeout, fastboot=args.fastboot,
    ))


def cmd_e2e(args):
    bh.run_e2e_suite('PS1', E2E_DIR, E2E_OUT_ROOT, 'ps1_e2e_', run_job,
                     disc=args.disc, jobs=args.jobs, only=args.only, timeout=args.timeout)


def main():
    ap = argparse.ArgumentParser(description='Deterministic PS1 BizHawk & PCSX-Redux runner')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p_run = sub.add_parser('run', help='Run a single BizHawk PS1 Lua job')
    p_run.add_argument('job')
    p_run.add_argument('--disc', default='en')
    p_run.add_argument('--tag', default=None)
    p_run.add_argument('--out', default=None)
    p_run.add_argument('--blank-save', action='store_true', default=True)
    p_run.add_argument('--keep-save', dest='blank_save', action='store_false')
    p_run.add_argument('--load-state', default=None)
    p_run.add_argument('--timeout', type=int, default=180)
    p_run.set_defaults(fn=cmd_run)

    p_rec = sub.add_parser('rec', help='Record WAV/AVI/NUT from a BizHawk PS1 Lua job')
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

    p_tr = sub.add_parser('trace', help='Run a deterministic PCSX-Redux CLI Lua trace')
    p_tr.add_argument('script')
    p_tr.add_argument('--disc', default='jp')
    p_tr.add_argument('--tag', default=None)
    p_tr.add_argument('--out', default=None)
    p_tr.add_argument('--bios', default=None)
    p_tr.add_argument('--fastboot', action='store_true', default=False)
    p_tr.add_argument('--timeout', type=int, default=180)
    p_tr.set_defaults(fn=cmd_trace)

    p_ad = sub.add_parser('audio-diff', help='Compare FFmpeg volumedetect loudness between two WAVs')
    p_ad.add_argument('wav_a')
    p_ad.add_argument('wav_b')
    p_ad.add_argument('--window', action='append', required=True, help='LABEL:SS_A:SS_B:DUR')
    p_ad.set_defaults(fn=bh.cmd_audio_diff)

    p_e2e = sub.add_parser('e2e', help='Run all permanent PS1 E2E regression tests')
    p_e2e.add_argument('--disc', default='en')
    p_e2e.add_argument('--jobs', type=int, default=2)
    p_e2e.add_argument('--only', default=None)
    p_e2e.add_argument('--timeout', type=int, default=180)
    p_e2e.set_defaults(fn=cmd_e2e)

    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
