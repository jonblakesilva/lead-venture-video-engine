"""Template importer: validate a template folder and install it without running any of its code.

A template is a folder with manifest.json. Remotion templates point at a scene in src/catalog.json
and supply default data. HyperFrames templates ship HTML files, each listed with a SHA-256 hash.
The importer refuses templates with no license, no review, changed files, paths that leave the
folder, or HTML that loads scripts from the network.

Usage: python scripts/import_template.py path/to/template [--dest templates/installed] [--check]
"""
import argparse, hashlib, json, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNLICENSED = ('', 'unknown', 'not yet selected', 'review required', 'all rights reserved')
ALLOWED_SUFFIXES = {'.html', '.css', '.json', '.svg', '.png', '.jpg', '.jpeg', '.webp', '.woff2', '.md', '.txt'}
REMOTE_SCRIPT = re.compile(r'<script[^>]+src\s*=\s*["\']?\s*(https?:)?//', re.I)


def catalog_ids():
    return {s['id'] for s in json.loads((ROOT / 'src' / 'catalog.json').read_text())}


def validate(folder):
    """Return (manifest, errors) for a template folder."""
    folder = Path(folder).resolve()
    errors = []
    try:
        m = json.loads((folder / 'manifest.json').read_text())
    except (OSError, ValueError) as e:
        return None, [f'manifest.json unreadable: {e}']
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,48}', str(m.get('id', ''))):
        errors.append('id must be lowercase letters, digits and hyphens')
    for key in ('name', 'source'):
        if not str(m.get(key, '')).strip():
            errors.append(f'{key} is required')
    if str(m.get('license', '')).strip().lower() in UNLICENSED:
        errors.append('license must name a real license')
    if m.get('reviewed') is not True:
        errors.append('reviewed must be true after a person has read the template')
    renderer = m.get('renderer')
    if renderer == 'remotion':
        scene = str(m.get('composition', '')).removeprefix('Scene-')
        if scene not in catalog_ids():
            errors.append(f'composition "{m.get("composition")}" is not a catalog scene')
        if not isinstance(m.get('defaults', {}), dict):
            errors.append('defaults must be an object of scene data')
        if m.get('files'):
            errors.append('remotion templates carry data only; remove files')
    elif renderer == 'hyperframes':
        files = m.get('files') or []
        if not files:
            errors.append('hyperframes templates must list files')
        if not any(str(f.get('path')) == m.get('entry') for f in files):
            errors.append('entry must be one of the listed files')
        for f in files:
            rel = str(f.get('path', ''))
            path = (folder / rel).resolve()
            if not rel or not path.is_relative_to(folder) or not path.is_file():
                errors.append(f'file missing or outside the template: {rel}')
                continue
            if path.suffix.lower() not in ALLOWED_SUFFIXES:
                errors.append(f'file type not allowed: {rel}')
                continue
            if hashlib.sha256(path.read_bytes()).hexdigest() != str(f.get('sha256', '')).lower():
                errors.append(f'hash mismatch: {rel}')
            if path.suffix.lower() == '.html' and REMOTE_SCRIPT.search(path.read_text(errors='replace')):
                errors.append(f'{rel} loads a script from the network')
    else:
        errors.append('renderer must be remotion or hyperframes')
    return m, errors


def install(folder, dest):
    m, errors = validate(folder)
    if errors:
        return m, errors
    folder, dest = Path(folder).resolve(), Path(dest)
    target = dest / m['id']
    if target.exists():
        return m, [f'{target} already exists; remove it first']
    target.mkdir(parents=True)
    shutil.copyfile(folder / 'manifest.json', target / 'manifest.json')
    for f in m.get('files') or []:
        out = target / f['path']
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(folder / f['path'], out)
    registry_path = dest / 'registry.json'
    registry = json.loads(registry_path.read_text()) if registry_path.exists() else []
    registry = [r for r in registry if r['id'] != m['id']] + [{k: m.get(k) for k in ('id', 'name', 'renderer', 'composition', 'entry', 'license', 'source')}]
    registry_path.write_text(json.dumps(sorted(registry, key=lambda r: r['id']), indent=2))
    return m, []


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('template'); p.add_argument('--dest', default=str(ROOT / 'templates' / 'installed'))
    p.add_argument('--check', action='store_true', help='Validate only')
    a = p.parse_args(argv)
    m, errors = validate(a.template) if a.check else install(a.template, a.dest)
    if errors:
        print('\n'.join(errors))
        raise SystemExit(1)
    print(f'{m["id"]}: ' + ('valid' if a.check else f'installed to {a.dest}') + '. No template code was executed.')


if __name__ == '__main__':
    main()
