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

More than one brand (clients): each brand has its own saved connection, because each client is its own
sub-account with its own key and Location ID. Add --brand ID to any command below. Without it the active
brand is meant. Values set in the environment still win, and they apply to every brand.

The same file also keeps the optional YouTube key used to read your public video numbers
(scripts/results_youtube.py; YOUTUBE_API_KEY in the environment wins) and each brand's channel.

Usage:
  python scripts/connection.py status [--brand ID]   which values are set, and where each one comes from
  python scripts/connection.py set [--brand ID]      type the key (hidden) and the Location ID
  python scripts/connection.py forget [--brand ID]   remove that brand's saved connection
  python scripts/connection.py youtube               type the YouTube key (hidden)
"""
import argparse, json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = 'lead-venture-video-engine'
NAMES = {'token': 'HIGHLEVEL_TOKEN', 'location': 'HIGHLEVEL_LOCATION_ID', 'user': 'HIGHLEVEL_USER_ID'}
KEYCHAIN_ITEM = 'planner-key'
YOUTUBE_ENV, YOUTUBE_ITEM = 'YOUTUBE_API_KEY', 'youtube-key'
OWN = ('token', 'token_in', 'location', 'user', 'name', 'user_name')  # what one brand's saved connection holds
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
    if not isinstance(saved, dict):
        return {}
    strings = lambda d: {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, str)}
    out = strings(saved)
    if isinstance(saved.get('brands'), dict):  # one saved connection per brand, each the same shape as the top level
        out['brands'] = {b: strings(v) for b, v in saved['brands'].items() if isinstance(b, str) and isinstance(v, dict)}
    if isinstance(saved.get('youtube_channels'), dict):
        out['youtube_channels'] = strings(saved['youtube_channels'])
    return out


def _who(brand, owner):
    """(brand, owner) with the gaps filled in: the active brand, and the brand that owns a connection saved without one."""
    if brand is None or owner is None:
        try:
            import white_label
            brand = white_label.active_id() if brand is None else brand
            owner = white_label.owner() if owner is None else owner
        except Exception:
            brand, owner = brand or '', owner if owner is not None else (brand or '')
    return brand, owner


def _slot(data, brand, owner, make=False):
    """(where this brand's saved connection is kept inside the file, its keychain item). A connection saved before
    brands were kept apart sits at the top level and belongs to `owner` alone."""
    brands = data.get('brands') or {}
    if brand in brands:
        return brands[brand], f'{KEYCHAIN_ITEM}:{brand}'
    if brand == owner:
        return data, KEYCHAIN_ITEM
    if make:
        return data.setdefault('brands', {}).setdefault(brand, {}), f'{KEYCHAIN_ITEM}:{brand}'
    return {}, f'{KEYCHAIN_ITEM}:{brand}'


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


def load(environ=None, brand=None, owner=None):
    """{'token', 'location', 'user', 'source': {each: 'environment' | 'keychain' | 'file' | None}, 'name', 'user_name', 'brand'}.

    brand: whose connection (default: the active brand). Only that brand's saved connection is ever read, never
    another brand's. 'brand' in the answer is the brand whose saved connection supplied a value, '' when none did."""
    environ = os.environ if environ is None else environ
    brand, owner = _who(brand, owner)
    saved, item = _slot(_read(), brand, owner)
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
                    value = (ring.get_password(APP, item) or '').strip() if ring else ''
                except Exception:
                    value = ''
                source = 'keychain' if value else None
            elif saved.get('token', '').strip():
                value, source = saved['token'].strip(), 'file'
        out[key], out['source'][key] = value, source
    out['brand'] = brand if any(v in ('keychain', 'file') for v in out['source'].values()) else ''
    return out


def save(token=None, location=None, user=None, name=None, user_name=None, brand=None, owner=None):
    """Save what is given and keep the rest. None keeps a value, '' clears it. Returns where the key is kept.

    brand: whose connection this is (default: the active brand). Other brands' connections are not touched."""
    whole = _read()
    brand, owner = _who(brand, owner)
    data, item = _slot(whole, brand, owner, make=True)
    if token is not None:
        token = str(token).strip()
        ring = _keyring()
        kept = False
        if ring and token:
            try:
                ring.set_password(APP, item, token)
                kept = True
            except Exception:
                kept = False
        if kept:
            data.pop('token', None)
            data['token_in'] = 'keychain'
        else:
            if data.get('token_in') == 'keychain' and ring:
                try:
                    ring.delete_password(APP, item)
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
    _write(whole)
    return data.get('token_in')


def forget(brand=None, owner=None):
    """Remove one brand's saved connection (default: the active brand): its key from the keychain and its part of the
    private file. Other brands and environment values are not touched. The file goes when nothing is left in it."""
    whole = _read()
    brand, owner = _who(brand, owner)
    data, item = _slot(whole, brand, owner)
    ring = _keyring()
    if ring:
        try:
            ring.delete_password(APP, item)
        except Exception:
            pass
    for key in OWN:
        data.pop(key, None)
    whole['brands'] = {b: v for b, v in (whole.get('brands') or {}).items() if v}
    if not whole['brands']:
        whole.pop('brands')
    (config_dir() / 'connection.json.tmp').unlink(missing_ok=True)
    if whole:
        _write(whole)
        return
    config_file().unlink(missing_ok=True)
    try:
        config_dir().rmdir()  # only when nothing else is in it
    except OSError:
        pass


def env_for_subprocess(base_env=None, brand=None, owner=None):
    """A copy of the environment with the three names filled in from this brand's saved connection where they are not
    already set. When a saved value is handed over, LVVE_CONNECTION_BRAND says whose it is, so the sender can refuse a mix-up."""
    env = dict(os.environ if base_env is None else base_env)
    found = load(env, brand, owner)
    env.pop('LVVE_CONNECTION_BRAND', None)
    for key, name in NAMES.items():
        if not str(env.get(name, '') or '').strip() and found[key]:
            env[name] = found[key]
            env['LVVE_CONNECTION_BRAND'] = found['brand']
    return env


# ---- the optional YouTube key (public numbers only) and each brand's channel

def youtube_key(environ=None):
    """{'key', 'source': 'environment' | 'keychain' | 'file' | None}. YOUTUBE_API_KEY in the environment wins."""
    environ = os.environ if environ is None else environ
    value = str(environ.get(YOUTUBE_ENV, '') or '').strip()
    if value:
        return {'key': value, 'source': 'environment'}
    saved = _read()
    if saved.get('youtube_key_in') == 'keychain':
        ring = _keyring()
        try:
            value = (ring.get_password(APP, YOUTUBE_ITEM) or '').strip() if ring else ''
        except Exception:
            value = ''
        return {'key': value, 'source': 'keychain' if value else None}
    value = saved.get('youtube_key', '').strip()
    return {'key': value, 'source': 'file' if value else None}


def save_youtube_key(key):
    """Keep the YouTube key the same way as the planner key: the keychain when there is one, else the private file. '' removes it."""
    data, key, ring, kept = _read(), str(key or '').strip(), _keyring(), False
    if ring and key:
        try:
            ring.set_password(APP, YOUTUBE_ITEM, key)
            kept = True
        except Exception:
            kept = False
    if ring and not kept:
        try:
            ring.delete_password(APP, YOUTUBE_ITEM)
        except Exception:
            pass
    data.pop('youtube_key', None), data.pop('youtube_key_in', None)
    if kept:
        data['youtube_key_in'] = 'keychain'
    elif key:
        data['youtube_key'], data['youtube_key_in'] = key, 'file'
    if data or config_file().exists():
        _write(data)
    return data.get('youtube_key_in')


def youtube_channel(brand=None):
    """The channel saved for a brand (a handle like @name, or a channel id), or ''."""
    return (_read().get('youtube_channels') or {}).get(_who(brand, '')[0], '')


def save_youtube_channel(channel, brand=None):
    data = _read()
    channels = data.setdefault('youtube_channels', {})
    channels[_who(brand, '')[0]] = str(channel or '').strip()
    data['youtube_channels'] = {b: c for b, c in channels.items() if c}
    if not data['youtube_channels']:
        data.pop('youtube_channels')
    _write(data)


def status_lines(environ=None, brand=None):
    found = load(environ, brand)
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
    tube = youtube_key(environ)
    lines.append('YouTube key (optional): ' + (f'set, from {WHERE[tube["source"]]}' if tube['key'] else 'not set') + f'  ({YOUTUBE_ENV})')
    lines.append(f'Saved connection file: {config_file()}')
    return lines


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('cmd', choices=('status', 'set', 'forget', 'youtube'))
    p.add_argument('--brand', help='Which brand the connection is for. Default: the active brand.')
    a = p.parse_args(argv)
    if a.cmd == 'status':
        print('\n'.join(status_lines(brand=a.brand)))
    elif a.cmd == 'forget':
        forget(a.brand)
        print('The saved connection was removed from this computer. Values set in your environment are not changed.')
    elif a.cmd == 'youtube':
        import getpass
        key = getpass.getpass('YouTube Data API key (hidden as you type, empty to remove it): ').strip()
        kept = save_youtube_key(key)
        print(f'Saved. The key is kept in {WHERE[kept]}. Try it: python scripts/results_youtube.py --channel @yourhandle' if key else 'The saved YouTube key was removed.')
    else:
        import getpass
        token = getpass.getpass('Private Integration key (hidden as you type): ').strip()
        location = input('Location ID (the part after /location/ in the address): ').strip()
        user = input('User ID that posts go out as (leave empty to choose it in the app): ').strip()
        if not token or not location:
            raise SystemExit('Nothing was saved. The key and the Location ID are both needed.')
        kept = save(token=token, location=location, user=user, name='', user_name='', brand=a.brand)
        print(f'Saved. The key is kept in {WHERE[kept]}. It was not checked: open the app, or run python scripts/social_drafts.py accounts, to see that it works.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
