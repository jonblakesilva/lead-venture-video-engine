"""Setup check: one command that says what is ready on this computer and exactly how to fix what is not.

Usage:
  python scripts/doctor.py          check everything
  python scripts/doctor.py --json   the same, as data

It shows nothing private. For the three sending settings it only reports whether each one is set and
where it comes from (your environment, your system keychain, or the private connection file).
"""
import argparse, importlib.util, json, os, re, shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import connection, white_label  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ('HIGHLEVEL_TOKEN', 'HIGHLEVEL_LOCATION_ID', 'HIGHLEVEL_USER_ID')


def version(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        m = re.search(r'(\d+)\.(\d+)', out.stdout + out.stderr)
        return (int(m.group(1)), int(m.group(2))) if m else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def browser():
    names = ('google-chrome', 'chromium', 'chromium-browser', 'chrome')
    paths = ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    return os.environ.get('REMOTION_BROWSER_EXECUTABLE') or next((shutil.which(n) for n in names if shutil.which(n)), None) or next((p for p in paths if Path(p).exists()), None)


def memory_gb():
    try:
        return int(re.search(r'MemTotal:\s+(\d+)', Path('/proc/meminfo').read_text()).group(1)) / 1e6
    except (OSError, AttributeError):
        try:
            return int(subprocess.run(['sysctl', '-n', 'hw.memsize'], capture_output=True, text=True).stdout) / 1e9
        except (OSError, ValueError):
            return None


def checks(root=ROOT, environ=os.environ):
    out = []
    add = lambda group, name, ok, fix='', need=True, note='': out.append({'group': group, 'name': name, 'ok': bool(ok), 'needed': need, 'fix': '' if ok else fix, 'note': note if ok else ''})
    node, ff = version(['node', '--version']), version(['ffmpeg', '-version'])
    add('Make videos', 'Python 3.11 or later', sys.version_info >= (3, 11), 'Install Python 3.11 or later from python.org')
    add('Make videos', 'Node.js 22 or later', node and node[0] >= 22, 'Install Node.js 22 from nodejs.org')
    add('Make videos', 'FFmpeg', ff, 'Install FFmpeg (Mac: brew install ffmpeg. Windows: winget install ffmpeg)')
    add('Make videos', 'Video parts installed', (root / 'node_modules' / 'remotion').exists(), 'Run: npm install')
    add('Make videos', 'Speech to text', importlib.util.find_spec('faster_whisper'), 'Run: pip install -r requirements.txt')
    add('Make videos', 'Images', importlib.util.find_spec('PIL'), 'Run: pip install -r requirements.txt')
    add('Make videos', 'Chrome', browser(), 'Install Google Chrome, or run: npx remotion browser ensure', need=False)
    gb = memory_gb()
    add('Make videos', f'Memory ({gb:.0f} GB)' if gb else 'Memory', not gb or gb >= 8, 'Under 8 GB: long videos may stop partway. Close other apps first, or use --skip long.', need=False)
    add('Faces and photos', 'Face tracking', importlib.util.find_spec('cv2'), 'Run: pip install -r requirements-media.txt', need=False)
    add('Faces and photos', 'Background removal', importlib.util.find_spec('rembg'), 'Run: pip install -r requirements-media.txt', need=False)
    brand = {}
    try:
        brand = json.loads((root / 'brand.config.json').read_text())
    except (OSError, ValueError):
        pass
    add('Your brand', 'Brand file', brand.get('name'), 'Run: python scripts/white_label.py --name "Your Business" --accent "#F97316" --activate')
    add('Your brand', 'Logo', brand.get('logo') and (root / 'public' / str(brand.get('logo', '')).lstrip('/')).is_file(), 'Put your logo in public/brand/ and set "logo" in brand.config.json', need=False)
    add('Your brand', 'Handle for the follow button', brand.get('handle'), 'Set "handle" in brand.config.json, like "@yourname"', need=False)
    mine, first = white_label.active_id(root), white_label.owner(root)
    found = connection.load(environ, mine, first)  # the environment first, then the active brand's connection saved by the app. The key itself is never reported.
    for key, name in connection.NAMES.items():
        add('Send to your social planner', f'{name} is set', found[key], 'Open the app and use "Connect", or see docs/CONNECT.md', need=False,
            note='from ' + connection.WHERE[found['source'][key]] if found[key] else '')
    accounts = white_label.accounts(mine, root=root)  # the active brand's own accounts
    add('Send to your social planner', 'Accounts chosen', accounts, 'Open the app and use "Where posts go", or run: python scripts/social_drafts.py accounts', need=False)
    add('Extras', 'Asset library', (root / 'public' / 'library' / 'library.json').is_file(), 'Copy examples/library.sources.json to library.sources.json, edit it, then run: python scripts/assets.py sync library.sources.json', need=False)
    tube = connection.youtube_key(environ)
    add('Extras', 'YouTube numbers without an export file', tube['key'], 'Optional. Paste a YouTube Data API key in the app under "What is working", or run: python scripts/connection.py youtube (docs/CONNECT.md)', need=False,
        note='key from ' + connection.WHERE[tube['source']] if tube['key'] else '')
    add('Extras', 'Results recorded', (root / 'learn' / 'posts.jsonl').is_file(), 'Nothing to do yet. This fills in after your first posts go out.', need=False)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--json', action='store_true')
    a = p.parse_args(argv)
    rows = checks()
    if a.json:
        print(json.dumps(rows, indent=1))
    else:
        group = None
        for r in rows:
            if r['group'] != group:
                group = r['group']
                print(f'\n{group}')
            print(f'  {"OK  " if r["ok"] else ("FIX " if r["needed"] else "--  ")} {r["name"]}' + (f' ({r["note"]})' if r['note'] else '') + ('' if r['ok'] else f'\n       {r["fix"]}'))
        blocked = [r for r in rows if r['needed'] and not r['ok']]
        can_send = all(r['ok'] for r in rows if r['group'] == 'Send to your social planner')
        print('\n' + (f'{len(blocked)} thing(s) to fix before you can make videos.' if blocked else 'Ready to make videos. Start with: python scripts/app.py --open'))
        if not blocked:
            print('Sending is set up.' if can_send else 'Sending is not set up yet. You can still make and review everything.')
    return 1 if any(r['needed'] and not r['ok'] for r in rows) else 0


if __name__ == '__main__':
    raise SystemExit(main())
