#!/usr/bin/env python3
"""tools/ps1_sdk/hawk.py - Deterministic PS1 BizHawk (Nymashock) + PCSX-Redux runner & E2E harness.

Usage:
  py tools/ps1_sdk/hawk.py run <job.lua> --disc en|jp|<path> --tag <tag> [--blank-save] [--timeout 180]
  py tools/ps1_sdk/hawk.py rec <job.lua> --disc en|jp --tag <tag> --frames N [--type wav|avi|nut]
  py tools/ps1_sdk/hawk.py audio-diff <a.wav> <b.wav> --window LABEL:SS_A:SS_B:DUR ...
  py tools/ps1_sdk/hawk.py e2e [--disc en] [--jobs 2] [--only name1,name2]
  py tools/ps1_sdk/hawk.py trace <script.lua> --disc jp|en|<path> --tag <tag> [--timeout 180]
"""
import argparse, concurrent.futures, json, os, re, shutil, subprocess, sys, time

SDK_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(SDK_DIR)
ROOT = os.path.dirname(TOOLS_DIR)

E2E_OUT_ROOT = os.path.join(ROOT, 'dist', 'ps1_e2e')
WORK_DIR = os.path.join(E2E_OUT_ROOT, '_work')
DRIVE_LUA = os.path.join(SDK_DIR, 'lua', 'drive.lua')
E2E_DIR = os.path.join(SDK_DIR, 'e2e')
BASE_CFG_HINT = os.path.join(ROOT, 'capture', 'bizhawk', 'cfg.ini')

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

_TAG_RE = re.compile(r'^[A-Za-z0-9_-]+$')


def _lua_path(p):
    return os.path.abspath(p).replace('\\', '/')


def _lua_str(s):
    return json.dumps(s, ensure_ascii=False)


def _validate_tag(tag):
    if not tag or not _TAG_RE.match(tag):
        raise ValueError(f'Invalid tag {tag!r}: only [A-Za-z0-9_-] allowed')
    return tag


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
    if key in BIOS and os.path.isfile(BIOS[key]):
        return os.path.abspath(BIOS[key])
    # Guess JP vs US from filename
    cand = BIOS['jp'] if 'Japan' in spec else BIOS['en']
    if os.path.isfile(cand):
        return os.path.abspath(cand)
    raise SystemExit(f'PS1 v3.0 BIOS not found for {spec}')


def _resolve_hawk():
    for cand in (
        os.environ.get('BIZHAWK_DIR'),
        r'C:\Users\tbend\mame\BizHawk-2.11.1-win-x64',
    ):
        if cand:
            exe = os.path.join(cand, 'EmuHawk.exe') if os.path.isdir(cand) else cand
            if os.path.isfile(exe):
                exe = os.path.abspath(exe)
                return os.path.dirname(exe), exe
    exe = shutil.which('EmuHawk.exe') or shutil.which('EmuHawk')
    if exe:
        exe = os.path.abspath(exe)
        return os.path.dirname(exe), exe
    raise SystemExit('BizHawk not found: set BIZHAWK_DIR or add EmuHawk.exe to PATH')


def _resolve_redux():
    for cand in (
        os.environ.get('PCSX_REDUX_DIR'),
        r'C:\Users\tbend\tools\pcsx-redux',
    ):
        if cand:
            exe = os.path.join(cand, 'pcsx-redux.exe') if os.path.isdir(cand) else cand
            if os.path.isfile(exe):
                exe = os.path.abspath(exe)
                return os.path.dirname(exe), exe
    exe = shutil.which('pcsx-redux.exe') or shutil.which('pcsx-redux')
    if exe:
        exe = os.path.abspath(exe)
        return os.path.dirname(exe), exe
    raise SystemExit('PCSX-Redux not found: set PCSX_REDUX_DIR or install under C:\\Users\\tbend\\tools\\pcsx-redux')


def _kill_stale_tag(tag):
    _validate_tag(tag)
    if os.name != 'nt':
        return
    cmd = (
        f"Get-CimInstance Win32_Process -Filter \"Name = 'EmuHawk.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*cfg_{tag}.ini*' }} | "
        f"ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force }}"
    )
    subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True)


def _kill_redux_tag(tag):
    _validate_tag(tag)
    if os.name != 'nt':
        return
    cmd = (
        f"Get-CimInstance Win32_Process | "
        f"Where-Object {{ ($_.Name -eq 'pcsx-redux.exe' -or $_.Name -eq 'pcsx-redux.main') "
        f"-and $_.CommandLine -like '*trace_{tag}.lua*' }} | "
        f"ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}"
    )
    subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True)


def _resolve_dump_spec(dump_type, out_dir):
    dt = {'wav': 'wave', 'avi': 'ffmpeg'}.get(dump_type, dump_type or 'nut')
    ext = 'avi' if dt == 'ffmpeg' else dt
    raw_path = os.path.join(out_dir, f'av.{ext}')
    if dump_type == 'wav':
        final_path = os.path.join(out_dir, 'av.wav')
    elif dt == 'nut':
        final_path = os.path.join(out_dir, 'av_0000.nut')
    else:
        final_path = raw_path
    return dt, raw_path, final_path


def _build_cfg(hawk_dir, sram_dir=None):
    base = BASE_CFG_HINT if os.path.isfile(BASE_CFG_HINT) else os.path.join(hawk_dir, 'config.ini')
    cfg = {}
    if os.path.isfile(base):
        with open(base, 'r', encoding='utf-8') as f:
            cfg = json.load(f)
    cfg.update({
        'SoundEnabled': False,
        'SoundThrottle': False,
        'ClockThrottle': False,
        'VSync': False,
        'Unthrottled': True,
        'SpeedPercent': 6400,
        'AcceptBackgroundInput': False,
        'CommonToolSettings': {},
        'CustomToolSettings': {},
        'RecentLua': {'recentlist': [], 'MAX_RECENT_FILES': 8, 'AutoLoad': False, 'Frozen': False},
    })
    paths = cfg.setdefault('PathEntries', {}).setdefault('Paths', [])
    for req in (
        {'Type': 'Base', 'Path': '.', 'System': 'Global_NULL'},
        {'Type': 'Firmware', 'Path': './Firmware', 'System': 'Global_NULL'},
    ):
        if not any(p.get('Type') == req['Type'] and p.get('System') == req['System'] for p in paths):
            paths.append(req)
    if sram_dir:
        sram_val = _lua_path(sram_dir)
        for p in paths:
            if p.get('Type') == 'Save RAM' and p.get('System') == 'PSX':
                p['Path'] = sram_val
                break
        else:
            paths.append({'Type': 'Save RAM', 'Path': sram_val, 'System': 'PSX'})
    return cfg


def _prepare_work(tag, job_path, out_dir, hawk_dir, blank_save=True):
    _validate_tag(tag)
    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    _kill_stale_tag(tag)

    sram_dir = None
    if blank_save:
        sram_dir = os.path.join(WORK_DIR, f'sram_{tag}')
        if os.path.exists(sram_dir):
            shutil.rmtree(sram_dir)
        os.makedirs(sram_dir, exist_ok=True)

    cfg_path = os.path.join(WORK_DIR, f'cfg_{tag}.ini')
    with open(cfg_path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(_build_cfg(hawk_dir, sram_dir), f, indent=2)

    job_wrap = os.path.join(WORK_DIR, f'job_{tag}.lua')
    drive_wrap = os.path.join(WORK_DIR, f'drive_{tag}.lua')
    out_lua = _lua_path(out_dir).rstrip('/') + '/'
    sdk_lua = _lua_path(SDK_DIR).rstrip('/') + '/'
    done_lua = _lua_path(job_wrap + '.done')
    with open(job_wrap, 'w', encoding='utf-8', newline='\n') as f:
        f.write(
            f'CTX = {{ OUT = {_lua_str(out_lua)}, TAG = {_lua_str(tag)}, '
            f'SDK = {_lua_str(sdk_lua)}, DONE = {_lua_str(done_lua)} }}\n'
        )
        f.write(f'local j = dofile({_lua_str(_lua_path(job_path))})\n')
        f.write('j.OUT = CTX.OUT; j.TAG = CTX.TAG; j.PRESS = j.PRESS or {}\n')
        f.write('return j\n')

    with open(DRIVE_LUA, 'r', encoding='utf-8') as f:
        drv = f.read().replace('__JOB__', _lua_path(job_wrap))
    with open(drive_wrap, 'w', encoding='utf-8', newline='\n') as f:
        f.write(drv)

    for p in (job_wrap + '.err', job_wrap + '.done', os.path.join(out_dir, 'log.txt')):
        if os.path.exists(p):
            os.remove(p)

    return cfg_path, drive_wrap, job_wrap


def run_job(job_path, disc='en', tag=None, out_dir=None, blank_save=True,
            timeout=180, load_state=None, dump_frames=None, dump_type=None):
    rom = resolve_disc(disc)
    job_abs = os.path.abspath(job_path)
    if not os.path.isfile(job_abs):
        raise SystemExit(f'Job not found: {job_abs}')
    raw_tag = tag or f'ps1_{os.path.splitext(os.path.basename(job_abs))[0]}'
    tag = _validate_tag(raw_tag)
    out_dir = os.path.abspath(out_dir or os.path.join(E2E_OUT_ROOT, f'sdk_{tag}'))

    hawk_dir, hawk_exe = _resolve_hawk()
    cfg_path, drive_wrap, job_wrap = _prepare_work(tag, job_abs, out_dir, hawk_dir, blank_save=blank_save)

    argv = [hawk_exe, f'--config={cfg_path}', f'--lua={drive_wrap}']
    if load_state:
        argv.append(f'--load-state={os.path.abspath(load_state)}')
    raw_dump_path = None
    final_dump_path = None
    if dump_frames:
        dt, raw_dump_path, final_dump_path = _resolve_dump_spec(dump_type, out_dir)
        for p in {raw_dump_path, final_dump_path}:
            if os.path.exists(p):
                os.remove(p)
        argv += [f'--dump-type={dt}', f'--dump-name={raw_dump_path}', f'--dump-length={dump_frames}', '--dump-close']
    argv.append(rom)

    si = None
    if os.name == 'nt':
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 6

    t0 = time.time()
    proc = subprocess.Popen(argv, cwd=hawk_dir, startupinfo=si)
    err_path = job_wrap + '.err'
    done_path = job_wrap + '.done'
    done_seen = None

    while True:
        if proc.poll() is not None:
            break
        now = time.time()
        if now - t0 > timeout:
            proc.kill()
            proc.wait()
            return {'ok': False, 'err': f'TIMEOUT after {timeout}s ({tag})', 'out_dir': out_dir, 'elapsed': now - t0}
        if dump_frames and os.path.exists(done_path):
            if os.path.isfile(err_path):
                proc.kill()
                proc.wait()
                break
            if done_seen is None:
                done_seen = now
            elif now - done_seen > 15:
                proc.kill()
                proc.wait()
                return {'ok': False, 'err': f'Job exited during dump (--frames {dump_frames} too high)', 'out_dir': out_dir, 'elapsed': now - t0}
        time.sleep(0.5)

    elapsed = time.time() - t0
    if final_dump_path and raw_dump_path and os.path.isfile(raw_dump_path) and raw_dump_path != final_dump_path:
        os.replace(raw_dump_path, final_dump_path)

    if os.path.isfile(err_path):
        with open(err_path, 'r', encoding='utf-8', errors='replace') as f:
            err_txt = f.read().strip()
        return {'ok': False, 'err': err_txt, 'out_dir': out_dir, 'elapsed': elapsed}

    if proc.returncode != 0:
        return {'ok': False, 'err': f'EmuHawk exited with code {proc.returncode} ({tag})', 'out_dir': out_dir, 'elapsed': elapsed}
    if not dump_frames and not os.path.isfile(done_path):
        return {'ok': False, 'err': f'EmuHawk exited before Lua completed (no .done marker for {tag})', 'out_dir': out_dir, 'elapsed': elapsed}
    if dump_frames and final_dump_path and not os.path.isfile(final_dump_path):
        return {'ok': False, 'err': f'Dump file not created: {final_dump_path}', 'out_dir': out_dir, 'elapsed': elapsed}

    log_path = os.path.join(out_dir, 'log.txt')
    log_txt = ''
    if os.path.isfile(log_path):
        with open(log_path, 'r', encoding='utf-8', errors='replace') as f:
            log_txt = f.read().strip()
    return {'ok': True, 'err': '', 'out_dir': out_dir, 'elapsed': elapsed, 'log': log_txt}


def run_trace(script_path, disc='jp', tag=None, out_dir=None, bios=None, timeout=180, fastboot=False):
    """Run a deterministic PCSX-Redux CLI Lua trace (with hardware breakpoints & cycle profiling)."""
    rom = resolve_disc(disc)
    bios_path = resolve_bios(disc, bios)
    script_abs = os.path.abspath(script_path)
    if not os.path.isfile(script_abs):
        raise SystemExit(f'Trace script not found: {script_abs}')
    raw_tag = tag or f'trace_{os.path.splitext(os.path.basename(script_abs))[0]}'
    tag = _validate_tag(raw_tag)
    out_dir = os.path.abspath(out_dir or os.path.join(E2E_OUT_ROOT, f'trace_{tag}'))

    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    _kill_redux_tag(tag)

    redux_dir, redux_exe = _resolve_redux()
    wrap_lua = os.path.join(WORK_DIR, f'trace_{tag}.lua')
    out_lua = _lua_path(out_dir).rstrip('/') + '/'
    sdk_lua = _lua_path(SDK_DIR).rstrip('/') + '/'
    done_path = wrap_lua + '.done'
    err_path = wrap_lua + '.err'
    for p in (done_path, err_path, os.path.join(out_dir, 'log.txt')):
        if os.path.exists(p):
            os.remove(p)

    with open(wrap_lua, 'w', encoding='utf-8', newline='\n') as f:
        f.write(
            f'CTX = {{ OUT = {_lua_str(out_lua)}, TAG = {_lua_str(tag)}, '
            f'SDK = {_lua_str(sdk_lua)}, DONE = {_lua_str(_lua_path(done_path))}, '
            f'ERR = {_lua_str(_lua_path(err_path))} }}\n'
            f'local ok, err = pcall(dofile, {_lua_str(_lua_path(script_abs))})\n'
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
        _kill_redux_tag(tag)
        return {'ok': False, 'err': f'PCSX-Redux TIMEOUT after {timeout}s ({tag})', 'out_dir': out_dir, 'elapsed': time.time() - t0}
    finally:
        _kill_redux_tag(tag)

    elapsed = time.time() - t0
    if os.path.isfile(err_path):
        with open(err_path, 'r', encoding='utf-8', errors='replace') as f:
            return {'ok': False, 'err': f.read().strip(), 'out_dir': out_dir, 'elapsed': elapsed}
    log_path = os.path.join(out_dir, 'log.txt')
    log_txt = open(log_path, 'r', encoding='utf-8', errors='replace').read().strip() if os.path.isfile(log_path) else ''
    if proc.returncode != 0:
        return {'ok': False, 'err': f'PCSX-Redux exit {proc.returncode}: {(stderr or stdout).strip()}', 'out_dir': out_dir, 'elapsed': elapsed, 'log': log_txt}
    return {'ok': True, 'err': '', 'out_dir': out_dir, 'elapsed': elapsed, 'log': log_txt}


def measure_wav_db(path, ss, dur):
    r = subprocess.run(
        ['ffmpeg', '-hide_banner', '-ss', str(ss), '-t', str(dur), '-i', path, '-af', 'volumedetect', '-f', 'null', '-'],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f'ffmpeg volumedetect failed on {path}:\n{r.stderr.strip()}')
    mean = re.search(r'mean_volume:\s*([-\d.]+ dB)', r.stderr)
    mx = re.search(r'max_volume:\s*([-\d.]+ dB)', r.stderr)
    if not mean or not mx:
        raise RuntimeError(f'volumedetect produced no stats for {path} ({ss}s+{dur}s)')
    return mean.group(1), mx.group(1)


def cmd_run(args):
    res = run_job(args.job, disc=args.disc, tag=args.tag, out_dir=args.out,
                  blank_save=args.blank_save, timeout=args.timeout, load_state=args.load_state)
    if res.get('log'):
        print(res['log'])
    if not res['ok']:
        sys.stderr.write(f"FAIL ({res['elapsed']:.1f}s): {res['err']}\n")
        raise SystemExit(1)
    print(f"OK ({res['elapsed']:.1f}s) -> {res['out_dir']}")


def cmd_rec(args):
    res = run_job(args.job, disc=args.disc, tag=args.tag, out_dir=args.out,
                  blank_save=args.blank_save, timeout=args.timeout,
                  dump_frames=args.frames, dump_type=args.type)
    if res.get('log'):
        print(res['log'])
    if not res['ok']:
        sys.stderr.write(f"FAIL ({res['elapsed']:.1f}s): {res['err']}\n")
        raise SystemExit(1)
    print(f"OK ({res['elapsed']:.1f}s) -> {res['out_dir']}")


def cmd_trace(args):
    res = run_trace(args.script, disc=args.disc, tag=args.tag, out_dir=args.out,
                    bios=args.bios, timeout=args.timeout, fastboot=args.fastboot)
    if res.get('log'):
        print(res['log'])
    if not res['ok']:
        sys.stderr.write(f"FAIL ({res['elapsed']:.1f}s): {res['err']}\n")
        raise SystemExit(1)
    print(f"OK ({res['elapsed']:.1f}s) -> {res['out_dir']}")


def cmd_audio_diff(args):
    print(f'{"WINDOW":36s} | {"A (mean / max)":23s} | {"B (mean / max)":23s}')
    for spec in args.window:
        label, s1, s2, dur = spec.rsplit(':', 3)
        ma, xa = measure_wav_db(args.wav_a, float(s1), float(dur))
        mb, xb = measure_wav_db(args.wav_b, float(s2), float(dur))
        print(f'{label:36s} | {ma:9s} / {xa:11s} | {mb:9s} / {xb:11s}')


def cmd_e2e(args):
    if not os.path.isdir(E2E_DIR):
        raise SystemExit('No E2E directory found.')
    tests = sorted(f for f in os.listdir(E2E_DIR) if f.endswith('.lua'))
    if args.only:
        want = {x.strip().replace('.lua', '') for x in args.only.split(',')}
        tests = [f for f in tests if f[:-4] in want]
    if not tests:
        raise SystemExit('No E2E tests matched.')

    print(f'Running {len(tests)} PS1 E2E tests on --disc {args.disc} (workers={args.jobs})...')
    failed = 0

    def _one(fname):
        name = fname[:-4]
        tag = f'ps1_e2e_{name}'
        out = os.path.join(E2E_OUT_ROOT, tag)
        res = run_job(os.path.join(E2E_DIR, fname), disc=args.disc, tag=tag, out_dir=out,
                      blank_save=True, timeout=args.timeout)
        return name, res

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for name, res in ex.map(_one, tests):
            passed = res['ok'] and 'PASS ' in res.get('log', '')
            if passed:
                pass_ln = [ln for ln in res['log'].splitlines() if 'PASS ' in ln][-1]
                print(f'  [PASS] {name:24s} ({res["elapsed"]:4.1f}s)  {pass_ln}')
            else:
                failed += 1
                msg = res['err'] or (res.get('log', '').splitlines()[-1] if res.get('log') else 'no PASS line')
                print(f'  [FAIL] {name:24s} ({res["elapsed"]:4.1f}s)  {msg}')
    if failed:
        raise SystemExit(1)
    print(f'All {len(tests)} PS1 E2E tests passed.')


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
    p_ad.set_defaults(fn=cmd_audio_diff)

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
