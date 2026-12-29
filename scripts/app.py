"""Local app: drop in a video, watch it turn into posts, review them, then send them. No terminal needed after start.

Runs on this computer only (127.0.0.1). It starts scripts/run.py for you, one video at a time, and
shows the folders in out/runs. Nothing is sent to your social planner until you approve a run and
press a send button. Scheduling also needs the word SCHEDULE typed in. Standard library only.

The planner connection is made in the page ("Connect your social planner"): the key is checked first,
then kept in the system keychain or a private file outside this folder (scripts/connection.py). The
three values can also be set in the environment (HIGHLEVEL_TOKEN, HIGHLEVEL_LOCATION_ID,
HIGHLEVEL_USER_ID), which wins. The key is never sent back to the page, shown or logged.
Which account each platform posts to is chosen in the page and kept in social.accounts.json, the
same file `social_drafts.py accounts --save` writes.

Usage: python scripts/app.py [--port 8780] [--open]   then open the printed address.
"""
import argparse, ast, datetime, json, mimetypes, os, queue, re, secrets, shutil, signal, subprocess, sys, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import connection, social_drafts  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
PAGE = SCRIPTS / 'app.html'
VIDEO = ('.mp4', '.mov', '.m4v', '.webm')
MAX_VIDEO = 4 * 1024 ** 3
MAX_JSON = 2_000_000
MAX_CSV = 20_000_000
RUN = re.compile(r'[a-z0-9_][a-z0-9_-]{0,79}')
CLOCK = re.compile(r'([01]\d|2[0-3]):[0-5]\d')
WHEN = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?')
PLATFORMS = ('instagram', 'facebook', 'tiktok', 'youtube', 'linkedin', 'google')
ACCOUNT_PLATFORMS = PLATFORMS + ('pinterest',)  # shown in "Where posts go" even before any account is found
PLATFORM = re.compile(r'[a-z0-9_-]{1,30}')
ACCOUNT_ID = re.compile(r'[^\x00-\x1f\x7f]{1,200}')
# The lines `social_drafts.py plan` prints: one per item that is ready or sent, and one per item it skipped.
# A short made in several shapes names the shape each platform gets: "1 file(s) [feed]" and "draft saved, feed file".
PLAN_ITEM = re.compile(r'(?:\S+)?\s+([a-z0-9_-]+)\s+(\S+)\s+\d+ file\(s\)(?: \[(vertical|feed|square|wide)\])?(?:\s|$)')
PLAN_SENT = re.compile(r'(\S+) \(([a-z0-9_-]+)\): (?:draft saved|scheduled for .+?|already sent, skipped)(?:, (vertical|feed|square|wide) file)?$')
SHAPE_NAMES = {'vertical': 'vertical', 'feed': '4:5', 'square': 'square', 'wide': 'widescreen'}
PLAN_NO_ACCOUNT = re.compile(r'(\S+): no account chosen for ([a-z0-9_-]+)$')
PLAN_CANNOT = re.compile(r'(\S+): ([a-z0-9_-]+) cannot take this kind of post$')
PLANNER_ENV = ('HIGHLEVEL_TOKEN', 'HIGHLEVEL_LOCATION_ID', 'HIGHLEVEL_USER_ID')
PLANNER_ID = re.compile(r'[A-Za-z0-9_-]{4,64}')  # a Location ID or a user ID
PLANNER_KEY = re.compile(r'[\x21-\x7e]{8,512}')  # one unbroken run of plain characters
# Files a browser may be given from a run folder or public/. Nothing else is served.
SERVED = {'.html', '.json', '.mp4', '.mov', '.m4v', '.webm', '.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg', '.mp3', '.wav', '.m4a', '.srt', '.vtt', '.txt', '.log'}
MEDIA = SERVED - {'.html', '.json', '.txt', '.log'}
# The lines run.py prints, in the order it works. (key, label, what the line starts with)
STEPS = (
    ('words', 'Writing down what you said', ('Transcribing',)),
    ('clean', 'Cutting mistakes and long pauses', ('Speech level', 'Removing', 'Transcribing the edit')),
    ('shorts', 'Making the shorts', ('Short ',)),
    ('long', 'Making the full video', ('Full video',)),
    ('cards', 'Making quote cards and the carousel', ('Quote cards',)),
    ('review', 'Building the review page', ('Done:', 'schedule.json is already approved')),
)
SHAPES = ('feed', 'square', 'wide')  # run.py --shapes
OVERLAYS = ('auto', 'basic', 'off')  # run.py --overlays
FALLBACK_LOOKS = ['bold', 'notes', 'tweet', 'photo', 'clean', 'frame', 'poster']


class Refuse(Exception):
    def __init__(self, status, message, **extra):
        super().__init__(message)
        self.status, self.message, self.extra = status, message, extra


def looks(run_py=SCRIPTS / 'run.py'):
    """run.LOOKS, read from the source so the app starts even when run.py's own imports are not installed."""
    try:
        for node in ast.parse(Path(run_py).read_text(encoding='utf-8')).body:
            if isinstance(node, ast.Assign) and any(getattr(t, 'id', '') == 'LOOKS' for t in node.targets):
                found = ast.literal_eval(node.value)
                if isinstance(found, list) and found and all(isinstance(x, str) and re.fullmatch(r'[a-z0-9-]{1,30}', x) for x in found):
                    return found
    except (OSError, SyntaxError, ValueError):
        pass
    return list(FALLBACK_LOOKS)


def safe_video_name(name):
    """A file name that is safe to keep on disk: no folders, no odd characters, a video ending."""
    base = re.split(r'[\\/]', str(name or ''))[-1]
    stem, dot, ext = base.rpartition('.')
    ext = ('.' + ext).lower() if dot else ''
    if ext not in VIDEO:
        raise Refuse(400, 'That file type is not supported. Use an MP4, MOV, M4V or WEBM video.')
    stem = re.sub(r'[^A-Za-z0-9_-]+', '-', stem).strip('-_')[:80] or 'video'
    return stem + ext


def run_name(text):
    """Same rule as run.py, so the folder the app expects is the folder run.py makes."""
    return (re.sub(r'[^a-zA-Z0-9_-]+', '-', str(text or '')).strip('-').lower() or 'run')[:60].strip('-') or 'run'


def progress(name, text, finished=False):
    """Read run.py's "[name] ..." lines into a step list. Returns (steps, current step text, notes)."""
    seen, current, notes = [], '', []
    for line in text.splitlines():
        if not line.startswith(f'[{name}] '):
            continue
        msg = line[len(name) + 3:].strip()
        if msg.startswith(('Note: ', 'From your results: ', 'Open ')):
            notes.append(msg[6:] if msg.startswith('Note: ') else msg)
            continue
        key = next((k for k, _, starts in reversed(STEPS) if msg.startswith(starts)), None)
        if key:
            seen.append(key)
            current = msg
    order = [k for k, _, _ in STEPS]
    at = order.index(seen[-1]) if seen else -1
    steps = []
    for i, (key, label, _) in enumerate(STEPS):
        if finished:
            state = 'done' if key in seen else 'skipped'
        elif i == at:
            state = 'current'
        elif i < at:
            state = 'done' if key in seen else 'skipped'
        else:
            state = 'waiting'
        steps.append({'key': key, 'label': label, 'state': state})
    return steps, current, notes


def plan_summary(lines, sent=False):
    """Read the plan tool's lines into one plain sentence and a per-post list of where each post goes.

    Returns None when the lines hold no posts at all (for example when the tool stopped with a problem)."""
    posts, platforms, items, no_account, cannot = {}, [], 0, [], {}
    def entry(post):
        return posts.setdefault(post.lower(), {'post': post.lower(), 'to': [], 'skipped': []})
    for line in lines:
        m = PLAN_SENT.fullmatch(line) if sent else PLAN_ITEM.match(line)
        if m:
            post, platform = (m.group(1), m.group(2)) if sent else (m.group(2), m.group(1))
            entry(post)['to'].append(platform)
            if m.group(3):
                entry(post).setdefault('shapes', {})[platform] = SHAPE_NAMES[m.group(3)]  # only posts that come in more than one shape carry this
            items += 1
            if platform not in platforms:
                platforms.append(platform)
            continue
        m = PLAN_NO_ACCOUNT.fullmatch(line)
        if m:
            entry(m.group(1))['skipped'].append({'platform': m.group(2), 'why': 'no account chosen'})
            if m.group(2) not in no_account:
                no_account.append(m.group(2))
            continue
        m = PLAN_CANNOT.fullmatch(line)
        if m:
            entry(m.group(1))['skipped'].append({'platform': m.group(2), 'why': 'cannot take this kind of post'})
            cannot[m.group(2)] = cannot.get(m.group(2), 0) + 1
    if not posts:
        return None
    many = lambda n, word: f'{n} {word}' + ('' if n == 1 else 's')
    going = sum(1 for p in posts.values() if p['to'])
    if items:
        text = f'{many(going, "post")} to {many(len(platforms), "platform")}, {many(items, "item")}{" sent or already there" if sent else ""}.'
    else:
        text = 'Nothing was sent.' if sent else 'Nothing would be sent.'
    skipped = ([', '.join(no_account) + ' (no account chosen)'] if no_account else []) + [f'{k} (cannot take {many(n, "post")})' for k, n in cannot.items()]
    if skipped:
        text += ' Skipped: ' + '; '.join(skipped) + '.'
    ordered = [p for p in posts.values() if p['to']] + [p for p in posts.values() if not p['to']]
    return {'summary': text, 'posts': ordered[:200], 'no_account': no_account}


class Workspace:
    def __init__(self, root=ROOT, tools=None, environ=None):
        self.root = Path(root).resolve()
        self.out, self.public = self.root / 'out', self.root / 'public'
        self.runs, self.uploads = self.out / 'runs', self.out / 'uploads'
        self.environ = os.environ if environ is None else environ
        py = sys.executable
        # Each tool is an argument list. Tests swap in harmless commands.
        self.tools = {'run': [py, str(SCRIPTS / 'run.py')], 'send': [py, str(SCRIPTS / 'social_drafts.py')],
                      'learn': [py, str(SCRIPTS / 'learn.py')], 'assets': [py, str(SCRIPTS / 'assets.py')], **(tools or {})}
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.jobs, self.tasks, self.pending = [], {}, queue.Queue()
        self.sending, self.senders = False, []
        self.accounts_file = self.root / 'social.accounts.json'  # the file social_drafts.py reads
        self.found_file = self.out / 'accounts-found.json'  # the last list of connected accounts, so names show without asking again
        self.found = None
        self.planner = social_drafts  # check_connection and team_users: the only calls the app makes itself
        self.users, self.connecting, self.trying, self._conn = [], False, '', None
        self.worker = threading.Thread(target=self._work, daemon=True)
        self.worker.start()

    # ---- what the page needs to draw itself
    def brand(self):
        try:
            active = json.loads((self.root / 'brand.config.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            active = {}
        profiles = []
        for f in sorted((self.root / 'profiles').glob('*.json')):
            try:
                p = json.loads(f.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if isinstance(p, dict) and isinstance(p.get('name'), str) and isinstance(p.get('colors'), dict):
                profiles.append({'file': f.name, 'name': p['name'][:80], 'active': bool(active) and p.get('id') == active.get('id')})
        return {'name': str(active.get('name') or 'No brand set')[:80], 'profiles': profiles}

    # ---- the connection to the planner
    def conn(self):
        """The three values and where each comes from. Read again only when the saved file changes."""
        try:
            stamp = connection.config_file().stat().st_mtime_ns
        except OSError:
            stamp = None
        if self._conn is None or self._conn[0] != stamp:
            self._conn = (stamp, connection.load(self.environ))
        return self._conn[1]

    def missing_env(self):
        found = self.conn()
        return [name for key, name in connection.NAMES.items() if not found[key]]

    def from_environment(self):
        """True when any of the three is set in the environment: then the environment is in charge and the page only reports."""
        return 'environment' in self.conn()['source'].values()

    def connection_view(self):
        """What the page may know about the connection. Never the key: only its last 4 characters."""
        found = self.conn()
        mode = 'environment' if self.from_environment() else 'saved' if found['token'] and found['location'] else 'none'
        view = {'mode': mode, 'connected': bool(found['token'] and found['location']), 'name': found['name'][:120] if mode == 'saved' else '',
                'ending': connection.masked(found['token']), 'stored': found['source']['token'], 'location': found['location'][:64],
                'user': found['user'][:64], 'user_name': found['user_name'][:120] if found['source']['user'] == 'file' else '',
                'in_environment': [name for key, name in connection.NAMES.items() if found['source'][key] == 'environment'],
                'needs_user': mode == 'saved' and not found['user'], 'users': self.users if mode == 'saved' and not found['user'] else []}
        return view

    def editable(self):
        if self.from_environment():
            raise Refuse(409, 'The connection on this computer is set in the environment the app was started in, so it cannot be changed here. Change it there, then start the app again.')

    def list_users(self, location, token):
        """Returns (users, problem). A team that cannot be listed is not a failed connection."""
        try:
            users = [u for u in self.planner.team_users(location, token) if isinstance(u.get('id'), str) and PLANNER_ID.fullmatch(u['id'])][:200]
        except SystemExit as e:
            return [], self.plain(str(e), token)
        except Exception:
            return [], 'Your team could not be listed. Try again in a minute.'
        return [{'id': u['id'], 'name': re.sub(r'[\x00-\x1f\x7f]', ' ', str(u.get('name') or '')).strip()[:120] or 'No name', 'email': re.sub(r'[\x00-\x1f\x7f]', ' ', str(u.get('email') or ''))[:200]} for u in users], ''

    def settle_user(self, location, token):
        """After the key is saved: pick the only team member, or hand the page the list to choose from."""
        self.users, problem = self.list_users(location, token)
        if len(self.users) == 1:
            connection.save(user=self.users[0]['id'], user_name=self.users[0]['name'])
            self.users = []
        self._conn = None
        return problem

    def connect(self, data):
        self.editable()
        if not isinstance(data, dict) or not isinstance(data.get('token'), str) or not isinstance(data.get('location'), str):
            raise Refuse(400, 'Bad request.')
        token, location = data['token'].strip(), data['location'].strip()
        pasted = re.search(r'/location/([A-Za-z0-9_-]+)', location)  # the whole address was pasted: take the part that matters
        location = pasted.group(1) if pasted else location
        if not PLANNER_KEY.fullmatch(token):
            raise Refuse(400, 'Paste the whole Private Integration key. It is one long line with no spaces. Nothing was saved.')
        if not PLANNER_ID.fullmatch(location):
            raise Refuse(400, 'That Location ID does not look right. It is the part after /location/ in the address of your sub-account. Nothing was saved.')
        with self.lock:
            if self.connecting:
                raise Refuse(409, 'A check is still going. Wait for it to finish.')
            self.connecting, self.trying = True, token
        try:
            try:
                name = self.planner.check_connection(token, location)
            except SystemExit as e:
                raise Refuse(400, self.plain(str(e), token) + ' Nothing was saved.')
            except Exception:
                raise Refuse(502, 'The key could not be checked. Try again in a minute. Nothing was saved.')
            name = re.sub(r'[\x00-\x1f\x7f]', ' ', str(name or '')).strip()[:120]
            try:
                connection.save(token=token, location=location, user='', name=name, user_name='')
            except (OSError, RuntimeError) as e:
                raise Refuse(500, self.plain(f'The key works, but it could not be saved on this computer: {e}', token))
            problem = self.settle_user(location, token)
        finally:
            with self.lock:
                self.connecting, self.trying = False, ''
        return {'connection': self.connection_view(), 'users_problem': problem}

    def load_users(self):
        """List the team again, for a connection saved earlier that still has nobody chosen."""
        self.editable()
        found = self.conn()
        if not (found['token'] and found['location']):
            raise Refuse(409, 'Connect your social planner first.')
        problem = self.settle_user(found['location'], found['token'])
        return {'connection': self.connection_view(), 'users_problem': problem}

    def choose_user(self, data):
        self.editable()
        user = data.get('user') if isinstance(data, dict) else None
        found = self.conn()
        if not (found['token'] and found['location']):
            raise Refuse(409, 'Connect your social planner first.')
        if not isinstance(user, str) or not PLANNER_ID.fullmatch(user.strip()):
            raise Refuse(400, 'Choose who posts go out as. Nothing was saved.')
        user = user.strip()
        listed = {u['id']: u['name'] for u in self.users}
        if self.users and user not in listed:
            raise Refuse(400, 'That person is not in the list from your social planner. Nothing was saved.')
        connection.save(user=user, user_name=listed.get(user, ''))
        self.users, self._conn = [], None
        return {'connection': self.connection_view(), 'users_problem': ''}

    def disconnect(self):
        self.editable()
        try:
            connection.forget()
        except OSError as e:
            raise Refuse(500, self.plain(f'The saved connection could not be removed: {e}'))
        self.users, self._conn = [], None
        return {'connection': self.connection_view()}

    def planner_env(self):
        """The environment for a social_drafts.py process: what the app was started with, plus the saved connection."""
        return {**connection.env_for_subprocess(self.environ), 'PYTHONUNBUFFERED': '1'}

    # ---- where posts go
    def chosen(self):
        """What social.accounts.json holds: {platform: account id}. Read from disk only."""
        try:
            saved = json.loads(self.accounts_file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        if not isinstance(saved, dict):
            return {}
        return {k: v for k, v in saved.items() if isinstance(k, str) and PLATFORM.fullmatch(k) and isinstance(v, str) and ACCOUNT_ID.fullmatch(v)}

    @staticmethod
    def clean_accounts(found):
        out = []
        for x in found if isinstance(found, list) else []:
            if not isinstance(x, dict):
                continue
            platform, name, ident = str(x.get('platform') or '').lower(), re.sub(r'[\x00-\x1f\x7f]', ' ', str(x.get('name') or '')).strip()[:120], x.get('id')
            if PLATFORM.fullmatch(platform) and isinstance(ident, str) and ACCOUNT_ID.fullmatch(ident):
                out.append({'platform': platform, 'name': name, 'id': ident})
        return out[:300]

    def listing(self):
        """The last list of connected accounts: from this session, or the copy kept in out/. Never asks the planner."""
        if self.found is None:
            try:
                kept = json.loads(self.found_file.read_text(encoding='utf-8'))
                self.found = {'checked': str(kept.get('checked') or '')[:40], 'accounts': self.clean_accounts(kept.get('accounts'))}
            except (OSError, ValueError, AttributeError):
                self.found = {'checked': '', 'accounts': []}
        return self.found

    def where(self):
        chosen, found = self.chosen(), self.listing()
        names = {(a['platform'], a['id']): a['name'] for a in found['accounts']}
        platforms = list(dict.fromkeys([*ACCOUNT_PLATFORMS, *(a['platform'] for a in found['accounts']), *chosen]))
        return {'platforms': platforms, 'found': found['accounts'], 'checked': found['checked'],
                'chosen': {p: {'id': i, 'name': names.get((p, i), '')} for p, i in chosen.items()}}

    def missing_message(self, lead):
        missing = self.missing_env()
        if not self.from_environment():
            if missing == ['HIGHLEVEL_USER_ID']:
                return lead + ' Choose who posts go out as under "Connect your social planner" first.'
            return lead + ' Your social planner is not connected yet. Use "Connect your social planner" under Where posts go.'
        return lead + ' These settings are missing on this computer: ' + ', '.join(missing) + '. Ask the person who set this up to add them, then start the app again.'

    def find_accounts(self):
        missing = self.missing_env()
        if set(missing) - {'HIGHLEVEL_USER_ID'}:  # listing accounts does not need to know who posts go out as
            raise Refuse(412, self.missing_message('Nothing was looked up.'), missing=missing)
        try:
            r = subprocess.run([*self.tools['send'], 'accounts', '--json'], cwd=self.root, capture_output=True, text=True, encoding='utf-8', errors='replace',
                               stdin=subprocess.DEVNULL, timeout=90, env=self.planner_env())
        except subprocess.TimeoutExpired:
            raise Refuse(504, 'Your social planner took too long to answer. Try again in a minute.')
        except OSError as e:
            raise Refuse(500, f'Could not start: {e}')
        if r.returncode != 0:
            said = [self.plain(l.strip()) for l in (r.stdout + r.stderr).splitlines() if l.strip() and not l.startswith(('Traceback', '  File ', '    '))]
            raise Refuse(502, 'Your accounts could not be listed. ' + (said[-1] if said else 'The tool stopped without saying why.'))
        try:
            found = self.clean_accounts(json.loads(r.stdout))
        except ValueError:
            raise Refuse(502, 'Your accounts could not be listed. The answer could not be read.')
        self.found = {'checked': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), 'accounts': found}
        try:
            self.out.mkdir(parents=True, exist_ok=True)
            tmp = self.found_file.with_name(self.found_file.name + '.tmp')
            tmp.write_text(json.dumps(self.found, indent=2), encoding='utf-8')
            tmp.replace(self.found_file)
        except OSError:
            pass  # the list still works for this session
        return self.where()

    def save_accounts(self, data):
        picks = data.get('accounts') if isinstance(data, dict) else None
        if not isinstance(picks, dict):
            raise Refuse(400, 'Bad request.')
        saved, found = self.chosen(), self.listing()['accounts']
        listed = {(a['platform'], a['id']) for a in found}
        known = {*ACCOUNT_PLATFORMS, *(a['platform'] for a in found), *saved}
        out = {}
        for platform, ident in picks.items():
            if not isinstance(platform, str) or platform not in known:
                raise Refuse(400, 'That platform is not known. Nothing was saved.')
            if ident in (None, ''):
                continue  # "Do not post here"
            if not isinstance(ident, str) or ((platform, ident) not in listed and saved.get(platform) != ident):
                raise Refuse(400, f'The account picked for {platform} is not in the list of your connected accounts. Press Find my connected accounts, choose again, then save. Nothing was saved.')
            out[platform] = ident
        tmp = self.accounts_file.with_name(self.accounts_file.name + '.tmp')
        tmp.write_text(json.dumps(out, indent=2), encoding='utf-8')  # the same shape `social_drafts.py accounts --save` writes
        tmp.replace(self.accounts_file)
        return {'saved': len(out), **self.where()}

    def state(self):
        uploads = []
        if self.uploads.is_dir():
            files = [f for f in self.uploads.iterdir() if f.is_file() and f.suffix.lower() in VIDEO]
            uploads = [{'file': f.name, 'mb': round(f.stat().st_size / 1e6, 1)} for f in sorted(files, key=lambda f: -f.stat().st_mtime)[:30]]
        with self.lock:
            jobs = [self.job_view(j) for j in self.jobs[-12:]]
        runs, where, missing = self.list_runs(), self.where(), self.missing_env()
        return {'looks': looks(self.tools['run'][-1]), 'brand': self.brand(), 'uploads': uploads, 'jobs': jobs, 'runs': runs,
                'planner': {'missing': missing, 'accounts': bool(where['chosen']), 'connection': self.connection_view(), **where},
                'checklist': {'settings': not missing, 'accounts': bool(where['chosen']), 'reviewed': any(r['approved'] is True for r in runs)},
                'library': (self.public / 'library' / 'library.json').is_file(), 'platforms': PLATFORMS, 'max_mb': MAX_VIDEO // 1024 ** 2}

    # ---- uploads
    def upload_target(self, name, length):
        safe = safe_video_name(name)
        if length <= 0:
            raise Refuse(400, 'The video is empty.')
        if length > MAX_VIDEO:
            raise Refuse(413, 'That video is over the 4 GB limit. Export a smaller copy and try again.')
        self.uploads.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.uploads).free < length + 1024 ** 3:
            raise Refuse(507, 'This computer does not have enough free space for that video.')
        stem, ext = safe.rsplit('.', 1)
        target, n = self.uploads / safe, 1
        while target.exists():
            n += 1
            target = self.uploads / f'{stem}-{n}.{ext}'
        return target

    # ---- runs
    def start(self, data):
        if not isinstance(data, dict):
            raise Refuse(400, 'Bad request.')
        file = str(data.get('file') or '')
        video = self.uploads / file
        if not file or file != Path(file).name or video.suffix.lower() not in VIDEO or not video.is_file():
            raise Refuse(400, 'Add a video first.')
        name = run_name(data.get('name') or video.stem)
        speaker = re.sub(r'[\x00-\x1f\x7f]', ' ', str(data.get('speaker') or '')).strip()[:80]
        try:
            shorts = int(data.get('shorts', 3))
        except (TypeError, ValueError):
            shorts = -1
        if not 0 <= shorts <= 6:
            raise Refuse(400, 'Choose 0 to 6 shorts.')
        style, look = str(data.get('style') or 'auto'), str(data.get('look') or 'auto')
        if style not in ('overlay', 'split', 'auto'):
            raise Refuse(400, 'Choose a shorts style from the list.')
        if look != 'auto' and look not in looks(self.tools['run'][-1]):
            raise Refuse(400, 'Choose a card look from the list.')
        day = str(data.get('start') or '')
        if day:
            try:
                if datetime.date.fromisoformat(day) < datetime.date.today():
                    raise Refuse(400, 'The first posting day has already passed. Pick today or later.')
            except ValueError:
                raise Refuse(400, 'The first posting day is not a date.')
        times = data.get('times') or []
        if not isinstance(times, list) or len(times) > 6 or not all(isinstance(t, str) and CLOCK.fullmatch(t) for t in times):
            raise Refuse(400, 'Posting times look like 12:15.')
        times = sorted(dict.fromkeys(times))
        zone = str(data.get('timezone') or 'America/New_York')
        try:
            if not re.fullmatch(r'[A-Za-z0-9_+/-]{1,64}', zone):
                raise ValueError
            ZoneInfo(zone)
        except Exception:
            raise Refuse(400, 'That timezone is not known. Pick one from the list.')
        cmd = [*self.tools['run'], str(video), f'--name={name}', f'--speaker={speaker}', '--shorts', str(shorts)]
        also = data.get('shapes') or []
        if not isinstance(also, list) or not all(isinstance(x, str) and x in SHAPES for x in also):
            raise Refuse(400, 'Choose the extra shapes from the list.')
        also = [x for x in SHAPES if x in also]
        variations = data.get('variations', 1)
        if variations not in (1, 3) or isinstance(variations, bool):
            raise Refuse(400, 'Choose 1 or 3 styles of each short.')
        overlays = str(data.get('overlays') or 'auto')
        if overlays not in OVERLAYS:
            raise Refuse(400, 'Choose the floating graphics from the list.')
        cmd += ['--style', style] if style != 'auto' else []
        cmd += ['--shapes', *also] if also else []
        cmd += ['--variations', '3'] if variations == 3 else []
        cmd += ['--overlays', overlays] if overlays != 'auto' else []
        cmd += ['--template', look] if look != 'auto' else []
        cmd += ['--start', day] if day else []
        cmd += ['--times', *times] if times else []
        cmd += [f'--timezone={zone}']
        with self.lock:
            if any(j['name'] == name and j['state'] in ('queued', 'running') for j in self.jobs):
                raise Refuse(409, 'A run with that name is already going. Wait for it, or use another name.')
            waiting = sum(j['state'] in ('queued', 'running') for j in self.jobs)
            job = {'id': len(self.jobs) + 1, 'name': name, 'file': file, 'state': 'queued', 'queued': time.time(), 'cmd': cmd,
                   'options': {'speaker': speaker, 'shorts': shorts, 'style': style, 'look': look, 'start': day, 'times': times, 'timezone': zone,
                               'shapes': also, 'variations': variations, 'overlays': overlays}}
            self.jobs.append(job)
        self.pending.put(job)
        return {**self.job_view(job), 'ahead': waiting}

    def _work(self):
        while True:
            job = self.pending.get()
            if job is None:
                return
            with self.lock:
                if job['state'] != 'queued':
                    continue
                job.update(state='running', started=time.time())
            folder = self.runs / job['name']
            code = -1
            try:
                folder.mkdir(parents=True, exist_ok=True)
                with open(folder / 'app.log', 'ab') as log:
                    log.write(f'--- started {datetime.datetime.now().isoformat(timespec="seconds")} ---\n'.encode())
                    log.flush()
                    job['log_from'] = log.tell()
                    proc = subprocess.Popen(job['cmd'], cwd=self.root, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                            start_new_session=True, env={**os.environ, 'PYTHONUNBUFFERED': '1'})
                    job['proc'] = proc
                    if job.get('cancel'):
                        self._kill(proc)
                    code = proc.wait()
            except OSError as e:
                job['error'] = f'Could not start: {e}'
            with self.lock:
                job.pop('proc', None)
                job.update(state='stopped' if job.get('cancel') else 'done' if code == 0 else 'failed', finished=time.time(), code=code)

    @staticmethod
    def _kill(proc):
        try:
            if hasattr(os, 'killpg'):
                os.killpg(proc.pid, signal.SIGTERM)  # run.py and the ffmpeg or render it started
            else:
                proc.terminate()
        except OSError:
            pass

    def cancel(self, job_id):
        with self.lock:
            job = next((j for j in self.jobs if j['id'] == job_id), None)
            if not job or job['state'] not in ('queued', 'running'):
                raise Refuse(404, 'That run is not going.')
            job['cancel'] = True
            if job['state'] == 'queued':
                job.update(state='stopped', finished=time.time())
            elif job.get('proc'):
                self._kill(job['proc'])
        return {'stopped': job['name']}

    def stop(self):
        """Called when the app closes: stop the run in progress so nothing keeps working unseen."""
        with self.lock:
            for job in self.jobs:
                if job['state'] in ('queued', 'running'):
                    job['cancel'] = True
                    if job.get('proc'):
                        self._kill(job['proc'])
        self.pending.put(None)
        # Wait for what is still going, so nothing writes to the folder after the app has closed. A send in progress is
        # allowed to finish (stopping it halfway could leave a post half saved). The run was just told to stop.
        for thread in (*self.senders, self.worker):
            if thread is not threading.current_thread():
                thread.join(timeout=60)

    def job_view(self, job):
        view = {k: job.get(k) for k in ('id', 'name', 'file', 'state', 'options')}
        start = job.get('started')
        view['elapsed'] = round((job.get('finished') or time.time()) - start) if start else 0
        text = ''
        if start and 'log_from' in job:
            try:
                with open(self.runs / job['name'] / 'app.log', 'rb') as f:
                    f.seek(job['log_from'])
                    text = f.read(400_000).decode('utf-8', 'replace')
            except OSError:
                pass
        steps, current, notes = progress(job['name'], text, finished=job['state'] == 'done')
        view.update(steps=steps, step=current, notes=notes[-8:])
        if job['state'] == 'failed':
            tail = [self.plain(l) for l in text.splitlines() if l.strip()][-6:]
            view['problem'] = job.get('error') or '\n'.join(tail) or 'It stopped without saying why.'
        return view

    def run_dir(self, name):
        if not RUN.fullmatch(name or ''):
            raise Refuse(404, 'Run not found.')
        folder = self.runs / name
        if not folder.is_dir() or folder.resolve().parent != self.runs.resolve():
            raise Refuse(404, 'Run not found.')
        return folder

    def busy(self, name):
        return any(j['name'] == name and j['state'] in ('queued', 'running') for j in self.jobs)

    def list_runs(self):
        out = []
        if not self.runs.is_dir():
            return out
        with self.lock:
            latest = {j['name']: j['state'] for j in self.jobs}
        for folder in self.runs.iterdir():
            if not folder.is_dir() or not RUN.fullmatch(folder.name):
                continue
            item = {'name': folder.name, 'path': f'out/runs/{folder.name}', 'full_path': str(folder), 'review': (folder / 'index.html').is_file(),
                    'approved': None, 'shorts': 0, 'cards': 0, 'posts': 0, 'sent': 0, 'stamp': folder.stat().st_mtime}
            sched = folder / 'schedule.json'
            try:
                s = json.loads(sched.read_text(encoding='utf-8'))
                # A short made in three styles is three posts. The styles kept back are not counted.
                posts = [p for p in s.get('posts', []) if isinstance(p, dict) and not (p.get('alternate') is True and p.get('include') is False)]
                item.update(approved=s.get('approved') is True, posts=len(posts), shorts=sum(p.get('kind') == 'short' for p in posts),
                            cards=sum(p.get('kind') in ('quote', 'carousel') for p in posts), stamp=sched.stat().st_mtime)
            except (OSError, ValueError, AttributeError):
                pass
            try:
                ledger = json.loads((folder / 'social-drafts.json').read_text(encoding='utf-8'))
                item['sent'] = sum(1 for k, v in ledger.items() if k != 'uploads' and isinstance(v, dict))
            except (OSError, ValueError, AttributeError):
                pass
            item['state'] = latest.get(folder.name) or ('done' if item['review'] else 'stopped')
            item['date'] = datetime.datetime.fromtimestamp(item['stamp']).strftime('%Y-%m-%d %H:%M')
            out.append(item)
        return sorted(out, key=lambda r: -r.pop('stamp'))

    # ---- approve
    def save_schedule(self, name, new):
        folder = self.run_dir(name)
        target = folder / 'schedule.json'
        if self.busy(name):
            raise Refuse(409, 'This run is still being made. Wait until it is done.')
        try:
            old = json.loads(target.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise Refuse(409, 'This run has no schedule yet. Let it finish first.')
        if not isinstance(new, dict) or not isinstance(new.get('approved'), bool):
            raise Refuse(400, 'The schedule must say approved: true or false.')
        posts = new.get('posts')
        if not isinstance(posts, list) or not all(isinstance(p, dict) and isinstance(p.get('id'), str) for p in posts):
            raise Refuse(400, 'The schedule has no list of posts.')
        before = {p['id']: p for p in old.get('posts', [])}
        if sorted(p['id'] for p in posts) != sorted(before):
            raise Refuse(400, 'These are not the same posts as this run. Open the review page for this run and save from there.')
        for p in posts:
            was = before[p['id']]
            # The words, dates and platforms can change. The files cannot, so an edited file can never point somewhere else on this computer.
            # That covers the other shapes of a short ("files") and which style of a short a post is.
            if any(p.get(k) != was.get(k) for k in ('media', 'kind', 'files', 'variant', 'group')):
                raise Refuse(400, f'{p["id"]}: the media files do not match this run.')
            if not isinstance(p.get('alternate', False), bool):
                raise Refuse(400, f'{p["id"]}: alternate must be true or false.')
            if not isinstance(p.get('text'), str) or len(p['text']) > 5000:
                raise Refuse(400, f'{p["id"]}: the post text is missing or too long.')
            if not isinstance(p.get('platforms'), list) or not all(x in PLATFORMS for x in p['platforms']):
                raise Refuse(400, f'{p["id"]}: unknown platform.')
            if not isinstance(p.get('include', True), bool):
                raise Refuse(400, f'{p["id"]}: include must be true or false.')
            if not isinstance(p.get('when'), str) or not WHEN.fullmatch(p['when']):
                raise Refuse(400, f'{p["id"]}: the date and time are not filled in.')
            try:
                datetime.datetime.fromisoformat(p['when'])
            except ValueError:
                raise Refuse(400, f'{p["id"]}: the date and time are not real.')
        new['timezone'] = old.get('timezone', new.get('timezone'))
        shutil.copyfile(target, folder / 'schedule.prev.json')
        tmp = folder / 'schedule.json.tmp'
        tmp.write_text(json.dumps(new, indent=2, ensure_ascii=False), encoding='utf-8')
        tmp.replace(target)
        return {'saved': True, 'approved': new['approved'], 'posts': len(posts)}

    # ---- send
    def plain(self, line, *secret):
        """A tool's output line, safe to show: no secret values, and the planner is not named."""
        found = self.conn()
        # The values in use (from the environment or the saved connection), plus a key that is being checked right now.
        for value in sorted({*(found[k] for k in connection.NAMES), self.trying, *secret}, key=len, reverse=True):
            value = str(value or '').strip()
            if len(value) >= 4:
                line = line.replace(value, '[hidden]')
        line = re.sub(r"(?:Go)?HighLevel's Social Planner|the Social Planner|(?:Go)?HighLevel", 'your social planner', line)
        return (line[:1].upper() + line[1:])[:600]

    def send(self, name, data):
        folder = self.run_dir(name)
        mode = str((data or {}).get('mode') or '')
        if mode not in ('preview', 'drafts', 'schedule'):
            raise Refuse(400, 'Bad request.')
        if self.busy(name):
            raise Refuse(409, 'This run is still being made. Wait until it is done.')
        try:
            schedule = json.loads((folder / 'schedule.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise Refuse(409, 'This run has no schedule yet.')
        cmd = [*self.tools['send'], 'plan', str(folder / 'schedule.json')]
        if mode != 'preview':
            if schedule.get('approved') is not True:
                raise Refuse(409, 'This run is not approved yet. Open the review page, check every post, then press Approve.')
            if mode == 'schedule' and (data or {}).get('confirm') != 'SCHEDULE':
                raise Refuse(400, 'Type the word SCHEDULE to confirm. Scheduled posts go out on their own.')
            missing = self.missing_env()
            if missing:
                raise Refuse(412, self.missing_message('Nothing was sent.'), missing=missing)
            cmd += ['--send'] + (['--schedule'] if mode == 'schedule' else [])
        with self.lock:
            if self.sending:
                raise Refuse(409, 'Another send is still going. Wait for it to finish.')
            self.sending = True
            task = {'id': secrets.token_hex(8), 'run': name, 'mode': mode, 'state': 'running', 'lines': [], 'plan': None}
            self.tasks[task['id']] = task
        if mode != 'preview' and not self.chosen():
            task['lines'].append('No social accounts have been chosen on this computer yet, so every post will be skipped.')
        sender = threading.Thread(target=self._send, args=(task, cmd), daemon=True)
        self.senders = [t for t in self.senders if t.is_alive()] + [sender]
        sender.start()
        return {'task': task['id']}

    def _send(self, task, cmd):
        try:
            proc = subprocess.Popen(cmd, cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                                    encoding='utf-8', errors='replace', env=self.planner_env())
            with proc.stdout:
                for line in proc.stdout:
                    if line.strip() and len(task['lines']) < 500:
                        task['lines'].append(self.plain(line.rstrip()))
            code = proc.wait()
        except OSError as e:
            code = -1
            task['lines'].append(f'Could not start: {e}')
        task['plan'] = plan_summary(task['lines'], sent=task['mode'] != 'preview')
        task['state'] = 'done' if code == 0 else 'failed'
        with self.lock:
            self.sending = False

    def tool(self, key, *args, timeout=180):
        """Run a quick tool and return (ok, lines)."""
        try:
            r = subprocess.run([*self.tools[key], *map(str, args)], cwd=self.root, capture_output=True, text=True, encoding='utf-8', errors='replace',
                               stdin=subprocess.DEVNULL, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, ['That took too long and was stopped.']
        except OSError as e:
            return False, [f'Could not start: {e}']
        lines = [self.plain(l.rstrip()) for l in (r.stdout + r.stderr).splitlines()]
        if r.returncode != 0:  # show the message, not a stack of code
            lines = [l for l in lines if not l.startswith(('Traceback', '  File ', '    '))] or ['It did not work.']
        return r.returncode == 0, lines[-200:]

    # ---- results
    def import_results(self, name, platform, body):
        folder = self.run_dir(name)
        if platform not in PLATFORMS:
            raise Refuse(400, 'Choose where these numbers came from.')
        if not body.strip():
            raise Refuse(400, 'That file is empty.')
        if b'\x00' in body[:4096]:
            raise Refuse(400, 'That is not a CSV file. Export the numbers as CSV and try again.')
        dest = self.uploads / 'results'
        dest.mkdir(parents=True, exist_ok=True)
        file = dest / f'{name}-{platform}-{datetime.datetime.now().strftime("%Y%m%d-%H%M%S")}.csv'
        file.write_bytes(body)
        lines = []
        if (folder / 'schedule.json').is_file():
            lines += self.tool('learn', 'log', folder)[1]  # so the numbers can be matched to this run's posts
        ok, more = self.tool('learn', 'import', file, '--platform', platform)
        return {'ok': ok, 'lines': lines + more}

    def report(self):
        ok, lines = self.tool('learn', 'report')
        return {'ok': ok, 'lines': lines}

    def library(self):
        if not (self.public / 'library' / 'library.json').is_file():
            raise Refuse(404, 'There is no asset library on this computer yet.')
        self.out.mkdir(parents=True, exist_ok=True)
        ok, lines = self.tool('assets', 'sheet', '--out', self.out / 'library.html')
        if not ok or not (self.out / 'library.html').is_file():
            raise Refuse(500, 'The library page could not be built. ' + ' '.join(lines[-2:]))
        return {'url': '/out/library.html'}


REVIEW_ADDON = """
<script>
/* Added by the app: save straight into this run instead of downloading a file. */
(()=>{
  const say=document.createElement('small');say.setAttribute('role','status');say.style.cssText='flex-basis:100%;color:#fff;font-size:16px'
  const back=document.createElement('a');back.href='/#run-RUN_SLUG';back.textContent='Back to the app';back.style.cssText='color:#fff;font-weight:600'
  document.querySelector('footer div').prepend(back);document.querySelector('footer div').append(say)
  const send=async ok=>{
    say.textContent='Saving...'
    try{
      const r=await fetch('/api/runs/RUN_SLUG/schedule',{method:'POST',headers:{'Content-Type':'application/json','X-App-Token':'APP_TOKEN'},body:JSON.stringify({...s,approved:ok})})
      const d=await r.json().catch(()=>({}))
      say.textContent=r.ok?(ok?'Approved and saved. Go back to the app to send the posts.':'Saved. Not approved yet, so nothing can be sent.'):(d.error||'Could not save.')
    }catch(e){say.textContent='Could not save. Check that the app is still running.'}
  }
  $('#draft').onclick=()=>send(false)
  $('#approve').textContent='Approve and save'
  $('#approve').onclick=()=>{if(confirm('Approve these posts? After this, the app can send them to your social planner.'))send(true)}
})()
</script>
"""


def make_handler(ws):
    class Handler(BaseHTTPRequestHandler):
        server_version = 'VideoEngineApp'

        def log_message(self, *args):
            pass

        def local(self):
            # Only this computer, under its own name (blocks DNS rebinding).
            return (self.headers.get('Host') or '') in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}')

        def may_write(self):
            # Writes need the token from the served page and must come from this page, so another site open in the browser cannot post here.
            if not self.local():
                return False
            origin = self.headers.get('Origin')
            if origin is not None and origin != 'http://' + self.headers.get('Host'):
                return False
            if (self.headers.get('Sec-Fetch-Site') or 'same-origin') not in ('same-origin', 'none'):
                return False
            return secrets.compare_digest((self.headers.get('X-App-Token') or '').encode(), ws.token.encode())

        def send_body(self, body, mime, status=200, csp="default-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:"):
            self.send_response(status)
            self.send_header('Content-Type', mime); self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff'); self.send_header('X-Frame-Options', 'DENY'); self.send_header('Referrer-Policy', 'no-referrer')
            if csp:
                self.send_header('Content-Security-Policy', csp)
            self.end_headers(); self.wfile.write(body)

        def send_json(self, data, status=200):
            self.send_body(json.dumps(data).encode(), 'application/json', status, csp=None)

        def send_file(self, base, rel, allowed=SERVED):
            base = base.resolve()
            path = (base / rel).resolve()
            if not rel or not path.is_relative_to(base) or not path.is_file() or path.suffix.lower() not in allowed:
                return self.send_json({'error': 'Not found'}, 404)
            size = path.stat().st_size
            start, end, status = 0, size - 1, 200
            m = re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers.get('Range') or '')
            if m and (m.group(1) or m.group(2)):
                start = int(m.group(1)) if m.group(1) else max(0, size - int(m.group(2)))
                end = min(size - 1, int(m.group(2))) if m.group(1) and m.group(2) else size - 1
                if start > end:
                    self.send_response(416); self.send_header('Content-Range', f'bytes */{size}'); self.end_headers(); return
                status = 206
            self.send_response(status)
            self.send_header('Content-Type', mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
            self.send_header('Accept-Ranges', 'bytes'); self.send_header('Content-Length', str(end - start + 1))
            self.send_header('X-Content-Type-Options', 'nosniff'); self.send_header('Cache-Control', 'no-store')
            if status == 206:
                self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.end_headers()
            with path.open('rb') as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(65536, left))
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except (BrokenPipeError, ConnectionResetError):
                        return
                    left -= len(chunk)

        def do_GET(self):
            if not self.local():
                return self.send_json({'error': 'Local access only'}, 403)
            path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
            parts = path.strip('/').split('/')
            try:
                if path in ('/', '/index.html'):
                    self.send_body(PAGE.read_text(encoding='utf-8').replace('__TOKEN__', ws.token).encode(), 'text/html; charset=utf-8')
                elif path == '/api/state':
                    self.send_json(ws.state())
                elif len(parts) == 3 and parts[:2] == ['api', 'tasks']:
                    task = ws.tasks.get(parts[2])
                    self.send_json({k: task[k] for k in ('run', 'mode', 'state', 'lines', 'plan')} if task else {'error': 'Not found'}, 200 if task else 404)
                elif parts[0] == 'runs' and len(parts) >= 2:
                    folder = ws.run_dir(parts[1])
                    rel = '/'.join(parts[2:])
                    if not rel and not path.endswith('/'):  # the page's pictures and videos are relative links
                        self.send_response(302); self.send_header('Location', f'/runs/{parts[1]}/'); self.send_header('Content-Length', '0'); self.end_headers()
                    elif rel in ('', 'index.html'):
                        page = folder / 'index.html'
                        if not page.is_file():
                            raise Refuse(404, 'This run has no review page yet.')
                        addon = REVIEW_ADDON.replace('RUN_SLUG', parts[1]).replace('APP_TOKEN', ws.token)
                        self.send_body((page.read_text(encoding='utf-8') + addon).encode(), 'text/html; charset=utf-8')
                    else:
                        self.send_file(folder, rel)
                elif path == '/out/library.html':
                    self.send_file(ws.out, 'library.html', {'.html'})
                elif path.startswith('/public/'):
                    self.send_file(ws.public, path[len('/public/'):], MEDIA)
                else:
                    self.send_json({'error': 'Not found'}, 404)
            except Refuse as e:
                self.send_json({'error': e.message, **e.extra}, e.status)

        def body(self, limit):
            try:
                length = int(self.headers.get('Content-Length') or '')
            except ValueError:
                raise Refuse(411, 'Bad request.')
            if length < 0 or length > limit:
                raise Refuse(413, 'That file is too large.')
            return self.rfile.read(length)

        def json_body(self):
            try:
                return json.loads(self.body(MAX_JSON) or b'{}')
            except (ValueError, UnicodeDecodeError):
                raise Refuse(400, 'That is not a valid schedule file.')

        def receive_video(self):
            try:
                length = int(self.headers.get('Content-Length') or '')
            except ValueError:
                raise Refuse(411, 'Bad request.')
            target = ws.upload_target(urllib.parse.unquote(self.headers.get('X-File-Name') or ''), length)
            part = target.with_name(f'.part-{secrets.token_hex(6)}')
            left = length
            try:
                with open(part, 'wb') as f:  # straight to disk, a piece at a time
                    while left > 0:
                        chunk = self.rfile.read(min(1024 * 1024, left))
                        if not chunk:
                            break
                        f.write(chunk)
                        left -= len(chunk)
                if left:
                    raise Refuse(400, 'The upload stopped partway. Try again.')
                os.replace(part, target)
            finally:
                part.unlink(missing_ok=True)
            return {'file': target.name, 'mb': round(length / 1e6, 1), 'suggested': run_name(target.stem)}

        def do_POST(self):
            self.close_connection = True  # a refused upload must not leave its unread bytes to be read as the next request
            if not self.may_write():
                return self.send_json({'error': 'Forbidden. Reload the page and try again.'}, 403)
            url = urllib.parse.urlparse(self.path)
            parts = urllib.parse.unquote(url.path).strip('/').split('/')
            query = urllib.parse.parse_qs(url.query)
            try:
                if parts == ['api', 'upload']:
                    self.send_json(self.receive_video(), 201)
                elif parts == ['api', 'start']:
                    self.send_json(ws.start(self.json_body()), 202)
                elif len(parts) == 4 and parts[:2] == ['api', 'jobs'] and parts[3] == 'cancel' and parts[2].isdigit():
                    self.send_json(ws.cancel(int(parts[2])))
                elif len(parts) == 4 and parts[:2] == ['api', 'runs'] and parts[3] == 'schedule':
                    self.send_json(ws.save_schedule(parts[2], self.json_body()))
                elif len(parts) == 4 and parts[:2] == ['api', 'runs'] and parts[3] == 'send':
                    self.send_json(ws.send(parts[2], self.json_body()), 202)
                elif len(parts) == 4 and parts[:2] == ['api', 'runs'] and parts[3] == 'results':
                    self.send_json(ws.import_results(parts[2], (query.get('platform') or [''])[0], self.body(MAX_CSV)))
                elif parts == ['api', 'connect']:
                    self.send_json(ws.connect(self.json_body()))
                elif parts == ['api', 'connect', 'users']:
                    self.send_json(ws.load_users())
                elif parts == ['api', 'connect', 'user']:
                    self.send_json(ws.choose_user(self.json_body()))
                elif parts == ['api', 'disconnect']:
                    self.send_json(ws.disconnect())
                elif parts == ['api', 'accounts', 'find']:
                    self.send_json(ws.find_accounts())
                elif parts == ['api', 'accounts']:
                    self.send_json(ws.save_accounts(self.json_body()))
                elif parts == ['api', 'report']:
                    self.send_json(ws.report())
                elif parts == ['api', 'library']:
                    self.send_json(ws.library())
                else:
                    self.send_json({'error': 'Not found'}, 404)
            except Refuse as e:
                self.send_json({'error': e.message, **e.extra}, e.status)

    return Handler


def serve(port=8780, root=ROOT, tools=None, environ=None):
    ws = Workspace(root, tools, environ)
    server = ThreadingHTTPServer(('127.0.0.1', port), make_handler(ws))
    server.daemon_threads = True
    return server, ws


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--port', type=int, default=8780)
    p.add_argument('--open', action='store_true', help='Open the page in your browser')
    a = p.parse_args(argv)
    try:
        server, ws = serve(a.port)
    except OSError:
        raise SystemExit(f'Port {a.port} is in use. The app may already be running, or try: python scripts/app.py --port {a.port + 1}')
    address = f'http://127.0.0.1:{server.server_port}'
    print(f'App running at {address}  (this computer only; Ctrl+C to stop)', flush=True)
    if a.open:
        import webbrowser
        webbrowser.open(address)
    def closing(*_):  # closing the terminal window or a plain kill stops the run in progress too
        raise KeyboardInterrupt
    for sig in ('SIGTERM', 'SIGHUP'):
        if hasattr(signal, sig):
            signal.signal(getattr(signal, sig), closing)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        ws.stop()
        server.server_close()


if __name__ == '__main__':
    main()
