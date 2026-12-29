"""Save approved posts as drafts in HighLevel's Social Planner. It never publishes or schedules.

Reads content.json from multiply_content.py export. Without --send it only shows what would be
saved. Drafts already sent are remembered next to content.json, so running it twice is safe.

Set HIGHLEVEL_TOKEN (a private integration token with socialplanner account and post scopes, plus
medias.write for file uploads), HIGHLEVEL_LOCATION_ID and HIGHLEVEL_USER_ID in your environment.
Do not put them in a file in this repository.

A post may carry "media_url" (public https link) or "media" (local file, up to 25 MB).

Usage:
  python scripts/social_drafts.py accounts
  python scripts/social_drafts.py draft out/content/content.json --account linkedin=ACCOUNT_ID [--send]
"""
import argparse, hashlib, json, mimetypes, os, urllib.error, urllib.request, uuid
from pathlib import Path

BASE = 'https://services.leadconnectorhq.com'
VERSION = '2021-07-28'
MAX_UPLOAD = 25 * 1024 * 1024
VIDEO_ONLY_REEL = {'tiktok', 'youtube'}


def env(name):
    value = os.environ.get(name, '').strip()
    if not value:
        raise SystemExit(f'Set {name} in your environment first')
    return value


def call(method, path, body=None, content_type='application/json', base=BASE):
    req = urllib.request.Request(base + path, data=body, method=method, headers={
        'Authorization': 'Bearer ' + env('HIGHLEVEL_TOKEN'), 'Version': VERSION, 'Accept': 'application/json', 'Content-Type': content_type, 'User-Agent': 'lead-venture-video-engine'})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        raise SystemExit(f'HighLevel refused the request ({e.code}): {e.read().decode(errors="replace")[:300]}')
    except urllib.error.URLError as e:
        raise SystemExit(f'Could not reach HighLevel: {e.reason}')


def upload(path, base=BASE):
    path = Path(path)
    if not path.is_file():
        raise SystemExit(f'Media file not found: {path}')
    if path.stat().st_size > MAX_UPLOAD:
        raise SystemExit(f'{path.name} is over the 25 MB upload limit. Host it and use media_url, or attach it in the planner.')
    mark = uuid.uuid4().hex
    kind = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    name = path.name.replace('"', '')
    body = (f'--{mark}\r\nContent-Disposition: form-data; name="name"\r\n\r\n{name}\r\n--{mark}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: {kind}\r\n\r\n').encode() + path.read_bytes() + f'\r\n--{mark}--\r\n'.encode()
    url = call('POST', '/medias/upload-file', body, f'multipart/form-data; boundary={mark}', base).get('url')
    if not url:
        raise SystemExit('The upload did not return a file link, so no draft was saved')
    return url


def build(content, accounts, user):
    """Return (payloads, skipped). Every payload is a draft."""
    if content.get('approved') is not True:
        raise SystemExit('The content plan is not approved')
    out, skipped = [], []
    for i, post in enumerate(content.get('posts', []), 1):
        platform, text = str(post.get('platform', '')).lower(), str(post.get('text', '')).strip()
        if not text:
            continue
        if platform not in accounts:
            skipped.append(f'post {i}: no --account given for {platform or "unnamed platform"}')
            continue
        source = post.get('media_url') or post.get('media') or ''
        if post.get('media_url') and not str(source).startswith('https://'):
            raise SystemExit(f'post {i}: media_url must be an https link')
        kind = mimetypes.guess_type(str(source).split('?')[0])[0] or ''
        payload = {'accountIds': [accounts[platform]], 'summary': text, 'status': 'draft', 'userId': user,
                   'type': 'reel' if kind.startswith('video/') and (platform in VIDEO_ONLY_REEL or post.get('reel') is True) else 'post'}
        out.append({'post': i, 'platform': platform, 'payload': payload, 'media': str(source), 'media_type': kind, 'hosted': bool(post.get('media_url')),
                    'key': hashlib.sha256(json.dumps([payload, str(source)], sort_keys=True).encode()).hexdigest()[:16]})
    return out, skipped


def send(items, location, ledger, base=BASE):
    ledger = Path(ledger)
    done = json.loads(ledger.read_text()) if ledger.exists() else {}
    saved = 0
    for it in items:
        if it['key'] in done:
            print(f'post {it["post"]} ({it["platform"]}): already saved, skipped')
            continue
        payload = dict(it['payload'])
        if it['media']:
            payload['media'] = [{'url': it['media'] if it['hosted'] else upload(it['media'], base), 'type': it['media_type']}]
        r = call('POST', f'/social-media-posting/{location}/posts', json.dumps(payload).encode(), base=base)
        post = (r.get('results') or {}).get('post') or r.get('post') or {}
        done[it['key']] = {'platform': it['platform'], 'id': post.get('_id') or post.get('id')}
        ledger.write_text(json.dumps(done, indent=2))  # after every post, so a crash never causes a duplicate
        saved += 1
        print(f'post {it["post"]} ({it["platform"]}): draft saved')
    return saved


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('accounts')
    d = sub.add_parser('draft'); d.add_argument('content'); d.add_argument('--account', action='append', default=[], metavar='PLATFORM=ID'); d.add_argument('--send', action='store_true')
    a = p.parse_args(argv)
    if a.cmd == 'accounts':
        r = call('GET', f'/social-media-posting/{env("HIGHLEVEL_LOCATION_ID")}/accounts')
        for x in (r.get('results') or r).get('accounts', []):
            print(f'{x.get("platform")}\t{x.get("name")}\t{x.get("id")}')
        return
    if any('=' not in x for x in a.account):
        raise SystemExit('Accounts look like linkedin=ACCOUNT_ID')
    accounts = {k.lower(): v for k, v in (x.split('=', 1) for x in a.account)}
    items, skipped = build(json.loads(Path(a.content).read_text(encoding='utf-8')), accounts, env('HIGHLEVEL_USER_ID') if a.send else 'preview')
    print('\n'.join(skipped))
    if not a.send:
        for it in items:
            print(f'--- post {it["post"]} to {it["platform"]} as a draft' + (f' with {it["media"]}' if it['media'] else '') + f'\n{it["payload"]["summary"]}\n')
        print(f'{len(items)} draft(s) ready. Nothing was sent. Add --send to save them.')
        return
    print(f'{send(items, env("HIGHLEVEL_LOCATION_ID"), Path(a.content).with_name("social-drafts.json"))} draft(s) saved. Review and publish them in the Social Planner.')


if __name__ == '__main__':
    main()
