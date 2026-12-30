"""Save approved posts as drafts in HighLevel's Social Planner. It never publishes or schedules.

Reads content.json from multiply_content.py export. Without --send it only shows what would be
saved. Drafts already sent are remembered next to content.json, so running it twice is safe.

Connect once in the app ("Connect your social planner"), or run `python scripts/connection.py set`,
or set HIGHLEVEL_TOKEN (a Private Integration key), HIGHLEVEL_LOCATION_ID and HIGHLEVEL_USER_ID in your
environment. The environment wins. See docs/CONNECT.md for the permissions the key needs.
Do not put them in a file in this repository.

A post may carry "media_url" (public https link) or "media" (local file, up to 25 MB).

A schedule.json from run.py goes through `plan`. Drafts are the default. With --schedule each post
is scheduled for its date instead, and HighLevel publishes it at that time, so the schedule must be
approved first. A short that was also made in other shapes ("files" in the schedule) goes to each
platform in the shape that suits it: 4:5 for the Facebook feed and LinkedIn, vertical for Reels, TikTok
and YouTube Shorts. Each platform is its own planner post, so each one carries its own file. Choose your accounts once with `accounts --save`.

Usage:
  python scripts/social_drafts.py accounts
  python scripts/social_drafts.py accounts --save instagram="yourhandle" facebook="Your Page"
  python scripts/social_drafts.py accounts --json        (the same list as data, used by the app)
  python scripts/social_drafts.py draft out/content/content.json --account linkedin=ACCOUNT_ID [--send]
  python scripts/social_drafts.py plan out/runs/NAME/schedule.json [--send] [--schedule]
"""
import re, argparse, datetime, hashlib, json, mimetypes, os, urllib.error, urllib.parse, urllib.request, uuid
from zoneinfo import ZoneInfo
from pathlib import Path

from export_platforms import best_file

BASE = 'https://services.leadconnectorhq.com'
VERSION = '2021-07-28'
MAX_UPLOAD = 500 * 1024 * 1024
ACCOUNTS = Path(__file__).resolve().parents[1] / 'social.accounts.json'
NEEDS_VIDEO = {'tiktok', 'youtube'}
VIDEO_ONLY_REEL = {'tiktok', 'youtube'}


KEYS = {'HIGHLEVEL_TOKEN': 'token', 'HIGHLEVEL_LOCATION_ID': 'location', 'HIGHLEVEL_USER_ID': 'user'}
OWNER = None  # the brand that owns a connection saved before brands were kept apart. None: worked out from this project folder
BRAND = None  # whose saved connection and accounts to use. None is the active brand. `plan` sets it to the brand the run was made for.


class Refused(SystemExit):
    """A stop with a plain message. status is the HTTP code when the planner answered, else None."""
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def env(name):
    """A setting from the environment, or from the connection saved by the app (scripts/connection.py)."""
    value = os.environ.get(name, '').strip()
    if not value and name in KEYS:
        try:
            import connection
            value = connection.load(brand=BRAND or None, owner=OWNER if BRAND else None)[KEYS[name]]
        except Exception:
            value = ''
    if not value:
        raise SystemExit(f'Set {name} in your environment first, or open the app and use "Connect" (see docs/CONNECT.md)')
    return value


def call(method, path, body=None, content_type='application/json', base=BASE, token=None, timeout=120):
    """One request to the planner. token is only given when a key is being checked before it is saved."""
    req = urllib.request.Request(base + path, data=body, method=method, headers={
        'Authorization': 'Bearer ' + (token or env('HIGHLEVEL_TOKEN')), 'Version': VERSION, 'Accept': 'application/json', 'Content-Type': content_type, 'User-Agent': 'lead-venture-video-engine'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        raise Refused(f'HighLevel refused the request ({e.code}): {e.read().decode(errors="replace")[:300]}', e.code)
    except urllib.error.URLError as e:
        raise Refused(f'Could not reach HighLevel: {e.reason}')
    except (TimeoutError, ValueError) as e:
        raise Refused(f'Could not read the answer from HighLevel: {type(e).__name__}')


PROBLEMS = {
    400: 'That Location ID does not look right. It is the part after /location/ in the address of your sub-account.',
    401: 'That key was not accepted. Copy the whole key again and paste it here.',
    403: 'That key cannot see this location: check the Location ID and that the key has the permissions listed.',
    404: 'That location was not found. Check the Location ID.',
    422: 'That Location ID does not look right. It is the part after /location/ in the address of your sub-account.',
    429: 'Too many tries in a short time. Wait a minute, then try again.',
}


def plain_problem(e):
    """A Refused as one plain sentence, with nothing from the answer itself in it."""
    status = getattr(e, 'status', None)
    if status is None:
        return 'Your social planner could not be reached. Check the internet connection, then try again.'
    return PROBLEMS.get(status) or f'Your social planner had a problem ({status}). Try again in a minute.'


def check_connection(token, location):
    """Ask for the location with this key. Returns the location's name. Read only. Raises Refused with a plain message."""
    try:
        r = call('GET', f'/locations/{urllib.parse.quote(str(location), safe="")}', token=token, timeout=30)
    except Refused as e:
        raise Refused(plain_problem(e), e.status)
    place = r.get('location') if isinstance(r.get('location'), dict) else r
    return str(place.get('name') or place.get('businessName') or (place.get('business') or {}).get('name') or '')[:120] if isinstance(place, dict) else ''


def team_users(location, token=None):
    """The people in this location, so the owner can pick who posts go out as: [{'id', 'name', 'email'}]. Read only."""
    try:
        r = call('GET', '/users/?locationId=' + urllib.parse.quote(str(location), safe=''), token=token, timeout=30)
    except Refused as e:
        if e.status in (401, 403):
            raise Refused('The key works, but it cannot list your team. Add the "View Users" permission (users.readonly) to the key, then try again.', e.status)
        raise Refused(plain_problem(e), e.status)
    out = []
    for u in r.get('users') or [] if isinstance(r, dict) else []:
        if isinstance(u, dict) and u.get('id') and not u.get('deleted'):
            name = str(u.get('name') or ' '.join(str(u.get(k) or '') for k in ('firstName', 'lastName')).strip() or u.get('email') or 'No name')
            out.append({'id': str(u['id']), 'name': name[:120], 'email': str(u.get('email') or '')[:200]})
    return out


def upload(path, base=BASE):
    path = Path(path)
    if not path.is_file():
        raise SystemExit(f'Media file not found: {path}')
    if path.stat().st_size > MAX_UPLOAD:
        raise SystemExit(f'{path.name} is over the 500 MB upload limit. Host it and use media_url, or attach it in the planner.')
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


def utc(when, timezone):
    """A local date and time as the UTC stamp HighLevel expects."""
    local = datetime.datetime.fromisoformat(when).replace(tzinfo=ZoneInfo(timezone))
    return local.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')


def words_for(post, platform):
    """(text, title) for one platform: the words written for it in the post's "texts", else the post's one "text" and "title".

    A schedule made before captions were written per platform has no "texts", so it sends what it always sent.
    """
    texts = post.get('texts') if isinstance(post.get('texts'), dict) else {}
    own = texts.get(platform) if isinstance(texts.get(platform), dict) else {}
    pick = lambda key: own[key] if isinstance(own.get(key), str) and own[key].strip() else post.get(key) or ''
    return pick('text'), pick('title')


# ---- what one platform needs beyond the words and the file (stories, Pinterest)
# From HighLevel's Create Post reference and its Social Planner limits page (links in docs/CONNECT.md and the tests):
#   type "story" is a 24-hour story on Instagram and Facebook, set at the top and inside instagramPostDetails / facebookPostDetails.
#   A story has no caption. Instagram Stories take JPEG pictures only (8 MB), or MP4/MOV video.
#   A pin goes in pinterestPostDetails: title (100), link (2048) and pinterestBoards [{accountId, boards: [board id]}], up to 25 boards.
#   A pin is one picture or one video, and a board must be chosen.
STORY_PLATFORMS = ('instagram', 'facebook')
STORY_VIDEO = ('video/mp4', 'video/quicktime')
PIN_TITLE, PIN_LINK, PIN_BOARDS = 100, 2048, 25
PIN_PICTURE = ('image/jpeg', 'image/png')
WHY_NOT = {}  # (post id, platform) -> the plain reason post_payload left that post out, for the list of skipped posts


def why_not(post_id, platform):
    """The reason the last post_payload call left this post out for this platform, or ''."""
    return WHY_NOT.get((post_id, platform), '')


def pinterest_board_ids(post):
    """Board ids for a pin: the post's own "pinterest_boards", else the brand's saved "pinterest_board" (social.accounts.json, commas between several)."""
    own = post.get('pinterest_boards') or post.get('pinterest_board') or ''
    if not own:
        try:
            import white_label
            own = white_label.accounts(BRAND, ACCOUNTS, Path(ACCOUNTS).parent).get('pinterest_board', '')
        except Exception:
            own = ''
    parts = own if isinstance(own, (list, tuple)) else str(own).split(',')
    return list(dict.fromkeys(str(x).strip() for x in parts if str(x).strip()))


def pinterest_boards(location=None, account=None):
    """Boards the planner shows for the connected Pinterest account(s): [{'id', 'name', 'account'}]. Read only.

    NOT CONFIRMED: HighLevel's reference says board ids come "from connected account details" but shows no board field
    in the accounts list, and names no endpoint that lists boards. This reads the same accounts list the app already
    asks for and returns whatever boards it finds there. An empty list means the planner did not give any: ask for the id.
    """
    r = call('GET', f'/social-media-posting/{location or env("HIGHLEVEL_LOCATION_ID")}/accounts')
    out = []
    for x in (r.get('results') or r).get('accounts') or []:
        if not isinstance(x, dict) or str(x.get('platform') or '').lower() != 'pinterest' or (account and str(x.get('id')) != str(account)):
            continue
        meta = x.get('meta') if isinstance(x.get('meta'), dict) else {}
        for b in [b for src in (x.get('boards'), meta.get('boards')) if isinstance(src, list) for b in src]:
            if isinstance(b, dict) and (b.get('id') or b.get('boardId')):
                out.append({'id': str(b.get('id') or b.get('boardId')), 'name': str(b.get('name') or '')[:120], 'account': str(x.get('id') or '')})
    return out


def story_media(media):
    """The same files, with story-NN.png swapped for the story-NN.jpg saved beside it (cards.mjs --stories writes both)."""
    out = []
    for m in media or []:
        twin = Path(str(m['url'])).with_suffix('.jpg')
        out.append({**m, 'url': str(twin), 'type': 'image/jpeg'} if m.get('type') == 'image/png' and twin.is_file() else m)
    return out


def brand_url():
    """The brand's website as an https link, for a pin to point at."""
    try:
        url = str(json.loads((Path(__file__).resolve().parents[1] / 'brand.config.json').read_text()).get('url') or '').strip()
    except (OSError, ValueError):
        return ''
    return url if url.startswith('https://') else ('https://' + url.split('://')[-1] if url else '')


def tracked(link, campaign=None):
    """Add tracking to a pin's link so clicks show up as coming from Pinterest. A link that already has tracking is left alone."""
    if not link.startswith('https://') or 'utm_source=' in link:
        return link
    name = re.sub(r'[^a-z0-9]+', '-', str(campaign or 'video-posts').lower()).strip('-') or 'video-posts'
    return link + ('&' if '?' in link else '?') + f'utm_source=pinterest&utm_medium=social&utm_campaign={name}'


def platform_details(platform, post, kind, account=None, media=None):
    """Fields to lay over a post's body for a story or a pin: {} when the platform needs nothing more.

    kind is the post's kind in the schedule (short, long, quote, carousel, story). media is the body's list of {url, type}.
    Only what HighLevel's reference states is built. Anything else stops with a Refused that says what is missing.
    """
    media = list(media or [])
    kinds = [str(m.get('type') or '') for m in media]
    if kind == 'story':
        if platform not in STORY_PLATFORMS:
            raise Refused(f'Stories go to Instagram and Facebook only, not {platform}.')
        media = story_media(media)[:1]
        kinds = [str(m.get('type') or '') for m in media]
        if not media:
            raise Refused('A story needs a picture or a video.')
        if platform == 'instagram' and kinds[0] != 'image/jpeg' and kinds[0] not in STORY_VIDEO:
            raise Refused('Instagram Stories take JPEG pictures only. Make the cards again with stories turned on: that saves story-NN.jpg beside each story-NN.png.')
        if kinds[0] not in ('image/jpeg', 'image/png', *STORY_VIDEO):
            raise Refused('A story is a JPEG or PNG picture, or an MP4 or MOV video.')
        # A story has no caption, so no words are sent with it.
        return {'type': 'story', 'summary': '', 'media': media, platform + 'PostDetails': {'type': 'story'}}
    if platform == 'pinterest':
        if not media or kinds[0] not in PIN_PICTURE:
            raise Refused('Pinterest is set up for picture pins only (JPEG or PNG). Video pins are not turned on: how the planner wants their cover picture is not confirmed.')
        # A board is optional. Pins published from this planner without one go to the account's default board
        # (seen on real published pins, which carry only a title and a link, or no details at all).
        boards = pinterest_board_ids(post)
        if len(boards) > PIN_BOARDS:
            raise Refused(f'Pinterest takes up to {PIN_BOARDS} boards for one pin. {len(boards)} are chosen.')
        text, title = words_for(post, platform)
        pin = {'title': ' '.join((title or text).split())[:PIN_TITLE]}
        if boards and account:
            pin['pinterestBoards'] = [{'accountId': account, 'boards': boards}]
        link = tracked(str(post.get('link') or brand_url() or '').strip(), post.get('campaign'))
        if link.startswith('https://') and len(link) <= PIN_LINK:
            pin['link'] = link
        # One picture per pin: a carousel goes up as its first page.
        return {'type': 'post', 'media': media[:1], 'pinterestPostDetails': pin}
    return {}


def post_payload(post, platform, account, user, media, when=None):
    """One HighLevel post for one platform. media is a list of {url, type}. Returns None when the platform cannot take it."""
    text, title = words_for(post, platform)
    video = bool(media) and media[0]['type'].startswith('video/')
    if (platform == 'instagram' and not media) or (platform in NEEDS_VIDEO and not video):
        return None
    short = video and post.get('video') != 'long'
    body = {'accountIds': [account], 'summary': text, 'status': 'scheduled' if when else 'draft', 'userId': user, 'type': 'reel' if short else 'post', 'media': media[:1] if video or platform == 'google' else media}
    if when:
        body['scheduleDate'] = when
    if platform in ('instagram', 'facebook'):
        body[platform + 'PostDetails'] = {'type': body['type']}
    elif platform == 'youtube':
        body['youtubePostDetails'] = {'type': 'short' if short else 'video', 'title': (title or text)[:100], 'privacyLevel': 'public'}
    elif platform == 'tiktok':
        body['tiktokPostDetails'] = {'privacyLevel': 'PUBLIC_TO_EVERYONE', 'enableComment': True, 'enableDuet': True, 'enableStitch': True, 'videoDisclosure': False}
    elif platform == 'google':
        body['gmbPostDetails'] = {'gmbEventType': 'STANDARD'}
    # Stories and pins: what the platform needs on top (platform_details). A missing piece leaves the post out, with the reason kept in WHY_NOT.
    WHY_NOT.pop((post.get('id'), platform), None)
    try:
        body.update(platform_details(platform, post, post.get('kind'), account, body['media']))
    except Refused as e:
        WHY_NOT[(post.get('id'), platform)] = str(e)
        return None
    return body


def media_for(post, platform):
    """(shape, [files]) one platform gets for a post, as paths relative to the run folder.

    A short made in several shapes carries "files": {shape: path}. The platform takes the best shape that was made
    (export_platforms.BEST_SHAPE). Anything else, and any platform with no preference, gets the post's own media.
    """
    files = post.get('files') if isinstance(post.get('files'), dict) else {}
    shape, path = best_file(platform, files)
    if path:
        return shape, [path]
    media = list(post.get('media', []))
    return next((k for k, v in files.items() if [v] == media), None), media


def plan_items(schedule, accounts, user, folder, scheduled=False, now=None):
    """Every (post, platform) to send, with local media paths still to upload. Returns (items, skipped).

    Each item is one planner post for one account, so platforms that take different shapes of a short need no
    splitting: each already has its own media. A file used by several platforms is uploaded once (send_plan).
    """
    now = now or datetime.datetime.now(datetime.timezone.utc)
    items, skipped = [], []
    for post in schedule.get('posts', []):
        # No words at all, for any platform: nothing to send. Otherwise each platform gets its own words, or the one text.
        if post.get('include') is False or not any(str(words_for(post, p)[0]).strip() for p in [None, *post.get('platforms', [])]):
            continue
        names = [Path(m).name for m in post.get('media', [])]
        choice = {platform: media_for(post, platform) for platform in post.get('platforms', [])}
        for f in dict.fromkeys(Path(folder) / m for m in [*post.get('media', []), *(m for _, media in choice.values() for m in media)]):
            if not f.is_file():
                raise SystemExit(f'{post["id"]}: media file is missing: {f}')
        when = utc(post['when'], schedule.get('timezone', 'UTC')) if scheduled else None
        if when and datetime.datetime.fromisoformat(when.replace('Z', '+00:00')) < now + datetime.timedelta(minutes=5):
            raise SystemExit(f'{post["id"]} is dated {post["when"]}, which has passed. Change the date, then try again. Nothing was sent.')
        for platform in post.get('platforms', []):
            if platform not in accounts:
                skipped.append(f'{post["id"]}: no account chosen for {platform}')
                continue
            if not str(words_for(post, platform)[0]).strip():
                skipped.append(f'{post["id"]}: no words written for {platform}')
                continue
            shape, media = choice[platform]
            files = [Path(folder) / m for m in media]
            types = [{'url': str(f), 'type': mimetypes.guess_type(f.name)[0] or ''} for f in files]
            body = post_payload(post, platform, accounts[platform], user, types, when)
            if body is None:
                skipped.append(f'{post["id"]}: ' + (why_not(post['id'], platform) or f'{platform} cannot take this kind of post'))
                continue
            # The key names the post's own media, not the shape picked: adding a shape later never sends a platform its post twice.
            key = hashlib.sha256(json.dumps([post['id'], platform, body['summary'], body['status'], when, names], sort_keys=True).encode()).hexdigest()[:16]
            items.append({'post': post['id'], 'platform': platform, 'payload': body, 'when': post.get('when'), 'key': key, 'shape': shape, **cover_for(post, platform, folder, files)})
    return items, skipped


COVER_ON = ('instagram', 'facebook')  # the planner takes one cover per video; these two are known to show it


def cover_for(post, platform, folder, files):
    """The cover picture to send with a video post, when the run made one and the platform shows it."""
    cover = post.get('cover')
    if not cover or platform not in COVER_ON or post.get('kind') == 'story' or not files or files[0].suffix.lower() not in ('.mp4', '.mov'):
        return {}
    path = Path(folder) / cover
    return {'cover': str(path)} if path.is_file() and path.suffix.lower() in ('.jpg', '.jpeg', '.png') and path.stat().st_size <= 2_000_000 else {}


def send_plan(items, location, ledger, base=BASE):
    ledger = Path(ledger)
    done = json.loads(ledger.read_text()) if ledger.exists() else {}
    uploads, saved = done.setdefault('uploads', {}), 0
    for it in items:
        if it['key'] in done:
            print(f'{it["post"]} ({it["platform"]}): already sent, skipped')
            continue
        body = json.loads(json.dumps(it['payload']))
        for m in body['media']:
            f = Path(m['url'])
            mark = f'{f}:{f.stat().st_size}:{int(f.stat().st_mtime)}'
            if mark not in uploads:
                uploads[mark] = upload(f, base)
                ledger.write_text(json.dumps(done, indent=2))
            m['url'] = uploads[mark]
        if it.get('cover') and body['media']:
            f = Path(it['cover'])
            mark = f'{f}:{f.stat().st_size}:{int(f.stat().st_mtime)}'
            if mark not in uploads:
                uploads[mark] = upload(f, base)
                ledger.write_text(json.dumps(done, indent=2))
            body['media'][0]['thumbnail'] = uploads[mark]
        r = call('POST', f'/social-media-posting/{location}/posts', json.dumps(body).encode(), base=base)
        post = (r.get('results') or {}).get('post') or r.get('post') or {}
        done[it['key']] = {'post': it['post'], 'platform': it['platform'], 'status': body['status'], 'id': post.get('_id') or post.get('id')}
        ledger.write_text(json.dumps(done, indent=2))  # after every post, so a crash never causes a duplicate
        saved += 1
        print(f'{it["post"]} ({it["platform"]}): {"scheduled for " + it["when"] if body["status"] == "scheduled" else "draft saved"}' + (f', {it["shape"]} file' if it.get('shape') else ''))
    return saved


def chosen_accounts(pairs, file=ACCOUNTS, brand=None):
    """The accounts saved for one brand (default: the active brand), plus any given as platform=ID."""
    if any('=' not in x for x in pairs):
        raise SystemExit('Accounts look like linkedin=ACCOUNT_ID')
    import white_label
    saved = white_label.accounts(brand, file, Path(file).parent)  # never another brand's accounts
    return {**saved, **{k.lower(): v for k, v in (x.split('=', 1) for x in pairs)}}


def brand_guard(schedule_file, pairs=(), sending=False, file=None):
    """The brand a run was made for, and its accounts. With sending=True this refuses, naming the brand, when that brand
    has no connection or no accounts, or when the connection in use belongs to another brand."""
    global BRAND, OWNER
    import connection, white_label
    file = Path(file or ACCOUNTS)
    root = file.parent
    OWNER = white_label.owner(root)
    try:
        BRAND = white_label.run_brand(Path(schedule_file).parent) or white_label.owner(root)  # a run from before brands were kept apart
    except ValueError as e:
        raise SystemExit(str(e))
    accounts = chosen_accounts(list(pairs), file, BRAND)
    if sending:
        white_label.send_check(BRAND, connection.load(brand=BRAND, owner=white_label.owner(root)), accounts, root)
    return BRAND, accounts


def connected_accounts(location=None):
    """The accounts connected in the planner, as data: [{'platform', 'name', 'id'}]."""
    r = call('GET', f'/social-media-posting/{location or env("HIGHLEVEL_LOCATION_ID")}/accounts')
    found = (r.get('results') or r).get('accounts') or []
    # Leave out accounts that can no longer post, and say page or profile so same-named accounts can be told apart.
    live = [x for x in found if isinstance(x, dict) and x.get('id') and not x.get('isExpired') and not x.get('deleted') and x.get('active', True)]
    return [{'platform': str(x.get('platform') or '').lower(), 'name': str(x.get('name') or '') + (f' ({x["type"]})' if x.get('type') in ('page', 'profile') and sum(y.get('platform') == x.get('platform') for y in live) > 1 else ''), 'id': str(x['id'])} for x in live]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    acc = sub.add_parser('accounts'); acc.add_argument('--save', nargs='+', metavar='PLATFORM=NAME', help='Remember which account to use for each platform, by its name'); acc.add_argument('--json', action='store_true', help='Print the list as JSON')
    acc.add_argument('--brand', help='Which brand these accounts are for. Default: the active brand')
    pl = sub.add_parser('plan'); pl.add_argument('schedule'); pl.add_argument('--account', action='append', default=[], metavar='PLATFORM=ID'); pl.add_argument('--send', action='store_true'); pl.add_argument('--schedule', dest='scheduled', action='store_true', help='Schedule each post for its date instead of saving drafts')
    d = sub.add_parser('draft'); d.add_argument('content'); d.add_argument('--account', action='append', default=[], metavar='PLATFORM=ID'); d.add_argument('--send', action='store_true')
    a = p.parse_args(argv)
    global BRAND, OWNER
    BRAND = OWNER = None  # each command starts from the active brand
    if a.cmd == 'accounts':
        BRAND = a.brand or os.environ.get('LVVE_BRAND', '').strip() or None
        found = connected_accounts()
        if a.json:
            print(json.dumps(found))
        else:
            for x in found:
                print(f'{x["platform"]}\t{x["name"]}\t{x["id"]}')
        if a.save:
            picked = {}
            for platform, name in (x.split('=', 1) for x in a.save):
                match = [x for x in found if x['platform'] == platform.lower() and name.lower() in (x['name'].lower(), re.sub(r' \((page|profile)\)$', '', x['name'].lower()))]
                if len(match) != 1:
                    raise SystemExit(f'Expected one {platform} account named "{name}", found {len(match)}. Nothing was saved.')
                picked[platform.lower()] = match[0]['id']
            import white_label
            white_label.save_accounts(picked, BRAND, ACCOUNTS, ACCOUNTS.parent)  # this brand's only; a computer with one brand keeps the flat file
            if not a.json:
                print(f'Saved {len(picked)} accounts to {ACCOUNTS.name}')
        return
    if a.cmd == 'plan':
        schedule = json.loads(Path(a.schedule).read_text(encoding='utf-8'))
        # A quick preview (run.py --preview) is half size on purpose. It is never sent, whatever "approved" says.
        if a.send and (schedule.get('preview') or any(str(m).startswith('preview/') for p in schedule.get('posts', []) for m in p.get('media') or [])):
            raise SystemExit('This is a quick preview, not the final version. Make the final version first, then review and approve it.')
        if a.send and schedule.get('approved') is not True:
            raise SystemExit('The schedule is not approved. Review index.html, then set "approved": true.')
        made_for, accounts = brand_guard(a.schedule, a.account, sending=a.send)  # the run's own brand, never whichever is active now
        items, skipped = plan_items(schedule, accounts, env('HIGHLEVEL_USER_ID') if a.send else 'preview', Path(a.schedule).parent, a.scheduled)
        print('\n'.join(skipped))
        if not a.send:
            for it in items:
                print(f'{it["when"] or ""}  {it["platform"]:<10} {it["post"]:<12} {len(it["payload"]["media"])} file(s){" [" + it["shape"] + "]" if it.get("shape") else ""}  {it["payload"]["summary"][:70]}')
            print(f'{len(items)} post(s) ready as {"scheduled posts" if a.scheduled else "drafts"}. Nothing was sent. Add --send to save them.')
            return
        n = send_plan(items, env('HIGHLEVEL_LOCATION_ID'), Path(a.schedule).with_name('social-drafts.json'))
        print(f'{n} post(s) {"scheduled" if a.scheduled else "saved as drafts"}. Check them in the Social Planner.')
        try:  # remember what went out, so results can be matched to it later (learn.py)
            import learn
            learn.log(Path(a.schedule).parent)
        except Exception as e:
            print(f'Could not record the posts for learning: {e}')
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
