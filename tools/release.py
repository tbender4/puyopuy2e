#!/usr/bin/env python3
"""tools/release.py - Publish a directory of built IPS/BPS artifacts to GitHub Releases.

Each platform's patches carry its version from tools/versions.py (puyopuy2e-<platform>-vX.Y...).
Only the Python 3 standard library is used. Reads GITHUB_TOKEN from the environment."""
import argparse, hashlib, io, json, os, re, subprocess, sys, urllib.error, urllib.parse, urllib.request, zipfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import make_ips, make_puyopuy2e_md, make_puyopuy2e_saturn, make_puyopuy2e_ps1, romset, versions

API_BASE = 'https://api.github.com'
UPLOAD_BASE = 'https://uploads.github.com'
HTTP_TIMEOUT = 60
PLATFORMS = {'arcade': 'Arcade', 'md': 'Mega Drive', 'saturn': 'Saturn', 'ps1': 'PlayStation'}
PATCH_NAME = re.compile(r'puyopuy2e-(arcade|md|saturn|ps1)(?:-v(\d+)\.(\d+))?([-.].+)')
SUMS = 'SHA256SUMS.txt'


def patch_key(name, data):
    """what makes a patch count as changed: its bytes, or for the arcade zip only its .ips files
    (its README.txt and patcher scripts don't move the arcade version)"""
    if not name.endswith('.zip'):
        return hashlib.sha256(data).hexdigest()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return ' '.join(n + ':' + hashlib.sha256(z.read(n)).hexdigest()
                        for n in sorted(z.namelist()) if n.endswith('.ips'))


def number_versions(dist, prev=None, vers=versions.VERSIONS):
    """Rename dist's patches to puyopuy2e-<platform>-<ver><rest> using `vers` and rewrite SHA256SUMS.txt.
    prev is the previous release's {asset name: bytes}; returns {platform: (ver, changed)}."""
    prev_ver, prev_key = {}, {}
    for name, data in (prev or {}).items():
        m = PATCH_NAME.fullmatch(name)
        if m and m[2]:          # releases before versioned numbering (e.g. RC) count as no release
            prev_ver[m[1]] = f'v{m[2]}.{m[3]}'
            prev_key[m[1], m[4]] = patch_key(name, data)
    dist = Path(dist)
    patches = {}
    for f in sorted(dist.iterdir()):
        if f.is_symlink() or not f.is_file():
            raise SystemExit(f'Unexpected release entry: {f.name}')
        if f.name in (SUMS, make_ips.SPLEEN_FILE, 'patch.ps1', 'patch.sh'):
            continue
        m = PATCH_NAME.fullmatch(f.name)
        if (not m or not f.name.endswith(('.ips', '.bps', '-ips.zip'))
                or (m[1] == 'ps1' and m[4] != '.bps') or f.name.endswith('-bot.bps')):
            raise SystemExit(f'Unexpected release file: {f.name}')
        patches.setdefault(m[1], []).append((f, m[4]))
    versions = {}
    renames = []
    for plat, items in patches.items():
        ver = vers[plat]
        if plat not in prev_ver:
            changed = True
        else:
            changed = any(prev_key.get((plat, rest)) != patch_key(f.name, f.read_bytes()) for f, rest in items)
            if changed and ver == prev_ver[plat]:
                raise SystemExit(f'{plat} patch changed without bumping {ver}')
        for f, rest in items:
            renames.append((f, dist / f'puyopuy2e-{plat}-{ver}{rest}'))
        versions[plat] = (ver, changed)
    for src_f, dst_f in renames:
        if src_f != dst_f:
            src_f.rename(dst_f)
    make_ips.write_checksums(dist, sorted(str(f) for f in dist.iterdir() if f.name != SUMS))
    return versions


def new_files(dist, prev):
    """names of dist's files that the previous release ({name: bytes}) lacks or has with other bytes;
    a patcher script fix is published even when no version moves"""
    return [f.name for f in sorted(Path(dist).iterdir()) if f.name != SUMS and prev.get(f.name) != f.read_bytes()]


def previous_assets(repo, tag, token):
    """{name: bytes} of the files (all but SHA256SUMS.txt) of the newest published release older
    than tag that is complete (has SHA256SUMS.txt, which is uploaded last); {} if none"""
    releases = [r for r in _gh_request('GET', f'{API_BASE}/repos/{repo}/releases?per_page=30', token)
                if not r.get('draft')]      # newest first; a re-run of an older tag skips the newer ones
    start = next((i + 1 for i, r in enumerate(releases) if r.get('tag_name') == tag), 0)
    rel = next((r for r in releases[start:] if any(a['name'] == SUMS for a in r.get('assets', ()))), None)
    out = {}
    for a in (rel or {}).get('assets', ()):
        if a['name'] != SUMS:
            with urllib.request.urlopen(a['browser_download_url'], timeout=HTTP_TIMEOUT) as resp:
                out[a['name']] = resp.read()
    return out


def _git(cwd, *args):
    try:
        r = subprocess.run(['git', '-C', cwd, *args], capture_output=True, text=True, encoding='utf-8', errors='replace')
    except FileNotFoundError:
        return ''
    return r.stdout.strip() if r.returncode == 0 else ''


def git_changelog(cwd=ROOT):
    """Return (prev_tag, [subject, ...]) since the previous git tag."""
    prev_tag = _git(cwd, 'describe', '--tags', '--abbrev=0', 'HEAD^')
    rev_range = f'{prev_tag}..HEAD' if prev_tag else 'HEAD'
    log_args = ['log', '--no-merges', '--format=%s']
    if not prev_tag:
        log_args += ['-n', '1']
    raw = _git(cwd, *log_args, rev_range)
    if not raw:
        raw = _git(cwd, 'log', '-n', '1', '--format=%s', 'HEAD')
    commits = [line for line in raw.splitlines() if line]
    return prev_tag, commits


def release_notes(repo=None, tag=None, prev_tag='', commits=(), updated=()):
    """Format GitHub Release markdown from git commits and base ROM requirements."""
    lines = [f'**Updated:** {", ".join(updated)}', ''] if updated else []
    spleen = f'`{make_ips.SPLEEN_FILE}`'
    if repo and tag:
        spleen = f'[{make_ips.SPLEEN_FILE}](https://github.com/{repo}/releases/download/{tag}/{make_ips.SPLEEN_FILE})'
    if commits:
        lines.append('### Changes')
        for subj in commits:
            lines.append(f'- {subj}')
        if repo and prev_tag and tag:
            lines += ['', f'**Full Changelog:** https://github.com/{repo}/compare/{prev_tag}...{tag}']
        lines.append('')
    lines += [
        '### Base ROMs required',
        '',
        '| Platform | File | Size | CRC32 |',
        '|---|---|---|---|',
        f'| Mega Drive | `{make_puyopuy2e_md.ORIG_NAME}` | {make_puyopuy2e_md.ORIG_SIZE:,} | `{make_puyopuy2e_md.ORIG_CRC:08x}` |',
    ]
    for name, crc in romset.PROGRAM:
        lines.append(f'| Arcade (`puyopuy2.zip`) | `{name}` | 524,288 | `{crc:08x}` |')
    snd_name, snd_crc = romset.SOUND
    lines += [
        f'| Arcade (`puyopuy2.zip`) | `{snd_name}` (unchanged) | 524,288 | `{snd_crc:08x}` |',
        f'| Saturn | `{make_puyopuy2e_saturn.ORIG_NAME}` | {make_puyopuy2e_saturn.ORIG_SIZE:,} '
        f'| `{make_puyopuy2e_saturn.ORIG_CRC:08x}` |',
        f'| PlayStation | `{make_puyopuy2e_ps1.ORIG_NAME}` | {make_puyopuy2e_ps1.ORIG_SIZE:,} '
        f'| `{make_puyopuy2e_ps1.ORIG_CRC:08x}` |',
        '',
        '### Auto-patcher',
        '',
        '#### Windows (PowerShell)',
        '```powershell',
        r'powershell -ExecutionPolicy Bypass -File .\patch.ps1 <base_rom> <patch.ips, arcade-ips.zip or Saturn/PlayStation .bps>',
        '```',
        'Arcade: add `-Mame` for upstream MAME (`epr-*` filenames).',
        '',
        '#### Linux / macOS',
        '```sh',
        './patch.sh <base_rom> <patch.ips, arcade-ips.zip or Saturn/PlayStation .bps>',
        '```',
        'Arcade: add `--mame` for upstream MAME (`epr-*` filenames).',
        '',
        'Saturn: pass Track 1 only. Keep the original Track 2 in the same folder; the patcher writes a new `.cue`.',
        '',
        'PlayStation: pass the Japanese Rev 1 BIN. The patch produces an NTSC-U disc. '
        'Open the new single-track MODE2/2352 cue sheet.',
        '',
        '### Manual patching',
        'Patch for your platform with an IPS/BPS patcher such as [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/).',
        '',
        'Arcade: see `README.txt` inside the zip file for additional steps.',
        '',
        '### License',
        f'Text fonts: Spleen by Frederic Cambus, BSD 2-clause license ({spleen}).',
    ]
    return '\n'.join(lines)


def _gh_request(method, url, token, body=None, content_type='application/json'):
    headers = {
        'Authorization': f'Bearer {token}',
        'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
        'User-Agent': 'puyopuy2e-release',
    }
    if body is not None:
        headers['Content-Type'] = content_type
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        raw = resp.read()
        return json.loads(raw.decode('utf-8')) if raw else None


def _find_release(repo, tag, token):
    tag_q = urllib.parse.quote(tag, safe='')
    try:
        return _gh_request('GET', f'{API_BASE}/repos/{repo}/releases/tags/{tag_q}', token)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        e.close()
    # Draft releases are hidden from /releases/tags/{tag}; check recent releases for a matching draft
    releases = _gh_request('GET', f'{API_BASE}/repos/{repo}/releases?per_page=30', token)
    return next((r for r in releases if r.get('tag_name') == tag), None)


def publish_github_release(repo, tag, files, token, title=None, body='', draft=False, target=None):
    """Create or update a GitHub Release for `tag` and idempotently upload `files`."""
    rel = _find_release(repo, tag, token)
    if rel:
        # A reused tag must not leave a stale patch asset outside SHA256SUMS.
        names = {Path(f).name for f in files}
        for asset in rel.get('assets', ()):
            name = asset['name']
            if PATCH_NAME.fullmatch(name) and name not in names:
                raise SystemExit(f'{tag} already contains {name}. Use a separate release tag.')
    spec = {'tag_name': tag, 'name': title or tag, 'body': body, 'draft': draft}
    if not draft:
        spec['make_latest'] = 'true'
    if target:
        spec['target_commitish'] = target
    if rel is None:
        rel = _gh_request('POST', f'{API_BASE}/repos/{repo}/releases', token, json.dumps(spec).encode('utf-8'))
        print(f'created GitHub release {tag} (id={rel["id"]}, draft={draft})')
    else:
        rel = _gh_request('PATCH', f'{API_BASE}/repos/{repo}/releases/{rel["id"]}', token,
                          json.dumps(spec).encode('utf-8'))
        print(f'updated GitHub release {tag} (id={rel["id"]}, draft={rel.get("draft")})')

    existing = {a['name']: a['id'] for a in rel.get('assets', ())}
    # SHA256SUMS.txt goes first and comes back last: only a complete release has it (see previous_assets)
    if SUMS in existing:
        _gh_request('DELETE', f'{API_BASE}/repos/{repo}/releases/assets/{existing.pop(SUMS)}', token)
    for path in sorted(files, key=lambda f: os.path.basename(f) == SUMS):
        name = os.path.basename(path)
        if name in existing:
            _gh_request('DELETE', f'{API_BASE}/repos/{repo}/releases/assets/{existing[name]}', token)
        data = Path(path).read_bytes()
        ctype = 'application/zip' if name.endswith('.zip') else (
            'text/plain' if name.endswith(('.txt', '.ps1', '.sh')) else 'application/octet-stream'
        )
        url = f'{UPLOAD_BASE}/repos/{repo}/releases/{rel["id"]}/assets?name={urllib.parse.quote(name)}'
        _gh_request('POST', url, token, body=data, content_type=ctype)
        print(f'uploaded {name} ({len(data)} bytes)')
    return rel.get('html_url', '')


def main():
    p = argparse.ArgumentParser(description='Publish built release artifacts to GitHub Releases.')
    p.add_argument('--dir', default=os.path.join(ROOT, 'dist'), help='directory of files to upload (default: dist)')
    p.add_argument('--tag', required=True, help='GitHub Release tag name')
    p.add_argument('--repo', required=True, help='GitHub repository OWNER/REPO')
    p.add_argument('--target', help='branch or commit SHA for GitHub release tag (default: repo default branch)')
    p.add_argument('--draft', action='store_true', help='create GitHub release as draft')
    args = p.parse_args()

    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        raise SystemExit('GITHUB_TOKEN environment variable is required')
    dist = Path(args.dir)
    if not dist.is_dir():
        raise SystemExit(f'artifact directory not found: {dist}')
    if not any(f.is_file() for f in dist.iterdir()):
        raise SystemExit(f'no files to upload in {dist}')

    prev_tag, commits = git_changelog(ROOT)
    try:
        prev = previous_assets(args.repo, args.tag, token)
        versions = number_versions(dist, prev)
        if not new_files(dist, prev):
            print('nothing differs from the previous release: nothing to publish')
            return
        files = sorted(str(f) for f in dist.iterdir() if f.is_file())
        labels = {p: f'{PLATFORMS[p]} {versions[p][0]}' for p in PLATFORMS if p in versions}
        body = release_notes(repo=args.repo, tag=args.tag, prev_tag=prev_tag, commits=commits,
                             updated=[labels[p] for p in labels if versions[p][1]])
        title_prefixes = {'arcade': 'C2', 'md': 'MD', 'saturn': 'SS', 'ps1': 'PS'}
        title = ' | '.join(f'{title_prefixes[p]} {versions[p][0]}' for p in labels)
        url = publish_github_release(
            args.repo, args.tag, files, token,
            title=title, body=body, draft=args.draft, target=args.target,
        )
    except urllib.error.HTTPError as e:
        raise SystemExit(f'GitHub API error {e.code}: {e.read().decode("utf-8", "replace")}')
    except (urllib.error.URLError, TimeoutError) as e:
        raise SystemExit(f'GitHub request failed: {e}')
    print('release URL:', url)
    if os.environ.get('GITHUB_OUTPUT'):     # step outputs for later workflow steps
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
            f.write(f'url={url}\ntitle={title}\n')


if __name__ == '__main__':
    main()
