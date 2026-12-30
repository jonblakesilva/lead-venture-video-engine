"""Get your YouTube numbers without an export file: views, likes and comments for your recent videos.

It reads public numbers only, with a YouTube Data API v3 key (no sign-in to your channel). Each video is
matched to a post made here by the opening words of its title or description, and its numbers are added
to your results the same way an export file is (learn.py import). Nothing is estimated: a number is only
ever what YouTube returned.

Not available this way: how long people watched (retention, watch %). That is private to the channel
owner, so keep using the export file for it: learn.py import export.csv --platform youtube.

The key: paste it in the app (What is working > Get my YouTube numbers), or run
`python scripts/connection.py youtube`, or set YOUTUBE_API_KEY in your environment (that wins). It is
kept in your system keychain or a private file outside this folder, never in the project. docs/CONNECT.md
says how to create one.

Cost: three requests for up to 50 videos, out of the 10,000 a day a key normally gets for free. Answers are kept
for an hour in out/cache/youtube, so pressing the button again within the hour asks YouTube nothing.

Usage:
  python scripts/results_youtube.py --channel @yourhandle        fetch, match, add the numbers. The channel is remembered for the brand
  python scripts/results_youtube.py                              the same, with the channel saved for the active brand
  python scripts/results_youtube.py --brand acme-roofing --channel @acmeroofing
  python scripts/results_youtube.py --channel @yourhandle --dry-run    show what would be matched, add nothing
"""
import argparse, hashlib, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import connection, learn  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
API = 'https://www.googleapis.com/youtube/v3'
CACHE = ROOT / 'out' / 'cache' / 'youtube'
KEEP = 3600  # seconds an answer is reused
CHANNEL_ID = re.compile(r'UC[A-Za-z0-9_-]{22}')
HANDLE = re.compile(r'@?[A-Za-z0-9._-]{3,30}')
KEY_SHAPE = re.compile(r'[A-Za-z0-9_-]{20,200}')
NO_WATCH = 'Watch time and retention are not in these numbers: YouTube only gives them to the channel owner. Add them with the export file.'


class Problem(SystemExit):
    """A stop with one plain sentence. kind: 'key', 'quota', 'channel', 'setup', 'network' or 'other'."""
    def __init__(self, message, kind='other'):
        super().__init__(message)
        self.kind = kind


def parse_channel(text):
    """('id', 'UC...') or ('handle', '@name') from what was typed: a handle, a channel id, or the channel's address."""
    text = str(text or '').strip()
    m = re.search(r'youtube\.com/channel/(UC[A-Za-z0-9_-]{22})', text) or re.search(r'youtube\.com/(@[A-Za-z0-9._-]{3,30})', text)
    text = m.group(1) if m else text
    if CHANNEL_ID.fullmatch(text):
        return 'id', text
    if HANDLE.fullmatch(text):
        return 'handle', '@' + text.lstrip('@')
    raise Problem('That channel does not look right. Use your handle, like @yourname, or the channel ID that starts with UC.', 'channel')


def explain(status, body):
    """YouTube's error answer as (one plain sentence, kind). Nothing from the answer itself is repeated."""
    try:
        err = json.loads(body or b'{}').get('error') or {}
    except ValueError:
        err = {}
    err = err if isinstance(err, dict) else {}
    said = json.dumps(err)
    if status == 400 and re.search(r'API key not valid|keyInvalid|API_KEY_INVALID', said):
        return 'That YouTube key was not accepted. Copy the whole key again from the Google Cloud console and paste it here.', 'key'
    if status in (403, 429) and re.search(r'quotaExceeded|dailyLimitExceeded|rateLimitExceeded|RATE_LIMIT_EXCEEDED|userRateLimitExceeded', said):
        return 'The YouTube key has used up its requests for today. The count starts again at midnight Pacific time. Nothing was added.', 'quota'
    if status == 403 and re.search(r'accessNotConfigured|SERVICE_DISABLED|has not been used in project|is disabled', said):
        return 'YouTube Data API v3 is not turned on for this key. In the Google Cloud console open APIs and Services, Library, find "YouTube Data API v3" and press Enable. Then try again.', 'setup'
    if status == 403 and re.search(r'API_KEY_SERVICE_BLOCKED|API_KEY_HTTP_REFERRER_BLOCKED|API_KEY_IP_ADDRESS_BLOCKED|are blocked', said):
        return 'This key is restricted in a way that blocks this computer. In the Google Cloud console set its API restriction to "YouTube Data API v3" and its application restriction to None.', 'setup'
    if status in (401, 403):
        return 'YouTube did not accept this key for reading video numbers. Check the key and that YouTube Data API v3 is enabled for it.', 'key'
    if status == 404:
        return 'That channel was not found, or it has no public videos.', 'channel'
    return f'YouTube had a problem ({status}). Try again in a minute.', 'other'


def get(path, params, key, cache=None, keep=KEEP, now=None):
    """One read from the YouTube Data API. The answer is kept for an hour, under a name that never holds the key."""
    now = time.time() if now is None else now
    query = urllib.parse.urlencode(sorted(params.items()))
    kept = Path(cache) / (hashlib.sha256(f'{path}?{query}'.encode()).hexdigest()[:24] + '.json') if cache else None
    if kept and kept.is_file() and 0 <= now - kept.stat().st_mtime < keep:
        try:
            return json.loads(kept.read_text(encoding='utf-8'))
        except ValueError:
            pass
    req = urllib.request.Request(f'{API}/{path}?{query}&key={urllib.parse.quote(key, safe="")}', headers={'Accept': 'application/json', 'User-Agent': 'lead-venture-video-engine'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        raise Problem(*explain(e.code, e.read()))
    except urllib.error.URLError:
        raise Problem('YouTube could not be reached. Check the internet connection, then try again.', 'network')
    except (TimeoutError, ValueError):
        raise Problem('The answer from YouTube could not be read. Try again in a minute.', 'network')
    if not isinstance(data, dict):
        raise Problem('The answer from YouTube could not be read. Try again in a minute.', 'network')
    if kept:
        try:
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps(data), encoding='utf-8')
        except OSError:
            pass  # the numbers still work without the saved copy
    return data


def count(stats, name):
    """A count exactly as YouTube gave it, or None when it gave none (likes hidden, comments turned off)."""
    value = stats.get(name) if isinstance(stats, dict) else None
    try:
        return int(value) if value is not None and int(value) >= 0 else None
    except (TypeError, ValueError):
        return None


def seconds(duration):
    m = re.fullmatch(r'P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', str(duration or ''))
    return sum(int(v or 0) * k for v, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else None


def fetch(channel, key, limit=50, cache=CACHE, now=None, keep=KEEP):
    """The channel's most recent uploads, newest first: [{'id', 'title', 'description', 'published', 'seconds', 'views', 'likes', 'comments'}].

    Three kinds of request: the channel (to find its uploads list), the list, then the numbers 50 videos at a time."""
    if not KEY_SHAPE.fullmatch(str(key or '')):
        raise Problem('There is no YouTube key yet. Paste it in the app under What is working, or run: python scripts/connection.py youtube', 'key')
    kind, value = parse_channel(channel)
    found = get('channels', {'part': 'contentDetails', **({'id': value} if kind == 'id' else {'forHandle': value})}, key, cache, keep, now)
    items = found.get('items') or []
    if not items:
        raise Problem(f'No YouTube channel was found for {value}. Check the handle (it is the name after @ on your channel page).', 'channel')
    uploads = (((items[0].get('contentDetails') or {}).get('relatedPlaylists') or {}).get('uploads') or '')
    if not uploads:
        raise Problem('That channel has no public videos yet.', 'channel')
    ids, page = [], ''
    limit = max(1, min(int(limit), 200))
    while len(ids) < limit:
        listing = get('playlistItems', {'part': 'contentDetails', 'playlistId': uploads, 'maxResults': min(50, limit - len(ids)), **({'pageToken': page} if page else {})}, key, cache, keep, now)
        ids += [i['contentDetails']['videoId'] for i in listing.get('items') or [] if isinstance(i, dict) and (i.get('contentDetails') or {}).get('videoId')]
        page = listing.get('nextPageToken') or ''
        if not page or not listing.get('items'):
            break
    ids = list(dict.fromkeys(ids))[:limit]
    videos = []
    for n in range(0, len(ids), 50):
        got = get('videos', {'part': 'statistics,snippet,contentDetails', 'id': ','.join(ids[n:n + 50]), 'maxResults': 50}, key, cache, keep, now)
        for v in got.get('items') or []:
            snippet, stats = v.get('snippet') or {}, v.get('statistics') or {}
            videos.append({'id': str(v.get('id') or ''), 'title': str(snippet.get('title') or ''), 'description': str(snippet.get('description') or ''), 'published': str(snippet.get('publishedAt') or ''),
                           'seconds': seconds((v.get('contentDetails') or {}).get('duration')), 'views': count(stats, 'viewCount'), 'likes': count(stats, 'likeCount'), 'comments': count(stats, 'commentCount')})
    order = {i: n for n, i in enumerate(ids)}
    return sorted(videos, key=lambda v: order.get(v['id'], len(order)))


def record(videos, brand=None, write=True):
    """Match each video to a post made here and add its numbers to that brand's results, exactly as learn.import_csv does.

    Returns {'videos', 'matched', 'added': [rows], 'unmatched': [titles], 'hidden_likes', 'no_views', 'repeats'}."""
    if brand:
        learn.use_brand(brand)
    posts = learn.rows('posts.jsonl')
    added, unmatched, seen, hidden, no_views, repeats = [], [], set(), 0, 0, 0
    for v in videos:
        post = learn.match(v['title'], posts) or learn.match(v['description'], posts)
        if not post:
            unmatched.append(v['title'][:80])
            continue
        if v['views'] is None:  # YouTube gave no view count, so there is nothing true to record
            no_views += 1
            continue
        if (post['run'], post['post']) in seen:  # an older upload of the same post: the newest one is the one counted
            repeats += 1
            continue
        seen.add((post['run'], post['post']))
        hidden += v['likes'] is None or v['comments'] is None
        added.append(learn.clean({'run': post['run'], 'post': post['post'], 'platform': 'youtube', 'views': v['views'],
                                  **({'likes': v['likes']} if v['likes'] is not None else {}), **({'comments': v['comments']} if v['comments'] is not None else {})}))
    if write and added:
        learn.append('results.jsonl', added)
    return {'videos': len(videos), 'matched': len(added), 'added': added, 'unmatched': unmatched, 'hidden_likes': hidden, 'no_views': no_views, 'repeats': repeats}


def summary(out, dry=False):
    """What happened, in plain lines."""
    many = lambda n, word: f'{n} {word}' + ('' if n == 1 else 's')
    lines = [f'Read {many(out["videos"], "video")} from YouTube. {many(out["matched"], "post")} matched' + (' (nothing was added: this was a dry run).' if dry else ' and got fresh numbers.')]
    if out['videos'] and not out['matched']:
        lines.append('None of these videos match a post made here. Posts are recorded when you send a run, and matched by the opening words of the title or description.')
    if out['unmatched'] and out['matched']:
        lines.append(f'{many(len(out["unmatched"]), "video")} did not match a post made here, so they were left out.')
    if out['repeats']:
        lines.append(f'{many(out["repeats"], "older upload")} of a post already counted were left out. The newest upload is the one used.')
    if out['hidden_likes']:
        lines.append(f'{many(out["hidden_likes"], "video")} had likes hidden or comments turned off. YouTube gives no number for those, so they are recorded as 0, the same as an export file without that column.')
    if out['no_views']:
        lines.append(f'{many(out["no_views"], "video")} had no view count from YouTube and were left out.')
    lines.append(NO_WATCH)
    return lines


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument('--channel', help='Your handle (@name), channel ID (UC...) or channel address. Remembered for the brand once it works')
    p.add_argument('--brand', help='Whose channel and results. Default: the active brand')
    p.add_argument('--max', type=int, default=50, help='How many recent videos to read, up to 200. Default: 50')
    p.add_argument('--dry-run', action='store_true', help='Show what matches and add nothing')
    p.add_argument('--fresh', action='store_true', help='Ask YouTube again even if an answer from the last hour is kept')
    p.add_argument('--json', action='store_true', help='Print the outcome as data (used by the app)')
    a = p.parse_args(argv)
    try:
        return work(a)
    except Problem as e:
        if not a.json:
            raise
        print(json.dumps({'error': str(e), 'kind': e.kind}))  # the app reads this to say what went wrong, and whether the key itself was the problem
        return 1


def work(a):
    try:
        import white_label
        brand = a.brand or white_label.active_id()
    except ImportError:
        brand = a.brand or ''
    channel = a.channel or connection.youtube_channel(brand)
    if not channel:
        raise Problem('Say which channel: python scripts/results_youtube.py --channel @yourhandle', 'channel')
    videos = fetch(channel, connection.youtube_key()['key'], a.max, CACHE, keep=0 if a.fresh else KEEP)
    out = record(videos, brand or None, write=not a.dry_run)
    if a.channel and not a.dry_run:
        try:
            connection.save_youtube_channel(parse_channel(a.channel)[1], brand)
        except (OSError, RuntimeError):
            pass
    lines = summary(out, a.dry_run)
    if a.json:
        print(json.dumps({'videos': out['videos'], 'matched': out['matched'], 'unmatched': len(out['unmatched']), 'lines': lines}))
    else:
        print('\n'.join(lines))
        for r in out['added']:
            print(f'  {r["run"]} {r["post"]}: {r["views"]} views, {r["likes"]} likes, {r["comments"]} comments')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
