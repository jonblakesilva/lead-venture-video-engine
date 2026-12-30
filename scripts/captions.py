"""Post text written for each platform, using only what the speaker said.

  for_platforms(text, platforms, kind, brand, hook=None) -> {platform: {'text': ..., 'title': ...}}

`text` is the transcript of the clip (or the sentences on the cards). Every sentence in the result is one of
its sentences, word for word and in the order it was said, plus one fixed line from brand.config.json
(handle, url or cta_slide). Nothing is written, reworded or added: no claims, no hashtags, no emojis.

The only changes ever made to his words:
  - a caption never opens on a dangling And, But or So (the word is dropped and the next one capitalised)
  - a caption never ends on a line that sets up something it does not show ("Here's what you get."),
    on a question whose answer was cut, on a line whose punchline was cut, or part way through a list
  - a title loses its last full stop, and one too long for the platform is cut back to a whole clause
  - a sentence that names the social planner, or carries a hashtag, is left out

The same input always gives the same output. A person still reads every caption on the review page.

  python scripts/captions.py schedule.json [out.json]     write the captions again for a saved schedule
"""
import json, re, sys
from pathlib import Path

# The most each platform takes. Instagram 2,200. TikTok takes more now, 2,200 is the safe number. YouTube: title 100,
# description 5,000. LinkedIn 3,000. Google Business Profile 1,500. Pinterest: title 100, description 500 (the older,
# lower limit). Facebook takes far more than anyone should post, so it is capped where the app caps every post.
LIMITS = {
    'instagram': {'text': 2200},
    'facebook': {'text': 5000},
    'tiktok': {'text': 2200},
    'youtube': {'text': 5000, 'title': 100},
    'linkedin': {'text': 3000},
    'google': {'text': 1500},
    'pinterest': {'text': 500, 'title': 100},
}
# What the captions are written to where shorter reads better than the most allowed.
AIM = {'tiktok': {'text': 150}, 'google': {'text': 300}, 'youtube': {'title': 90}}
PLATFORMS = tuple(LIMITS)

ABBREVIATION = re.compile(r'(?:\b(?:Mr|Mrs|Ms|Dr|St|Jr|Sr|vs|etc|Inc|Co|Ltd|approx)|\b[A-Z])\.$')
PLANNER = re.compile(r'\b(?:go\s*high\s*level|high\s*level|ghl|lead\s*connector)\b', re.I)
HASHTAG = re.compile(r'(?<!\w)#[A-Za-z_]')
EMOJI = re.compile('[\U0001F000-\U0001FAFF\U0001F1E6-\U0001F1FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]')
OPENER = re.compile(r'^(And|But|So)\b,?\s+(?!(?:many|much|far|long|few|little|that)\b)(?=\S)', re.I)
# A line that promises something the next lines deliver. On its own at the end it is dropped.
SETUP = re.compile(r"""(?ix)
    :$
  | ^(?:and\s+|so\s+|now,?\s+|ok(?:ay)?,?\s+)?(?:here's|here\s+is|here\s+are|these\s+are|this\s+is\s+(?:what|how|why)|let\s+me\s+(?:tell|show|explain|walk|break)
      |let's\s+(?:look|break|walk|talk)|think\s+about\s+(?:everything|what|it\s+this\s+way)|picture\s+this|check\s+this\s+out)\b
  | \b(?:one|two|three|four|five|six|seven|eight|nine|ten|\d+|a\s+few|a\s+couple(?:\s+of)?|several)\s+(?:\w+\s+)?
      (?:things?|reasons?|ways?|steps?|parts?|rules?|questions?|tips?|mistakes?|options?)[.!]?$
""")
# A thought the speaker turns round in his next line. Dropped only when that next line did not fit.
TURN = re.compile(r"^(?:now,?\s+)?(?:you'd\s+think|you\s+would\s+think|you\s+(?:might|may)\s+(?:think|be\s+thinking)|maybe\s+you're\s+thinking|you're\s+probably\s+thinking|(?:most|a\s+lot\s+of|some)\s+people\s+(?:think|say))\b", re.I)
ORDINAL = re.compile(r'^(?:(?:first|second|third|fourth|fifth)(?:ly)?(?:,|\s+of\s+all\b|\s+off\b)|(?:number|step)\s+(?:one|two|three|four|five|\d)\b)', re.I)
NEW_TOPIC = re.compile(r'^now,\s', re.I)
CLOSER = re.compile(r'^(?:and|all|finally|last|lastly|plus)\b', re.I)
SUBORDINATE = r'until|because|when|while|before|after|unless|which|if|since|although|once'
BOUNDARY = re.compile(r'[;:](?=\s)|\s[—–-]\s|,?\s(?=(?:and|but|so|or)\s+(?:you|we|i|they|it|he|she|there|it\'s|that\'s|we\'ll|you\'ll|i\'ll|you\'re|we\'re|they\'re)\b)|,?\s(?=(?:%s)\b)' % SUBORDINATE, re.I)
LEFT_HANGING = re.compile(r"\b(?:a|an|the|to|of|and|or|but|so|your|our|my|his|her|their|in|on|at|for|with|is|are|was|were|be|that|this|these|those|it's|you|we|i|they|it|from|by|as|into|than|then|not|don't|can't|won't|will|can|just|very|%s)$" % SUBORDINATE, re.I)


def sentences(text):
    """The full sentences of a transcript, in order. A last piece with no full stop is a cut-off thought and is left out."""
    parts = []
    for piece in re.split(r'(?<=[.!?])(?<!\.\.)["\')\]]?\s+', EMOJI.sub('', str(text or '')).strip()):
        piece = ' '.join(piece.split())
        if not piece:
            continue
        if parts and ABBREVIATION.search(parts[-1]):
            parts[-1] += ' ' + piece
        else:
            parts.append(piece)
    if len(parts) > 1 and not re.search(r'[.!?]["\')\]]?$', parts[-1]):
        parts.pop()
    return parts


def usable(sentence):
    return not PLANNER.search(sentence) and not HASHTAG.search(sentence)


def opener(sentence):
    """The sentence without a dangling And, But or So in front. Everything else is as he said it."""
    while True:
        m = OPENER.match(sentence)
        if not m:
            return sentence
        sentence = sentence[m.end():]
        sentence = sentence[:1].upper() + sentence[1:]


def clip(sentence, limit):
    """A sentence that fits the limit. Too long, it is cut back to a whole clause, never part way through a word or on a hanging one."""
    s = sentence.strip()
    if len(s) <= limit:
        return s
    starts_under = re.match(r'(?:%s)\b' % SUBORDINATE, s, re.I)
    ends = [m.start() for m in BOUNDARY.finditer(s) if m.start() <= limit]
    good = [e for e in ends if len(s[:e].split()) >= 4 and not LEFT_HANGING.search(s[:e].rstrip(' ,;:—–-')) and not starts_under]
    if good:
        return s[:good[-1]].rstrip(' ,;:—–-')
    out = s[:limit + 1].rsplit(' ', 1)[0].rstrip(' ,;:—–-')
    while LEFT_HANGING.search(out) and ' ' in out:
        out = out.rsplit(' ', 1)[0].rstrip(' ,;:—–-')
    return out


def headline(sentence, limit=90):
    """A title from one sentence: no full stop at the end, nothing added, cut to a whole clause when it is too long."""
    s = opener(sentence.strip())
    s = s[:-1] if s.endswith('.') and not s.endswith('..') else s
    return clip(s, limit)


def _list_spans(seq):
    """(first, last) index pairs of lists in the sentences: "First, ... Second, ... Third, ..." and a set-up line with its items."""
    spans = []
    marks = [i for i, s in enumerate(seq) if ORDINAL.match(s)]
    for a, b in zip(marks, marks[1:]):
        if b - a <= 4:
            if spans and spans[-1][1] == a:
                spans[-1] = (spans[-1][0], b)
            else:
                spans.append((a, b))
    for i, s in enumerate(seq):
        if SETUP.search(s):
            close = next((j for j in range(i + 2, min(i + 7, len(seq))) if CLOSER.match(seq[j])), None)
            if close is not None:
                spans.append((i, close))
    return spans


def _needs_next(sentence):
    """True for a line that only works with the one after it: a question, a thought he is about to turn round, a new topic."""
    return bool(sentence.endswith('?') or NEW_TOPIC.match(sentence) or (TURN.match(sentence) and not re.search(r'\bbut\b', sentence, re.I)))


def _leans_back(sentence):
    """True for a line that finishes the one before it: a short punchline ("We don't.") or the other half of a comparison ("The one we built...")."""
    return len(sentence.split()) <= 4 or bool(re.match(r'the\s+(?:new\s+)?ones?\b', sentence, re.I))


def settle(seq, n):
    """How many of the first n sentences to keep so the text ends on a finished thought. Always at least one."""
    spans = _list_spans(seq)
    while n > 1:
        last, more = seq[n - 1], n < len(seq)
        if SETUP.search(last) or (more and (_needs_next(last) or _leans_back(seq[n]))):
            n -= 1
            continue
        inside = [a for a, b in spans if a < n <= b]
        if inside:
            n = max(1, min(inside))
            continue
        break
    return n


def paragraphs(seq, lead_alone=False, pair=140):
    """Short paragraphs of one or two sentences, with a blank line between them."""
    out, i = ([seq[0]], 1) if lead_alone and seq else ([], 0)
    while i < len(seq):
        # Two short sentences share a paragraph, unless the second one starts a new thought.
        if i + 1 < len(seq) and len(seq[i]) + len(seq[i + 1]) + 1 <= pair and not _needs_next(seq[i + 1]) and not SETUP.search(seq[i + 1]):
            out.append(seq[i] + ' ' + seq[i + 1]); i += 2
        else:
            out.append(seq[i]); i += 1
    return '\n\n'.join(out)


def brand_lines(brand):
    """The fixed lines a caption may end on, from brand.config.json. A missing field gives no line."""
    def clean(value):
        value = ' '.join(EMOJI.sub('', str(value or '')).split())
        return '' if PLANNER.search(value) or HASHTAG.search(value) else value
    brand = brand if isinstance(brand, dict) else {}
    handle, url, cta = clean(brand.get('handle')), clean(brand.get('url')), clean(brand.get('cta_slide'))
    if handle and not handle.startswith('@'):
        handle = '@' + handle
    if url and not re.match(r'https?://', url, re.I):
        url = 'https://' + url
    return {'follow': f'Follow {handle} for more.' if handle else '', 'site': f'See more at {url}' if url else '', 'cta': cta}


def _fit(seq, most, limit, layout, tail='', gap='\n\n'):
    """The longest text of up to `most` sentences that ends well and fits the limit with its brand line."""
    end = gap + tail if tail else ''
    while True:
        n = min(most, len(seq))
        while True:
            n = settle(seq, n)
            text = layout(seq[:n]) + end
            if len(text) <= limit or n == 1:
                break
            n -= 1
        # "Here's what you get." with nothing after it says nothing. Start one sentence later when there is one.
        if n == 1 and len(seq) > 1 and SETUP.search(seq[0]):
            seq = [opener(seq[1]), *seq[2:]]
            continue
        break
    if len(text) > limit:  # one sentence longer than the platform takes: keep its first whole clause
        text = clip(seq[0].rstrip('.!?'), limit - len(end) - 1) + '.' + end
    return text


def for_platforms(text, platforms, kind, brand, hook=None):
    """The words for one post on each platform. kind is short, long, quote, carousel or story."""
    seq = [s for s in sentences(text) if usable(s)]
    if not seq:
        return {p: {'text': ' '.join(str(text or '').split())} for p in platforms}
    # The hook only counts when it is one of his sentences. The caption then starts there.
    if hook:
        wanted = ' '.join(str(hook).split()).rstrip('.!?').lower()
        at = next((i for i, s in enumerate(seq) if s.rstrip('.!?').lower() == wanted), 0)
        seq = seq[at:]
    seq = [opener(seq[0]), *seq[1:]]
    lines = brand_lines(brand)
    flat = ' '.join
    quote, long_video = kind == 'quote', kind == 'long'
    body = 2 if quote else 4          # sentences after the hook line
    out = {}
    for p in platforms:
        limit = (AIM.get(p) or {}).get('text') or (LIMITS.get(p) or {}).get('text') or 2200
        if kind == 'story':
            out[p] = {'text': clip(seq[0], limit)}
            continue
        if p == 'instagram':
            words = _fit(seq, 1 + body, limit, lambda s: '\n\n'.join(x for x in (s[0], flat(s[1:])) if x), lines['follow'])
        elif p == 'facebook':
            words = _fit(seq, 3 if quote else 4, limit, paragraphs, lines['site'])
        elif p == 'linkedin':
            words = _fit(seq, 4 if quote else 8, limit, lambda s: paragraphs(s, lead_alone=True), lines['cta'] or lines['site'])
        elif p == 'youtube':
            words = _fit(seq, 8, limit, lambda s: paragraphs(s, pair=400), lines['site']) if long_video else _fit(seq, 3 if quote else 4, limit, flat, lines['site'])
        elif p == 'tiktok':
            words = _fit(seq, 2, limit, flat)
        elif p == 'google':
            words = _fit(seq, 3 if quote else 4, limit, flat, lines['site'], gap='\n')
        elif p == 'pinterest':
            words = _fit(seq, 3 if quote else 4, limit, flat, lines['site'], gap=' ')
        else:
            words = _fit(seq, 3 if quote else 4, limit, flat)
        out[p] = {'text': words}
        if 'title' in (LIMITS.get(p) or {}):
            out[p]['title'] = headline(seq[0], (AIM.get(p) or {}).get('title') or LIMITS[p]['title'])
    return out


def plain(text, limit=420, most=99):
    """One text for every platform: the opening of what was said, ending on a finished thought. The default and the fallback."""
    seq = [s for s in sentences(text) if usable(s)]
    if not seq:
        return ' '.join(str(text or '').split())[:limit]
    return _fit([opener(seq[0]), *seq[1:]], most, limit, ' '.join)


def main(argv=None):
    args = (argv if argv is not None else sys.argv[1:])
    if not args:
        raise SystemExit(__doc__)
    schedule = json.loads(Path(args[0]).read_text(encoding='utf-8'))
    brand_file = Path(__file__).resolve().parents[1] / 'brand.config.json'
    brand = json.loads(brand_file.read_text(encoding='utf-8')) if brand_file.exists() else {}
    for post in schedule.get('posts', []):
        post['texts'] = for_platforms(post.get('text', ''), post.get('platforms', []), post.get('kind'), brand, post.get('title'))
    out = json.dumps(schedule, indent=2, ensure_ascii=False)
    if len(args) > 1:
        Path(args[1]).write_text(out, encoding='utf-8')
    else:
        print(out)


if __name__ == '__main__':
    main()
