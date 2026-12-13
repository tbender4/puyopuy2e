#!/usr/bin/env python3
"""Stdlib-only tests for tools/discord_notify.py (no network: urlopen is faked)."""
import io, json, os, sys, urllib.error, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import discord_notify


def test_discord_notify():
    env = {'GITHUB_SERVER_URL': 'https://github.com', 'GITHUB_REPOSITORY': 'me/puyopuy2e', 'GITHUB_RUN_ID': '7',
           'TOPLINE': 'Fix logo\n\nbody', 'DISCORD_WEBHOOK_URL': 'https://discord/api/webhooks/1/t'}
    run = 'https://github.com/me/puyopuy2e/actions/runs/7'
    e = discord_notify.embed('failure', 'build failure', '', env)
    assert e == {'title': 'puyopuy2e: build failure', 'url': run, 'color': 0xE74C3C,
                 'description': f'Fix logo\n[Run log]({run})'}, e
    e = discord_notify.embed('success', 'published X', 'https://rel', dict(env, TOPLINE=''))
    assert (e['url'], e['color'], e['description'].split('\n')[0]) == ('https://rel', 0x2ECC71, 'Manual run'), e
    assert discord_notify.embed('cancelled', 't', '', env)['color'] == 0x95A5A6
    for region in ('us', 'jp'):
        e = discord_notify.embed('success', 'build success', '', dict(env, PS1_REGION=region))
        assert e['description'] == f'Fix logo\nPlayStation output: {region.upper()}\n[Run log]({run})'
    sent = []
    def fake_urlopen(req, timeout=None):
        sent.append(req)
        if 'bad' in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 400, 'Bad Request', {}, io.BytesIO(b'{"embeds": ["0"]}'))
    orig_env, orig_argv, orig_open = dict(os.environ), sys.argv, urllib.request.urlopen
    urllib.request.urlopen = fake_urlopen
    try:
        os.environ.update(env)
        sys.argv = ['discord_notify.py', 'start', 'build started']
        discord_notify.main()
        req = sent.pop()
        assert req.full_url == env['DISCORD_WEBHOOK_URL'] + '?wait=true', req.full_url
        assert req.get_header('User-agent') == 'DiscordBot (https://github.com/me/puyopuy2e, 1)'
        assert json.loads(req.data)['embeds'][0]['title'] == 'puyopuy2e: build started'
        os.environ['DISCORD_WEBHOOK_URL'] += '?thread_id=5&bad=1'
        try:
            discord_notify.main()
            raise AssertionError('HTTP 400 not reported')
        except SystemExit as x:
            assert str(x) == 'Discord HTTP 400: {"embeds": ["0"]}', x
        assert sent.pop().full_url.endswith('?thread_id=5&bad=1&wait=true')
        os.environ['DISCORD_WEBHOOK_URL'] = ''
        discord_notify.main()                   # no webhook: silent no-op
        assert not sent
    finally:
        os.environ.clear(); os.environ.update(orig_env)
        sys.argv, urllib.request.urlopen = orig_argv, orig_open
    print('PASS Discord notification')


if __name__ == '__main__':
    test_discord_notify()
