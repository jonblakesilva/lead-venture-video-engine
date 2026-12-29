"""The one place that answers: what are the three values that connect this computer to your social planner.

The three values are the key (HIGHLEVEL_TOKEN), the Location ID (HIGHLEVEL_LOCATION_ID) and who posts
go out as (HIGHLEVEL_USER_ID). Environment variables win. Otherwise the saved connection is used.

Where a saved connection lives, always outside this project folder:
  - the key: your system keychain when the optional `keyring` package is installed and works,
    otherwise a private file (see below), readable only by you where the system supports it
  - the Location ID and user ID (not secret): the same private file
  - the file: Windows %APPDATA%, macOS ~/Library/Application Support, Linux $XDG_CONFIG_HOME or ~/.config,
    then lead-venture-video-engine/connection.json. Set LVVE_CONFIG_DIR to use another folder.
    Set LVVE_NO_KEYRING=1 to keep the key in the file even when a keychain is there.

The key is never printed, logged or written inside the project folder.

Usage:
  python scripts/connection.py status   which values are set, and where each one comes from
  python scripts/connection.py set      type the key (hidden) and the Location ID
  python scripts/connection.py forget   remove the saved connection
"""
import argparse, json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = 'lead-venture-video-engine'
NAMES = {'token': 'HIGHLEVEL_TOKEN', 'location': 'HIGHLEVEL_LOCATION_ID', 'user': 'HIGHLEVEL_USER_ID'}
KEYCHAIN_ITEM = 'planner-key'
WHERE = {'environment': 'your environment', 'keychain': 'your system keychain', 'file': 'a private file on this computer'}


def config_dir():
    """The folder the saved connection lives in. Never inside this project."""
    override = os.environ.get('LVVE_CONFIG_DIR', '').strip()
    if override:
        return Path(override).expanduser()
    if sys.platform == 'win32':
        base = os.environ.get('APPDATA') or str(Path.home() / 'AppData' / 'Roaming')
    elif sys.platform == 'darwin':
        base = str(Path.home() / 'Library' / 'Application Support')
    else:
        base = os.environ.get('XDG_CONFIG_HOME', '').strip() or str(Path.home() / '.config')
    return Path(base) / APP


def config_file():
    return config_dir() / 'connection.json'


def masked(token):
    """Only the last 4 characters, and nothing at all for a value too short to hide."""
    token = str(token or '')
    return token[-4:] if len(token) >= 8 else ''


def _keyring():
    """The keyring module when it is installed and has a real keychain behind it, else None."""
    if os.environ.get('LVVE_NO_KEYRING', '').strip():
        return None
    try:
        import keyring
        keyring.get_password(APP, KEYCHAIN_ITEM)  # a keyring with no backend fails here
        return keyring
    except Exception:
        return None


def _read():
    try:
        saved = json.loads(config_file().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in saved.items() if isinstance(v, str)} if isinstance(saved, dict) else {}


def _write(data):
    folder = config_dir().resolve()
    if folder == ROOT or ROOT in folder.parents:
        raise RuntimeError('The connection is never saved inside the project folder. Point LVVE_CONFIG_DIR somewhere else.')
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(folder, 0o700)
    except OSError:
        pass
    target = folder / 'connection.json'
    tmp = folder / 'connection.json.tmp'
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # private from the first byte
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, target)


def load(environ=None):
    """{'token', 'location', 'user', 'source': {each: 'environment' | 'keychain' | 'file' | None}, 'name', 'user_name'}."""
    environ = os.environ if environ is None else environ
    saved = _read()
    out = {'source': {}, 'name': saved.get('name', ''), 'user_name': saved.get('user_name', '')}
    for key, name in NAMES.items():
        value = str(environ.get(name, '') or '').strip()
        source = 'environment' if value else None
        if not value and key != 'token' and saved.get(key, '').strip():
            value, source = saved[key].strip(), 'file'
        if not value and key == 'token':
            if saved.get('token_in') == 'keychain':
                ring = _keyring()
                try:
                    value = (ring.get_password(APP, KEYCHAIN_ITEM) or '').strip() if ring else ''
                except Exception:
                    value = ''
                source = 'keychain' if value else None
            elif saved.get('token', '').strip():
                value, source = saved['token'].strip(), 'file'
        out[key], out['source'][key] = value, source
    return out


def save(token=None, location=None, user=None, name=None, user_name=None):
    """Save what is given and keep the rest. None keeps a value, '' clears it. Returns where the key is kept."""
    data = _read()
    if token is not None:
        token = str(token).strip()
        ring = _keyring()
        kept = False
        if ring and token:
            try:
                ring.set_password(APP, KEYCHAIN_ITEM, token)
                kept = True
            except Exception:
                kept = False
        if kept:
            data.pop('token', None)
            data['token_in'] = 'keychain'
        else:
            if data.get('token_in') == 'keychain' and ring:
                try:
                    ring.delete_password(APP, KEYCHAIN_ITEM)
                except Exception:
                    pass
            data['token'], data['token_in'] = token, 'file'
            if not token:
                data.pop('token'), data.pop('token_in')
    for key, value in (('location', location), ('user', user), ('name', name), ('user_name', user_name)):
        if value is not None:
            data[key] = str(value).strip()
            if not data[key]:
                data.pop(key)
    _write(data)
    return data.get('token_in')


def forget():
    """Remove the saved connection: the key from the keychain and the private file. Environment values are not touched."""
    ring = _keyring()
    if ring:
        try:
            ring.delete_password(APP, KEYCHAIN_ITEM)
        except Exception:
            pass
    for f in (config_file(), config_dir() / 'connection.json.tmp'):
        f.unlink(missing_ok=True)
    try:
        config_dir().rmdir()  # only when nothing else is in it
    except OSError:
        pass


def env_for_subprocess(base_env=None):
    """A copy of the environment with the three names filled in from the saved connection where they are not already set."""
    env = dict(os.environ if base_env is None else base_env)
    found = load(env)
    for key, name in NAMES.items():
        if not str(env.get(name, '') or '').strip() and found[key]:
            env[name] = found[key]
    return env


def status_lines(environ=None):
    found = load(environ)
    labels = {'token': 'Key', 'location': 'Location ID', 'user': 'Posts go out as (user ID)'}
    lines = []
    for key, name in NAMES.items():
        if not found[key]:
            lines.append(f'{labels[key]}: not set  ({name})')
        elif key == 'token':
            end = masked(found[key])
            lines.append(f'{labels[key]}: set' + (f', ending {end}' if end else '') + f', from {WHERE[found["source"][key]]}  ({name})')
        else:
            lines.append(f'{labels[key]}: {found[key]}, from {WHERE[found["source"][key]]}  ({name})')
    if found['name']:
        lines.append(f'Location name: {found["name"]}')
    lines.append(f'Saved connection file: {config_file()}')
    return lines


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('cmd', choices=('status', 'set', 'forget'))
    a = p.parse_args(argv)
    if a.cmd == 'status':
        print('\n'.join(status_lines()))
    elif a.cmd == 'forget':
        forget()
        print('The saved connection was removed from this computer. Values set in your environment are not changed.')
    else:
        import getpass
        token = getpass.getpass('Private Integration key (hidden as you type): ').strip()
        location = input('Location ID (the part after /location/ in the address): ').strip()
        user = input('User ID that posts go out as (leave empty to choose it in the app): ').strip()
        if not token or not location:
            raise SystemExit('Nothing was saved. The key and the Location ID are both needed.')
        kept = save(token=token, location=location, user=user, name='', user_name='')
        print(f'Saved. The key is kept in {WHERE[kept]}. It was not checked: open the app, or run python scripts/social_drafts.py accounts, to see that it works.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
