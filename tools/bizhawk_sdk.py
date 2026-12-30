"""tools/bizhawk_sdk.py - Shared deterministic BizHawk runner, audio comparator & E2E harness.

Used by both tools/saturn_sdk/hawk.py and tools/ps1_sdk/hawk.py. 100% pure Python 3 stdlib.
"""
import concurrent.futures, json, os, re, shutil, subprocess, sys, time

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
DRIVE_LUA = os.path.join(TOOLS_DIR, 'bizhawk_drive.lua')
_TAG_RE = re.compile(r'^[A-Za-z0-9_-]+$')


def lua_path(p):
    return os.path.abspath(p).replace('\\', '/')


def lua_str(s):
    """Encode a Python string as a valid Lua string literal (preserving UTF-8, no \\uXXXX escapes)."""
    return json.dumps(s, ensure_ascii=False)


def validate_tag(tag):
    if not tag or not _TAG_RE.match(tag):
        raise ValueError(f'Invalid tag {tag!r}: only [A-Za-z0-9_-] allowed')
    return tag


def resolve_hawk():
    """Locate BizHawk via BIZHAWK_DIR (folder or executable) or PATH."""
    d = os.environ.get('BIZHAWK_DIR')
    if d:
        exe = os.path.join(d, 'EmuHawk.exe') if os.path.isdir(d) else d
        if os.path.isfile(exe):
            exe = os.path.abspath(exe)
            return os.path.dirname(exe), exe
        raise SystemExit(f'BIZHAWK_DIR does not contain EmuHawk.exe: {d}')
    exe = shutil.which('EmuHawk.exe') or shutil.which('EmuHawk')
    if exe:
        exe = os.path.abspath(exe)
        return os.path.dirname(exe), exe
    raise SystemExit('BizHawk not found: set BIZHAWK_DIR or add EmuHawk.exe to PATH')


def resolve_dump_spec(dump_type, out_dir):
    """Map CLI --type (wav|avi|nut|ffmpeg) to BizHawk --dump-type and (raw_path, final_path)."""
    dt = {'wav': 'wave', 'avi': 'ffmpeg'}.get(dump_type, dump_type or 'nut')
    ext = 'avi' if dt == 'ffmpeg' else dt
    raw_path = os.path.join(out_dir, f'av.{ext}')
    if dump_type == 'wav':
        final_path = os.path.join(out_dir, 'av.wav')
    elif dt == 'nut':
        # BizHawk's NUT writer segments output as av_0000.nut, av_0001.nut, ...
        final_path = os.path.join(out_dir, 'av_0000.nut')
    else:
        final_path = raw_path
    return dt, raw_path, final_path


def kill_stale_tag(tag):
    validate_tag(tag)
    if os.name != 'nt':
        return
    cmd = (
        f"Get-CimInstance Win32_Process -Filter \"Name = 'EmuHawk.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*cfg_{tag}.ini*' }} | "
        f"ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force }}"
    )
    subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True)


def build_cfg(hawk_dir, sram_dir=None, *, system='SAT', preferred_core=None):
    """Build a per-run BizHawk config dict from hawk_dir/config.ini (or minimal defaults)."""
    base = os.path.join(hawk_dir, 'config.ini')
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
    if preferred_core:
        cfg.setdefault('PreferredCores', {})[system] = preferred_core
    paths = cfg.setdefault('PathEntries', {}).setdefault('Paths', [])
    for req in (
        {'Type': 'Base', 'Path': '.', 'System': 'Global_NULL'},
        {'Type': 'Firmware', 'Path': './Firmware', 'System': 'Global_NULL'},
    ):
        if not any(p.get('Type') == req['Type'] and p.get('System') == req['System'] for p in paths):
            paths.append(req)
    if sram_dir:
        sram_val = lua_path(sram_dir)
        for p in paths:
            if p.get('Type') == 'Save RAM' and p.get('System') == system:
                p['Path'] = sram_val
                break
        else:
            paths.append({'Type': 'Save RAM', 'Path': sram_val, 'System': system})
    return cfg


def _prepare_work(tag, job_path, out_dir, hawk_dir, work_dir, sdk_dir, *,
                  system, preferred_core=None, poke_dom='Work Ram High', dump_dom='Work Ram High',
                  blank_save=True):
    validate_tag(tag)
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    kill_stale_tag(tag)

    sram_dir = None
    if blank_save:
        sram_dir = os.path.join(work_dir, f'sram_{tag}')
        if os.path.exists(sram_dir):
            shutil.rmtree(sram_dir)
        os.makedirs(sram_dir, exist_ok=True)

    cfg_path = os.path.join(work_dir, f'cfg_{tag}.ini')
    with open(cfg_path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(build_cfg(hawk_dir, sram_dir, system=system, preferred_core=preferred_core), f, indent=2)

    job_wrap = os.path.join(work_dir, f'job_{tag}.lua')
    drive_wrap = os.path.join(work_dir, f'drive_{tag}.lua')
    out_lua = lua_path(out_dir).rstrip('/') + '/'
    sdk_lua = lua_path(sdk_dir).rstrip('/') + '/'
    done_lua = lua_path(job_wrap + '.done')
    with open(job_wrap, 'w', encoding='utf-8', newline='\n') as f:
        f.write(
            f'CTX = {{ OUT = {lua_str(out_lua)}, TAG = {lua_str(tag)}, '
            f'SDK = {lua_str(sdk_lua)}, DONE = {lua_str(done_lua)}, '
            f'POKE_DOM = {lua_str(poke_dom)}, DUMP_DOM = {lua_str(dump_dom)} }}\n'
        )
        f.write(f'local j = dofile({lua_str(lua_path(job_path))})\n')
        f.write('j.OUT = CTX.OUT; j.TAG = CTX.TAG; j.PRESS = j.PRESS or {}\n')
        f.write('return j\n')

    with open(DRIVE_LUA, 'r', encoding='utf-8') as f:
        drv = f.read().replace('__JOB__', lua_path(job_wrap))
    with open(drive_wrap, 'w', encoding='utf-8', newline='\n') as f:
        f.write(drv)

    for p in (job_wrap + '.err', job_wrap + '.done', os.path.join(out_dir, 'log.txt')):
        if os.path.exists(p):
            os.remove(p)

    return cfg_path, drive_wrap, job_wrap


def run_job(job_path, rom, *, tag, out_dir, work_dir, sdk_dir, system,
            preferred_core=None, poke_dom='Work Ram High', dump_dom='Work Ram High',
            blank_save=True, timeout=180, load_state=None, dump_frames=None, dump_type=None):
    """Run a BizHawk Lua job deterministically. Returns {'ok', 'log', 'out_dir', 'elapsed', 'err'}."""
    job_abs = os.path.abspath(job_path)
    if not os.path.isfile(job_abs):
        raise SystemExit(f'Job not found: {job_abs}')
    tag = validate_tag(tag)
    out_dir = os.path.abspath(out_dir)

    hawk_dir, hawk_exe = resolve_hawk()
    cfg_path, drive_wrap, job_wrap = _prepare_work(
        tag, job_abs, out_dir, hawk_dir, work_dir, sdk_dir,
        system=system, preferred_core=preferred_core, poke_dom=poke_dom, dump_dom=dump_dom,
        blank_save=blank_save,
    )

    argv = [hawk_exe, f'--config={cfg_path}', f'--lua={drive_wrap}']
    if load_state:
        argv.append(f'--load-state={os.path.abspath(load_state)}')
    raw_dump_path = None
    final_dump_path = None
    if dump_frames:
        dt, raw_dump_path, final_dump_path = resolve_dump_spec(dump_type, out_dir)
        for p in {raw_dump_path, final_dump_path}:
            if os.path.exists(p):
                os.remove(p)
        if dt == 'nut' and os.path.isdir(out_dir):
            for fn in os.listdir(out_dir):
                if fn.startswith('av_') and fn.endswith('.nut'):
                    os.remove(os.path.join(out_dir, fn))
        argv += [f'--dump-type={dt}', f'--dump-name={raw_dump_path}', f'--dump-length={dump_frames}', '--dump-close']
    argv.append(rom)

    si = None
    if os.name == 'nt':
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 6  # SW_MINIMIZE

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


def print_result(res):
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


def run_e2e_suite(label, e2e_dir, out_root, tag_prefix, run_fn, *, disc, jobs, only=None, timeout=180):
    if not os.path.isdir(e2e_dir):
        raise SystemExit(f'No E2E directory found: {e2e_dir}')
    tests = sorted(f for f in os.listdir(e2e_dir) if f.endswith('.lua'))
    if only:
        want = {x.strip().replace('.lua', '') for x in only.split(',')}
        tests = [f for f in tests if f[:-4] in want]
    if not tests:
        raise SystemExit('No E2E tests matched.')

    print(f'Running {len(tests)} {label} E2E tests on --disc {disc} (workers={jobs})...')
    failed = 0

    def _one(fname):
        name = fname[:-4]
        tag = f'{tag_prefix}{name}'
        out = os.path.join(out_root, tag)
        res = run_fn(os.path.join(e2e_dir, fname), disc=disc, tag=tag, out_dir=out,
                     blank_save=True, timeout=timeout)
        return name, res

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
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
    print(f'All {len(tests)} {label} E2E tests passed.')
