"""Make a clean copy of this project to publish for affiliates.

Copies the tracked files into a new folder, switches the brand to a neutral one, and leaves out the
owner's logo, run outputs and social accounts. It does not create or publish a repository.

Usage: python scripts/affiliate_edition.py ../video-engine-affiliates --name "Your Brand" --accent "#2563eb"
"""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).parent))
import white_label  # noqa: E402

LEAVE_OUT = ('public/brand/', 'docs/progress', 'social.accounts.json')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('folder'); p.add_argument('--name', default='Your Brand'); p.add_argument('--accent', default='#2563eb')
    a = p.parse_args(argv)
    dest = Path(a.folder).resolve()
    if dest.exists() and any(dest.iterdir()):
        raise SystemExit(f'{dest} is not empty. Choose a new folder.')
    files = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True).split('\n')
    owner = json.loads((ROOT / 'brand.config.json').read_text())
    for f in filter(None, files):
        if f.startswith(LEAVE_OUT):
            continue
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, dest / f)
    white_label.activate(white_label.build(a.name, a.accent, cta='Your call to action'), dest)
    words = [w for w in {owner['name'], owner.get('handle', ''), owner.get('url', '')} if w]
    left = []
    for f in sorted(dest.rglob('*')):
        if f.is_file() and f.suffix in {'.md', '.json', '.py', '.mjs', '.ts', '.tsx', '.html', '.yml'}:
            text = f.read_text(encoding='utf-8', errors='ignore')
            if any(re.search(re.escape(w), text, re.I) for w in words):
                left.append(f.relative_to(dest).as_posix())
    print(f'Copied {sum(1 for _ in dest.rglob("*") if _.is_file())} files to {dest}. Brand set to "{a.name}".')
    if left:
        print('These files still mention the owner brand. Edit or remove them before publishing:\n  ' + '\n  '.join(left))
    print('Before publishing: choose a license, and tell affiliates that Remotion is free only for individuals and companies with up to 3 employees.')


if __name__ == '__main__':
    main()
