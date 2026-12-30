#!/usr/bin/env python3
"""Stdlib-only regression tests for tools/ips.py, tools/bps.py, make_ips.py, and tools/release.py.
--no-saturn and --no-ps1 skip the respective disc round-trips."""
import contextlib, io, json, mmap, os, shutil, struct, subprocess, sys, tempfile, urllib.error, urllib.request, zipfile, zlib
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, ROOT)


class BlockPIL:
    def find_spec(self, name, *args):
        if name == 'PIL' or name.startswith('PIL.'):
            raise ImportError('PIL blocked: IPS tools must stay stdlib-only')


# installed before importing the tools so a top-level PIL import in them fails too
sys.meta_path.insert(0, BlockPIL())
import bps, ips, logo, make_ips, make_puyopuy2e_md, make_puyopuy2e_saturn, make_puyopuy2e_ps1, ps1_iso, release


POWERSHELL = shutil.which('powershell') or shutil.which('pwsh')
PS_PATCH = [POWERSHELL, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', Path(__file__).resolve().with_name('patch.ps1')]


def test_bps_edge_cases():
    def roundtrip(src, dst):
        patch = bps.encode(src, dst)
        with tempfile.TemporaryFile() as f:
            bps.apply(src, patch, f)
            f.seek(0)
            assert f.read() == dst, (len(src), len(dst))
        return patch

    src = bytes((i * 7919) & 0xff for i in range(3 << 20))     # spans several 1 MB chunks
    dst = bytearray(src)
    dst[5:9] = b'abcd'
    dst[(1 << 20) - 2:(1 << 20) + 2] = b'WXYZ'                  # change across a chunk boundary
    dst[-1] ^= 1
    assert len(roundtrip(src, bytes(dst))) < 64
    for s, d in ((b'', b''), (b'abc', b'abc'), (b'abc', b'abcdef'), (b'abcdef', b'abc'), (b'', b'xyz'), (b'abc', b'')):
        roundtrip(s, d)
    # header layout and varints against the spec: 'BPS1', sizes 3 and 6, no metadata
    assert bps.encode(b'abc', b'abcdef')[:7] == b'BPS1\x83\x86\x80'
    assert bps._read_varint(bps._varint(300), 0) == (300, 2)

    patch = bps.encode(b'abc', b'abd')
    for bad_src, bad_patch, msg in ((b'abx', patch, 'wrong source'),
                                    (b'abc', patch[:-5] + b'\0' + patch[-4:], 'corrupt')):
        try:
            bps.apply(bad_src, bad_patch, tempfile.TemporaryFile())
            raise AssertionError('accepted ' + msg)
        except ValueError as e:
            assert msg in str(e), e
    print('PASS bps unit edge cases')

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        (t / 'src.bin').write_bytes(b'abc')
        helpers = [PS_PATCH] if POWERSHELL else []
        if shutil.which('sh'):
            (t / 'patch.sh').write_bytes(make_ips._script('patch.sh'))
            helpers.append(['sh', 'patch.sh'])
        # A correct patch CRC with a bad target CRC fails only after all writes.
        bad_target = patch[:-8] + bytes(4)
        bad_target += struct.pack('<I', zlib.crc32(bad_target))
        for cmd in helpers:
            out = t / 'out.bin'
            out.write_bytes(b'keep')
            for data, error in [(patch[:-1] + bytes([patch[-1] ^ 1]), b'patch CRC32 mismatch'),
                                (bad_target, b'target CRC32'), (patch, None)]:
                (t / 'p.bps').write_bytes(data)
                result = subprocess.run([*cmd, 'src.bin', 'p.bps', 'out.bin'],
                                        cwd=td, capture_output=True, timeout=30)
                if error:
                    assert result.returncode and error in result.stderr, result.stderr
                    assert out.read_bytes() == b'keep'
                else:
                    assert not result.returncode and out.read_bytes() == b'abd', result.stderr
            print('PASS', cmd[0], 'replaces existing output only after BPS verification')

    if shutil.which('sh'):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            (t / 'src.bin').write_bytes(src)
            grown = bytes(dst) + b'x' * 10      # Saturn Track 1 grows (PUYOSHOW.FLD moves to its end)
            (t / 'p.bps').write_bytes(bps.encode(src, grown))
            helper = t / 'patch.sh'
            helper.write_bytes(make_ips._script('patch.sh'))
            missing = 'perl() { return 1; }; python3() { return 1; }; . "$0"'
            result = subprocess.run(['sh', '-c', missing, helper, 'src.bin', 'p.bps', 'out.bin'],
                                    cwd=td, capture_output=True)
            assert result.returncode and b'BPS patches require' in result.stderr, result.stderr
            assert not (t / 'out.bin').exists() and not list(t.glob('*.cue'))
            # Also exercise a minimal Perl installation missing the required modules.
            fallback = 'perl() { return 1; }; python3() { "$PY" "$@"; }; . "$0"'
            for cmd in (['sh'], ['sh', '-c', fallback]):
                subprocess.run([*cmd, helper, 'src.bin', 'p.bps', 'out.bin'], cwd=td, check=True,
                               env=dict(os.environ, PY=Path(sys.executable).as_posix()), capture_output=True)
                assert (t / 'out.bin').read_bytes() == grown
            assert 'FILE "PUYO_PUYO_TSU____ (Track 2).bin"' in (t / 'Puyo Puyo 2 (English).cue').read_text()
        print('PASS patch.sh applies a BPS patch')


def test_ips_edge_cases():
    # Identical buffers
    src = bytes(range(256))
    p = ips.encode(src, src)
    assert p == b'PATCHEOF' and ips.apply(src, p) == src

    # RLE compression inside, at edge, and short (<14) non-RLE run inside changed region
    dst = bytearray(src)
    dst[10:60] = b'\xaa' * 50
    dst[100:105] = b'HELLO'
    dst[105:118] = b'\x33' * 13
    dst[118:143] = b'\x55' * 25
    dst[143:148] = b'WORLD'
    p = ips.encode(src, bytes(dst))
    assert ips.apply(src, p) == bytes(dst)
    assert len(p) < 75, f'expected RLE savings, got {len(p)} bytes'

    # 0x454f46 ('EOF') offset edge case (both normal and RLE starting right at 0x454f46)
    big_src = bytearray(0x455000)
    big_dst = bytearray(big_src)
    big_dst[0x454f46:0x454f4a] = b'TEST'
    p = ips.encode(big_src, big_dst)
    assert ips.apply(big_src, p) == bytes(big_dst)

    big_dst2 = bytearray(big_src)
    big_dst2[0x454f46:0x454f66] = b'\x77' * 32
    p2 = ips.encode(big_src, big_dst2)
    assert ips.apply(big_src, p2) == bytes(big_dst2)

    # Chunk larger than 0xffff (65535 bytes)
    s70 = bytes(70000)
    d70 = bytes((i * 37 + 1) & 0xff for i in range(70000))
    p70 = ips.encode(s70, d70)
    assert ips.apply(s70, p70) == d70

    # Expansion + truncation
    p_grow = ips.encode(b'abc', b'abcdef')
    assert ips.apply(b'abc', p_grow) == b'abcdef'
    p_cut = ips.encode(b'abcdef', b'abc')
    assert ips.apply(b'abcdef', p_cut) == b'abc'
    print('PASS ips unit edge cases')


def test_git_changelog():
    def git(cwd, *args):
        subprocess.run(['git', '-C', cwd, *args], check=True, capture_output=True, text=True)

    with tempfile.TemporaryDirectory() as td:
        git(td, 'init')
        git(td, 'config', 'user.email', 'test@example.com')
        git(td, 'config', 'user.name', 'Tester')
        (Path(td) / 'a.txt').write_text('1')
        git(td, 'add', 'a.txt')
        git(td, 'commit', '-m', 'Initial commit')
        prev, commits = release.git_changelog(td)
        assert prev == '' and commits == ['Initial commit']

        git(td, 'tag', 'r20261124-0000001')
        (Path(td) / 'a.txt').write_text('2')
        git(td, 'commit', '-am', 'Fix Nomi icon arrow')
        (Path(td) / 'a.txt').write_text('3')
        git(td, 'commit', '-am', 'Add Mega Drive IPS patches')
        prev, commits = release.git_changelog(td)
        assert prev == 'r20261124-0000001'
        assert commits == ['Add Mega Drive IPS patches', 'Fix Nomi icon arrow']

        notes = release.release_notes(
            repo='me/repo', tag='r20261124-0000002', prev_tag=prev, commits=commits, updated=['Saturn v1.1'],
        )
        assert notes.startswith('**Updated:** Saturn v1.1\n\n### Changes')
        assert '### Changes\n- Add Mega Drive IPS patches\n- Fix Nomi icon arrow' in notes
        assert '### Base ROMs required\n\n| Platform |' in notes
        assert '### Auto-patcher' in notes and '#### Windows (PowerShell)' in notes and '#### Linux / macOS' in notes
        assert '| Saturn | `PUYO_PUYO_TSU____ (Track 1).bin`' in notes and 'Saturn/PlayStation .bps' in notes
        assert '| PlayStation |' in notes and '45cdf1fa' in notes and 'MODE2/2352' in notes
        assert '### Manual patching' in notes and 'RomPatcher.js' in notes and 'Lunar IPS' not in notes
        assert 'https://github.com/me/repo/compare/r20261124-0000001...r20261124-0000002' in notes
        assert '(https://github.com/me/repo/releases/download/r20261124-0000002/LICENSE-spleen.txt)' in notes
        assert 'Copyright (c)' not in notes      # the notice ships as a file, not in the body
    print('PASS git_changelog + release notes')


def test_number_versions():
    def arcade(ips, script=b'sh'):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('epr-17241.ic32.ips', ips)
            z.writestr('patch.sh', script)
        return buf.getvalue()

    def release_of(files, vers=None):
        with tempfile.TemporaryDirectory() as td:
            for name, data in files.items():
                (Path(td) / name).write_bytes(data)
            v = release.number_versions(td, prev[0], vers or v_map)
            new = release.new_files(td, prev[0])
            prev[0] = {f.name: f.read_bytes() for f in Path(td).iterdir() if f.name != release.SUMS}
            return v, sorted(f.name for f in Path(td).iterdir()), new

    v_map = {'arcade': 'v1.0', 'md': 'v1.0', 'saturn': 'v1.0', 'ps1': 'v1.0'}
    build = {'puyopuy2e-arcade-ips.zip': arcade(b'A'), 'puyopuy2e-md.ips': b'M',
             'puyopuy2e-saturn.bps': b'S', 'patch.sh': b'sh'}
    # a prior RC release promotes cleanly to the configured versions across all platforms
    prev = [{'puyopuy2e-arcade-rc3-ips.zip': arcade(b'A'), 'puyopuy2e-md-rc2.ips': b'M',
             'puyopuy2e-saturn-rc4.bps': b'S'}]
    vers, names, _ = release_of(build)
    assert vers == {'arcade': ('v1.0', True), 'md': ('v1.0', True), 'saturn': ('v1.0', True)}, vers
    assert names == [release.SUMS, 'patch.sh', 'puyopuy2e-arcade-v1.0-ips.zip',
                     'puyopuy2e-md-v1.0.ips', 'puyopuy2e-saturn-v1.0.bps'], names
    # changing a platform's patch without bumping its version is rejected without renaming earlier platforms
    with tempfile.TemporaryDirectory() as td:
        for name, data in dict(build, **{'puyopuy2e-saturn.bps': b'S2'}).items():
            (Path(td) / name).write_bytes(data)
        try:
            release.number_versions(td, prev[0], v_map)
            raise AssertionError('accepted unbumped patch change')
        except SystemExit as e:
            assert 'saturn' in str(e) and 'v1.0' in str(e)
        assert sorted(f.name for f in Path(td).iterdir()) == sorted(build), 'half-renamed dist on error'
    v_map['saturn'] = 'v1.1'
    vers, _, new = release_of(dict(build, **{'puyopuy2e-saturn.bps': b'S2'}))
    assert vers == {'arcade': ('v1.0', False), 'md': ('v1.0', False), 'saturn': ('v1.1', True)}, vers
    assert new == ['puyopuy2e-saturn-v1.1.bps'], new
    vers, _, new = release_of(dict(build, **{'puyopuy2e-saturn.bps': b'S2'}))
    assert new == [], new                       # nothing to publish
    # patcher scripts (loose or inside the arcade zip) move no version but are still published
    vers, _, new = release_of(dict(build, **{'puyopuy2e-saturn.bps': b'S2', 'patch.sh': b'sh2',
                                             'puyopuy2e-arcade-ips.zip': arcade(b'A', b'sh2')}))
    assert not any(changed for _, changed in vers.values()), vers
    assert new == ['patch.sh', 'puyopuy2e-arcade-v1.0-ips.zip'], new
    v_map['arcade'] = 'v1.1'
    vers, _, _ = release_of(dict(build, **{'puyopuy2e-saturn.bps': b'S2', 'puyopuy2e-arcade-ips.zip': arcade(b'A2')}))
    assert vers['arcade'] == ('v1.1', True) and not vers['saturn'][1], vers
    v_map['md'] = 'v1.1'
    vers, names, _ = release_of(dict(build, **{'puyopuy2e-saturn.bps': b'S2', 'puyopuy2e-arcade-ips.zip': arcade(b'A2'),
                                               'puyopuy2e-md-with-red-puyos.ips': b'W'}))
    assert vers['md'] == ('v1.1', True) and 'puyopuy2e-md-v1.1-with-red-puyos.ips' in names, (vers, names)
    prev = [{}]
    vers, names, _ = release_of({'puyopuy2e-ps1.bps': b'P'})
    assert vers == {'ps1': ('v1.0', True)} and 'puyopuy2e-ps1-v1.0.bps' in names
    v_map['ps1'] = 'v1.1'
    vers, _, _ = release_of({'puyopuy2e-ps1.bps': b'P2'})
    assert vers == {'ps1': ('v1.1', True)}
    vers, _, new = release_of({'puyopuy2e-ps1.bps': b'P2'})
    assert vers == {'ps1': ('v1.1', False)} and not new
    v_map['ps1'] = 'v1.1.1'
    vers, names, _ = release_of({'puyopuy2e-ps1.bps': b'P3'})
    assert vers == {'ps1': ('v1.1.1', True)} and 'puyopuy2e-ps1-v1.1.1.bps' in names
    vers, _, new = release_of({'puyopuy2e-ps1.bps': b'P3'})
    assert vers == {'ps1': ('v1.1.1', False)} and not new
    for name in ('src.bin', 'puyopuy2e-ps1.bin', 'puyopuy2e-ps1-jp.bps', 'puyopuy2e-ps1-v1.0-jp.bps',
                 'puyopuy2e-saturn-bot.bps', 'puyopuy2e-ps1-bot.bps', 'game.cue', 'puyopuy2.zip'):
        try:
            release_of({'puyopuy2e-ps1.bps': b'P', name: b'unrelated'})
            raise AssertionError('included ' + name)
        except SystemExit as e:
            assert name in str(e)
    # default vers comes from tools/versions.py (v1.1 for all four platforms)
    prev = [{}]
    with tempfile.TemporaryDirectory() as td:
        for name, data in {'puyopuy2e-arcade-ips.zip': arcade(b'A'), 'puyopuy2e-md.ips': b'M',
                           'puyopuy2e-saturn.bps': b'S', 'puyopuy2e-ps1.bps': b'P'}.items():
            (Path(td) / name).write_bytes(data)
        vers = release.number_versions(td, prev[0])
        assert all(v == (release.versions.VERSIONS[p], True) for p, v in vers.items()), vers
    print('PASS per-platform version numbering')


def test_previous_assets():
    def rel(tag, sums=True, draft=False):
        names = ['puyopuy2e-md-v1.0.ips', 'patch.sh'] + ([release.SUMS] if sums else [])
        return {'tag_name': tag, 'draft': draft,
                'assets': [{'name': n, 'browser_download_url': f'https://dl/{tag}/{n}'} for n in names]}

    listed = [rel('r6', draft=True), rel('r5'), rel('r4', sums=False), rel('r3'), rel('r2')]
    orig_req, orig_open = release._gh_request, urllib.request.urlopen
    release._gh_request = lambda *a, **k: listed
    urllib.request.urlopen = lambda url, timeout=None: contextlib.closing(io.BytesIO(url.encode()))
    try:
        got = release.previous_assets('me/repo', 'r7', 'tok')                     # new tag: newest
        assert got == {n: f'https://dl/r5/{n}'.encode() for n in ('puyopuy2e-md-v1.0.ips', 'patch.sh')}, got
        got = release.previous_assets('me/repo', 'r5', 'tok')                     # re-run: skips r4 (incomplete)
        assert got == {n: f'https://dl/r3/{n}'.encode() for n in ('puyopuy2e-md-v1.0.ips', 'patch.sh')}, got
        assert release.previous_assets('me/repo', 'r2', 'tok') == {}              # nothing older
    finally:
        release._gh_request, urllib.request.urlopen = orig_req, orig_open
    print('PASS previous release lookup')


def test_publish_mock():
    class FakeResp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def run_case(existing_releases, **kwargs):
        calls = []
        payloads = []
        created = {
            'id': 42, 'tag_name': kwargs.get('tag', 'r20261124-1234567'),
            'draft': kwargs.get('draft', False), 'html_url': 'https://example/rel',
            'assets': existing_releases[0]['assets'] if existing_releases else [],
        }

        def fake_urlopen(req, timeout=None):
            assert timeout == release.HTTP_TIMEOUT
            calls.append((req.get_method(), req.full_url, req.get_header('Content-type')))
            if req.get_method() == 'GET' and '/releases/tags/' in req.full_url:
                pub = next((r for r in existing_releases if not r.get('draft')), None)
                if pub is not None:
                    return FakeResp(json.dumps(pub).encode())
                raise urllib.error.HTTPError(req.full_url, 404, 'Not Found', {}, io.BytesIO(b''))
            if req.get_method() == 'GET':
                return FakeResp(json.dumps(existing_releases).encode())
            if req.get_method() in ('POST', 'PATCH') and '/assets' not in req.full_url:
                payloads.append(json.loads(req.data.decode('utf-8')))
                return FakeResp(json.dumps(created).encode())
            return FakeResp(b'{}')

        orig_open = urllib.request.urlopen
        urllib.request.urlopen = fake_urlopen
        try:
            with tempfile.TemporaryDirectory() as td:
                f1 = Path(td) / 'a.ips'
                f2 = Path(td) / 'b.zip'
                f1.write_bytes(b'PATCHEOF')
                f2.write_bytes(b'PK')
                f3 = Path(td) / release.SUMS
                f3.write_text('sums')
                url = release.publish_github_release('me/repo', kwargs.pop('tag'), [str(f3), str(f1), str(f2)],
                                                     'tok', **kwargs)
                assert url == 'https://example/rel'
        finally:
            urllib.request.urlopen = orig_open
        return calls, payloads

    # 1. Brand-new release per revision (404 on tag lookup -> check drafts -> POST /releases)
    c_new, p_new = run_case([], tag='r20261124-abc1234', target='a' * 40)
    assert c_new == [
        ('GET', 'https://api.github.com/repos/me/repo/releases/tags/r20261124-abc1234', None),
        ('GET', 'https://api.github.com/repos/me/repo/releases?per_page=30', None),
        ('POST', 'https://api.github.com/repos/me/repo/releases', 'application/json'),
        ('POST', 'https://uploads.github.com/repos/me/repo/releases/42/assets?name=a.ips', 'application/octet-stream'),
        ('POST', 'https://uploads.github.com/repos/me/repo/releases/42/assets?name=b.zip', 'application/zip'),
        ('POST', 'https://uploads.github.com/repos/me/repo/releases/42/assets?name=SHA256SUMS.txt', 'text/plain'),
    ], c_new
    assert len(p_new) == 1 and p_new[0].get('make_latest') == 'true', p_new

    # 2. Idempotent re-run on already-published revision (O(1) tag lookup -> PATCH + replace asset)
    pub_rel = [{'id': 42, 'tag_name': 'r20261124-abc1234', 'draft': False, 'html_url': 'https://example/rel',
                'assets': [{'id': 99, 'name': 'a.ips'}, {'id': 98, 'name': release.SUMS}]}]
    c_upd, p_upd = run_case(pub_rel, tag='r20261124-abc1234', target='a' * 40)
    assert c_upd == [
        ('GET', 'https://api.github.com/repos/me/repo/releases/tags/r20261124-abc1234', None),
        ('PATCH', 'https://api.github.com/repos/me/repo/releases/42', 'application/json'),
        ('DELETE', 'https://api.github.com/repos/me/repo/releases/assets/98', None),   # sums first: incomplete
        ('DELETE', 'https://api.github.com/repos/me/repo/releases/assets/99', None),
        ('POST', 'https://uploads.github.com/repos/me/repo/releases/42/assets?name=a.ips', 'application/octet-stream'),
        ('POST', 'https://uploads.github.com/repos/me/repo/releases/42/assets?name=b.zip', 'application/zip'),
        ('POST', 'https://uploads.github.com/repos/me/repo/releases/42/assets?name=SHA256SUMS.txt', 'text/plain'),
    ], c_upd
    assert len(p_upd) == 1 and p_upd[0].get('make_latest') == 'true', p_upd

    # A custom tag already hosting a PS1 patch must not keep an unlisted regional variant.
    pub_rel[0]['assets'].append({'id': 100, 'name': 'puyopuy2e-ps1-v1.0-jp.bps'})
    try:
        run_case(pub_rel, tag='r20261124-abc1234')
        raise AssertionError('accepted a conflicting tag')
    except SystemExit as e:
        assert 'separate release tag' in str(e)

    # 3. Updating an existing draft (404 on tag lookup -> found in drafts -> PATCH)
    draft_rel = [{'id': 42, 'tag_name': 'r20261124-abc1234', 'draft': True, 'html_url': 'https://example/rel',
                  'assets': []}]
    c_draft, p_draft = run_case(draft_rel, tag='r20261124-abc1234', target='a' * 40, draft=True)
    assert c_draft[:3] == [
        ('GET', 'https://api.github.com/repos/me/repo/releases/tags/r20261124-abc1234', None),
        ('GET', 'https://api.github.com/repos/me/repo/releases?per_page=30', None),
        ('PATCH', 'https://api.github.com/repos/me/repo/releases/42', 'application/json'),
    ], c_draft
    assert len(p_draft) == 1 and 'make_latest' not in p_draft[0], p_draft
    # 4. Reusing a tag with a stale non-PS1 patch asset is rejected
    stale_rel = [{'id': 9, 'tag_name': 'r-stale', 'draft': False, 'html_url': 'https://example/rel',
                  'assets': [{'id': 99, 'name': 'puyopuy2e-md-v1.0.ips'}]}]
    try:
        run_case(stale_rel, tag='r-stale')
        raise AssertionError('accepted reused tag with stale patch asset')
    except SystemExit as e:
        assert 'puyopuy2e-md-v1.0.ips' in str(e)
    print('PASS GitHub release publisher mock (new + published re-run + draft + stale-asset reject)')


def test_rom_ips():
    md_rom = os.path.join(ROOT, make_puyopuy2e_md.ORIG_NAME)
    arc_rom = os.path.join(ROOT, 'puyopuy2.zip')
    with tempfile.TemporaryDirectory(prefix='pp2e_ips_') as td:
        helpers = [PS_PATCH] if POWERSHELL else []
        if shutil.which('sh'):
            sh_helper = Path(td, 'patch.sh')
            sh_helper.write_bytes(make_ips._script('patch.sh'))
            helpers.append(['sh', sh_helper])
        if os.path.exists(md_rom):
            arts = make_ips.build_md_ips(md_rom, td, list(logo.MODES))
            assert len(arts) == 3
            want_md = zlib.crc32(ips.apply(Path(md_rom).read_bytes(), Path(arts[1]).read_bytes()))
            for i, helper in enumerate(helpers):
                out_md = Path(td, f'patched_{i}.md')
                subprocess.run([*helper, Path(md_rom).resolve(), arts[1], out_md], check=True)
                assert zlib.crc32(out_md.read_bytes()) == want_md
            print('PASS Mega Drive IPS round-trip (3/3 logo modes + patch helpers)')
        if os.path.exists(arc_rom):
            arts = make_ips.build_arcade_ips(arc_rom, td, list(logo.MODES))
            assert len(arts) == 3
            for zpath in arts:
                with zipfile.ZipFile(zpath) as z:
                    assert sorted(z.namelist()) == [
                        'README.txt', 'epr-17240.ic31.ips', 'epr-17241.ic32.ips', 'patch.ps1', 'patch.sh'
                    ]
                    assert b'\r\n' not in z.read('patch.sh'), 'patch.sh must use LF line endings'
                    assert b'Frederic Cambus' in z.read('README.txt')
            import make_puyopuy2e
            want_ev, want_od = make_puyopuy2e.EXPECTED[logo.DEFAULT_MODE]
            for i, helper in enumerate(helpers):
                is_ps = helper is PS_PATCH
                for mame, flag, names in ((False, [], ('pp2e-17241.ic32', 'pp2e-17240.ic31')),
                                          (True, ['-Mame' if is_ps else '--mame'], ('epr-17241.ic32', 'epr-17240.ic31'))):
                    out_zip = Path(td, f'arc_{i}_{int(mame)}.zip')
                    subprocess.run([*helper, Path(arc_rom).resolve(), arts[1], out_zip, *flag], check=True)
                    with zipfile.ZipFile(out_zip) as z:
                        assert (zlib.crc32(z.read(names[0])), zlib.crc32(z.read(names[1]))) == (want_ev, want_od)
            if shutil.which('sh'):
                missing = 'zip() { return 1; }; python3() { return 1; }; . "$0"'
                res = subprocess.run(['sh', '-c', missing, sh_helper, Path(arc_rom).resolve(), arts[1],
                                      Path(td, 'arc_none.zip')], capture_output=True)
                assert res.returncode and b'unzip/zip or python3' in res.stderr, res.stderr
                fallback = 'zip() { return 1; }; python3() { "$PY" "$@"; }; . "$0"'
                out_py = Path(td, 'arc_py.zip')
                subprocess.run(['sh', '-c', fallback, sh_helper, Path(arc_rom).resolve(), arts[1], out_py],
                               check=True, env=dict(os.environ, PY=Path(sys.executable).as_posix()), capture_output=True)
                with zipfile.ZipFile(out_py) as z:
                    assert (zlib.crc32(z.read('pp2e-17241.ic32')), zlib.crc32(z.read('pp2e-17240.ic31'))) == (want_ev, want_od)
            print('PASS Arcade per-chip IPS bundles (3/3 logo modes + patch helpers)')
        ps_bin = Path(ROOT, 'ps1', make_puyopuy2e_ps1.ORIG_NAME)
        if ps_bin.exists() and '--no-ps1' not in sys.argv:
            import movie_subs
            patch, = make_ips.build_ps1_bps(ps_bin, td)
            assert Path(patch).name == 'puyopuy2e-ps1.bps'
            assert bps.header(Path(patch).read_bytes())[:3] == (502810560, 502810560, 0x45cdf1fa)
            for i, helper in enumerate(helpers):
                out = Path(td, f'custom name {i}.bin')
                subprocess.run([*helper, ps_bin.resolve(), patch, out], check=True)
                assert out.with_suffix('.cue').read_text().splitlines() == [
                    f'FILE "{out.name}" BINARY', '  TRACK 01 MODE2/2352', '    INDEX 01 00:00:00']
            start = ps1_iso.LICENSE_LBA * ps1_iso.SECTOR_RAW
            end = start + ps1_iso.SECTOR_RAW
            with ps_bin.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as src:
                original = src[start:end]
                us = ps1_iso.encode_form1_sector(original, ps1_iso.US_LICENSE)
                assert us != original
                with tempfile.TemporaryFile() as disc:
                    bps.apply(src, Path(patch).read_bytes(), disc)
                    disc.seek(start)
                    assert disc.read(len(us)) == us
                    disc.seek(movie_subs.FIRST_SECTOR * ps1_iso.SECTOR_RAW + 56)
                    assert disc.read(4) == b'MOV1'
            print('PASS PlayStation BPS round-trip (US license and movie subtitles)')
            bot_patch, = make_ips.build_ps1_bps(ps_bin, td, bot=True)
            assert Path(bot_patch).name == 'puyopuy2e-ps1-bot.bps'
            assert Path(bot_patch).read_bytes() != Path(patch).read_bytes()
            print('PASS PlayStation opt-in bot BPS build (distinct from standard patch)')
        sat_bin = os.path.join(ROOT, 'saturn', make_puyopuy2e_saturn.ORIG_NAME)
        if os.path.exists(sat_bin) and '--no-saturn' not in sys.argv:   # the slow part; skip it when Saturn is untouched
            arts = make_ips.build_saturn_bps(sat_bin, td, [logo.DEFAULT_MODE])   # one mode: 606 MB each
            assert len(arts) == 1 and Path(arts[0]).name == 'puyopuy2e-saturn.bps'
            bot_arts = make_ips.build_saturn_bps(sat_bin, td, [logo.DEFAULT_MODE], bot=True)
            assert len(bot_arts) == 1 and Path(bot_arts[0]).name == 'puyopuy2e-saturn-bot.bps'
            assert Path(arts[0]).read_bytes() != Path(bot_arts[0]).read_bytes()
            print('PASS Saturn Track 1 BPS round-trip (standard + opt-in bot)')


def main():
    test_ips_edge_cases()
    test_bps_edge_cases()
    test_git_changelog()
    test_number_versions()
    test_previous_assets()
    test_publish_mock()
    test_rom_ips()
    print('All IPS tests passed (stdlib-only).')


if __name__ == '__main__':
    main()
