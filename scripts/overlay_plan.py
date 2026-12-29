"""Choose floating overlays for one short from the words spoken in it.

  plan(words, start, end, vocabulary=None) -> visuals for Short props (mode "float")

Nothing is made up. Every number and every piece of text in an overlay is taken from the words in the
time range, and an overlay that needs a value nobody said is not used. Each overlay starts when the last
thing it shows has been spoken (or up to 0.3 s later), never before.

  python scripts/overlay_plan.py words.json            print the plan for a transcript
  python scripts/overlay_plan.py words.json --from 60 --to 110
"""
import argparse, json, math, re, sys
from pathlib import Path

LEAD, TAIL = 2.5, 1.4        # nothing in the opening (the hook title is there) or the last moments
MIN_ON, MAX_ON = 1.6, 4.0    # seconds on screen
GAP = 1.5                    # clear time between two overlays
SPACING = 5.0                # no two overlays start closer than this (4 s on screen and the gap always fit inside it)
EVERY = 6.0                  # and never more than one per this many seconds of video overall
LATE = 0.3                   # how long after the spoken word an overlay may start
HOOK_GAP = 0.3

# How long each overlay wants on screen and the least it needs for its animation to finish.
TIME = {'keyword-pill': (2.4, 1.6), 'stat-pop': (3.0, 2.0), 'review-stars': (3.8, 3.0), 'timeline-bar': (3.4, 2.2), 'text-bubble': (2.8, 1.6),
        'toast-stack': (2.8, 1.6), 'progress-steps': (4.0, 3.0), 'price-slash': (3.2, 2.2), 'calendar-fill': (4.0, 2.6)}
ONES = {'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12, 'fifteen': 15,
        'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50, 'sixty': 60, 'ninety': 90}
SCALE = {'hundred': 100, 'thousand': 1000, 'grand': 1000, 'million': 1000000, 'billion': 1000000000}
UNITS = {'second', 'seconds', 'minute', 'minutes', 'hour', 'hours', 'day', 'days', 'week', 'weeks', 'month', 'months', 'year', 'years'}
STOP = {'a', 'an', 'the', 'and', 'or', 'but', 'of', 'to', 'in', 'on', 'at', 'for', 'with', 'from', 'by', 'is', 'are', 'was', 'it', "it's", 'that', 'this', 'your', 'you',
        'my', 'our', 'we', 'i', 'as', 'so', 'than', 'then', 'under', 'over', 'about', 'into', 'up', 'out', 'just', 'who', 'which', 'has', 'have', 'be', 'been', 'they', 'them', 'their', 'there', 'will', 'can', 'doing', 'if'}
# Words a step label can lose from its front: "you need an LLC" reads as "LLC".
OPENERS = STOP | {'need', 'needs', "you're", "we're", "you'll", "we'll", 'must', 'should', 'get', 'make', 'sure', 'also', 'want'}
BEFORE_TIME = {'in', 'within', 'the', 'first', 'next', 'last', 'over', 'for', 'about', 'under', 'just', 'after', 'only', 'than', 'less', 'a', 'every'}
# A verb right before a figure makes an honest label for it: "brought in 18 grand".
VERBS = {'brought', 'made', 'makes', 'make', 'did', 'does', 'doing', 'saved', 'saves', 'save', 'added', 'adds', 'earned', 'earns', 'generated', 'sold', 'spent', 'spend', 'paid', 'pay', 'paying',
         'lost', 'lose', 'worth', 'cost', 'costs', 'closed', 'booked', 'grew', 'got', 'charge', 'charges', 'charged', 'scored', 'scores', 'rated', 'hit', 'reached', 'averaged', 'averages'}
PRICE = ['setup fee', 'price', 'fee', 'cost', 'rate']
LISTED = {'things', 'steps', 'ways', 'reasons', 'parts', 'rules', 'tips', 'mistakes', 'questions', 'pieces'}
ORDINALS = ['first', 'second', 'third', 'fourth']
# A lone word like these says nothing under a timeline marker.
WEAK = {'get', 'gets', 'got', 'have', 'had', 'do', 'does', 'did', 'go', 'goes', 'went', 'take', 'takes', 'took', 'be', 'said', 'say', 'like', 'maybe', 'even', 'still', 'only', 'here', 'now'}
BOOKED = {'booked', 'calendar', 'appointment', 'appointments', 'schedule', 'scheduled', 'bookings'}
WHEN = re.compile(r'\b(this|next|last|a|per|every|each) (week|month|day)\b')
MESSAGES = [r'texts? (\S+ )?back', r'text(ed|ing) (\S+ )?back', r'missed calls?', r'follow(s|ed|ing)? up', r'calls? (\S+ )?back', r'repl(y|ies|ied)']


def bare(text):
    return text.strip().strip('.,!?;:"()').lower()


def shown(text):
    """A spoken word as it is drawn: its own letters, without the sentence punctuation around it."""
    return text.strip().strip('.,!?;:"()')


def closes(text, marks='.,!?;:'):
    return text.rstrip('"\')')[-1:] in marks


def amount(value):
    return f'{value:,.0f}' if float(value).is_integer() else f'{value:,}'


def figure(words, i):
    """The number that starts at word i, with its scale and unit: "18 grand" is $18,000. None when word i is not a number."""
    m = re.fullmatch(r'(\$?)(\d[\d,]*(?:\.\d+)?)(%?)', bare(words[i]['text']))
    if not m:
        return None
    value, j, money, percent, scale = float(m.group(2).replace(',', '')), i, bool(m.group(1)), bool(m.group(3)), ''
    nxt = lambda: bare(words[j + 1]['text']) if j + 1 < len(words) and not closes(words[j]['text']) else ''
    if nxt() in SCALE:
        scale = nxt(); value *= SCALE[scale]; j += 1
        money = money or scale == 'grand'
    if nxt() in ('dollars', 'bucks'):
        money, j = True, j + 1
    elif nxt() == 'percent':
        percent, j = True, j + 1
    said = ' '.join(shown(w['text']) for w in words[i:j + 1])
    if money:
        text = said if scale in ('million', 'billion') and said.startswith('$') else '$' + amount(value)
    else:
        text = amount(value) + '%' if percent else said
    return {'i': i, 'j': j, 'value': int(value) if float(value).is_integer() else value, 'kind': 'money' if money else 'percent' if percent else 'count', 'text': text, 'said': said}


def count_at(words, i):
    """A plain count at word i, as a digit or a number word ("eight")."""
    f = figure(words, i)
    if f:
        return f if f['kind'] == 'count' else None
    b = bare(words[i]['text'])
    return {'i': i, 'j': i, 'value': ONES[b], 'kind': 'count', 'text': shown(words[i]['text']), 'said': shown(words[i]['text'])} if b in ONES else None


def spans(words, marks):
    """Runs of words that end on one of the marks: sentences for '.!?', clauses when commas are added."""
    out, a = [], 0
    for i, w in enumerate(words):
        if closes(w['text'], marks) or i == len(words) - 1:
            out.append((a, i)); a = i + 1
    return out


def within(groups, i):
    return next(g for g in groups if g[0] <= i <= g[1])


def phrase(words, a, b):
    return ' '.join(shown(w['text']) for w in words[a:b + 1])


def trim(words, a, b, most=5, chars=30, front=False):
    """Words a..b cut to fit a label. A cut never ends on a joining word, a number or a half-said thought."""
    if front:
        while a <= b and bare(words[a]['text']) in OPENERS:
            a += 1
    full = b
    while b >= a and (b - a + 1 > most or len(phrase(words, a, b)) > chars):
        b -= 1
    if b < full:
        while b >= a and (bare(words[b]['text']) in STOP or re.search(r'\d', words[b]['text']) or bare(words[b]['text']).endswith('ing')):
            b -= 1
    return (a, b) if b >= a else None


def part(text, words, a, b=None, after=0.0):
    """One thing an overlay shows: the text, when its last word starts and how long after the overlay starts it appears."""
    b = a if b is None else b
    return {'text': text, 'said': words[b]['start'], 'from': words[a]['start'], 'after': after}


def candidates(words, vocabulary=None):
    """Every overlay the words could carry, before any is chosen. Each has one or more forms to draw it in."""
    sents, clauses, found, taken = spans(words, '.!?'), spans(words, '.,!?;:'), [], set()
    low = [bare(w['text']) for w in words]

    def add(priority, trigger, a, b, forms, said=None):
        forms = [f for f in forms if f]
        if forms:
            found.append({'priority': priority, 'trigger': trigger, 'a': a, 'b': b, 'words': said or phrase(words, a, b), 'forms': forms})

    def form(scene, parts, short=None):
        return {'scene': scene, 'parts': parts, 'short': short}

    def pill(text, a, b=None):
        return form({'id': 'keyword-pill', 'keyword': text}, [part(text, words, a, b)]) if 0 < len(text) <= 26 else None

    figures = {}
    i = 0
    while i < len(words):
        f = figure(words, i)
        if f:
            figures[i] = f; i = f['j']
        i += 1

    # Reviews: "from 55 to 150 reviews", "150 five-star reviews".
    for i, b in enumerate(low):
        if not b.startswith('review') or i in taken:
            continue
        s0 = within(sents, i)[0]
        k = i - 1
        while k >= s0 and i - k <= 2 and count_at(words, k) is None and re.fullmatch(r"[a-z0-9'-]+", low[k]) and low[k] not in STOP:
            k -= 1
        end = next((f for f in figures.values() if f['j'] == k and f['kind'] == 'count'), None) if k >= s0 else None
        end = end or (count_at(words, k) if k >= s0 else None)
        if not end or end['value'] < 2 or any(closes(w['text']) for w in words[end['i']:i]):
            continue
        label = phrase(words, end['j'] + 1, i)
        first = None
        if end['i'] - 2 >= s0 and low[end['i'] - 1] == 'to':
            first = next((f for f in figures.values() if f['j'] == end['i'] - 2 and f['kind'] == 'count'), None)
        a = first['i'] if first else end['i']
        parts = [part(end['text'], words, end['i'], end['j']), part(label, words, end['j'] + 1, i)] + ([part(first['text'], words, first['i'], first['j'])] if first else [])
        short = f"{first['text']} to {end['text']} {label}" if first else f"{end['text']} {label}"
        scene = {'id': 'review-stars', 'title': label, 'values': [first['value'] if first else end['value'], end['value']]}
        add(5, 'review count', a - (1 if a > s0 and low[a - 1] == 'from' else 0), i, [form(scene, parts, short), pill(short, a, i)])
        taken.update(range(a, i + 1))

    # Time: "in 120 days", "72 hours ... seven days", "10-day".
    times = []
    for i, b in enumerate(low):
        m = re.fullmatch(r'(\d+)-(second|minute|hour|day|week|month|year)s?', b)
        if m and i not in taken:
            times.append((i, i))
        elif b in UNITS and i > 0 and i - 1 not in taken and not closes(words[i - 1]['text']):
            n = count_at(words, i - 1)
            if n and n['i'] == n['j'] == i - 1:
                times.append((i - 1, i))
    used = set()
    for n, (a, b) in enumerate(times):
        if a in used:
            continue
        group = [(a, b)] + [t for t in times[n + 1:n + 2] if within(sents, t[0]) == within(sents, a) and words[t[1]]['start'] - words[b]['start'] < 3.5]
        used.update(t[0] for t in group)
        labels, items, parts = [], [], []
        for k, (x, y) in enumerate(group):
            after = 0.25 if len(group) == 1 else (0.25, 1.3)[k]
            labels.append(phrase(words, x, y)); parts.append(part(labels[-1], words, x, y, after))
            c0, e = within(clauses, x)[0], x - 1
            while e >= c0 and low[e] in BEFORE_TIME:
                e -= 1
            s = e
            while s - 1 >= c0 and e - (s - 1) < 2 and not re.search(r'\d', low[s - 1]):
                s -= 1
            while s <= e and (low[s] in STOP or re.search(r'\d', low[s])):
                s += 1
            ok = c0 <= s <= e and not re.search(r'\d', low[e]) and not (s == e and (low[e].endswith('ly') or low[e] in WEAK))
            items.append(phrase(words, s, e) if ok else '')
            if ok:
                parts.append(part(items[-1], words, s, e, after))
        short = ' '.join(labels) if len(labels) == 1 else None
        add(3, 'time', group[0][0], group[-1][1], [form({'id': 'timeline-bar', 'labels': labels, 'items': items}, parts, short), pill(short, a, b) if short else None])
        taken.update(range(group[0][0], group[-1][1] + 1))

    # Two figures joined by "to": a price that drops, or a plain before and after.
    for f in list(figures.values()):
        g = figures.get(f['j'] + 2)
        if f['i'] in taken or not g or g['i'] in taken or low[f['j'] + 1] != 'to' or closes(words[f['j']]['text']):
            continue
        s0, s1 = within(sents, f['i'])
        said = ' '.join(low[s0:s1 + 1])
        cue = next((p for p in PRICE if re.search(rf'\b{p}\b', said)), None)
        text = f"{f['text']} to {g['text']}"
        forms = []
        if cue and f['kind'] == g['kind'] == 'money' and f['value'] > g['value']:
            at = next(k for k in range(s0, s1 + 1) if ' '.join(low[k:k + len(cue.split())]) == cue)
            label = phrase(words, at, at + len(cue.split()) - 1)
            forms.append(form({'id': 'price-slash', 'title': label, 'values': [f['value'], g['value']], 'prefix': '$'},
                              [part(f['text'], words, f['i'], f['j']), part(g['text'], words, g['i'], g['j'], 0.8), part(label, words, at, at + len(cue.split()) - 1)], text))
        add(5 if forms else 2, 'price drop' if forms else 'before and after', f['i'] - (1 if f['i'] > s0 and low[f['i'] - 1] == 'from' else 0), g['j'], forms + [pill(text, f['i'], g['j'])])
        taken.update(range(f['i'], g['j'] + 1))

    # Booked work with a count: "booked 12 appointments this week".
    for s0, s1 in sents:
        cue = next((k for k in range(s0, s1 + 1) if low[k] in BOOKED), None)
        if cue is None:
            continue
        for k in range(s0, s1):
            n = count_at(words, k)
            if not n or k in taken or n['j'] >= s1 or not 2 <= n['value'] <= 28 or closes(words[n['j']]['text']) or low[n['j'] + 1] in STOP | UNITS | set(SCALE):
                continue
            cut = trim(words, n['j'] + 1, min(within(clauses, n['j'] + 1)[1], s1), most=2, chars=18)
            if not cut:
                continue
            said = ' '.join(low[s0:s1 + 1])
            when = WHEN.search(said)
            at = next(x for x in range(s0, s1 + 1) if ' '.join(low[x:x + 2]) == when.group(0)) if when else cue
            title = phrase(words, at, at + 1) if when else shown(words[cue]['text'])
            short = f"{n['text']} {phrase(words, *cut)}"
            add(4, 'booked', min(cue, k), max(cue, cut[1], at + (1 if when else 0)),
                [form({'id': 'calendar-fill', 'title': title, 'subtitle': phrase(words, *cut), 'metric': n['value']},
                      [part(n['text'], words, n['i'], n['j']), part(phrase(words, *cut), words, *cut), part(title, words, at, at + (1 if when else 0))], short), pill(short, k, cut[1])])
            taken.update(range(k, cut[1] + 1))
            break

    # Money, percent and scores on their own.
    for f in figures.values():
        if f['i'] in taken:
            continue
        # "$5,000, $10,000, $20,000 jobs": in a run of figures the last one is the point.
        after = figures.get(f['j'] + 1)
        if after and after['kind'] == f['kind'] != 'count' and closes(words[f['j']]['text'], ','):
            continue
        c0 = within(clauses, f['i'])[0]
        verb = next((k for k in range(f['i'] - 1, max(c0, f['i'] - 3) - 1, -1) if low[k] in VERBS), None)
        if f['kind'] == 'count' and (verb is None or low[verb] not in ('scored', 'scores', 'rated', 'hit', 'reached', 'averaged', 'averages')):
            continue
        stat = None
        if verb is not None and f['value'] and len(phrase(words, verb, f['i'] - 1)) <= 22:
            label = phrase(words, verb, f['i'] - 1)
            stat = form({'id': 'stat-pop', 'title': label, 'metric': f['value'], 'prefix': '$' if f['kind'] == 'money' else '', 'suffix': '%' if f['kind'] == 'percent' else ''},
                        [part(f['text'], words, f['i'], f['j']), part(label, words, verb, f['i'] - 1)], f['text'])
        add({'money': 5, 'percent': 4, 'count': 3}[f['kind']], {'money': 'money', 'percent': 'percent', 'count': 'score'}[f['kind']], verb if stat else f['i'], f['j'], [stat, pill(f['text'], f['i'], f['j'])])
        taken.update(range(f['i'], f['j'] + 1))

    # Money said in words: "half a million dollars".
    for i in range(len(low) - 2):
        if low[i + 1] in ('million', 'billion') and low[i] == 'a' and i + 2 < len(low) and low[i + 2] in ('dollars', 'bucks') and i not in taken:
            a = i - 1 if i > 0 and low[i - 1] in ('half', 'quarter') and not closes(words[i - 1]['text']) else i
            add(4, 'money', a, i + 2, [pill(phrase(words, a, i + 2), a, i + 2)])
            taken.update(range(a, i + 3))

    # Counted lists: "three things. First, ... Second, ... Third, ...". Shown as a recap once the last one is said.
    steps, spoken = [], {'one': 1, 'two': 2, 'three': 3, 'four': 4, '1': 1, '2': 2, '3': 3, '4': 4}
    for s0, s1 in sents:
        if low[s0] in ORDINALS and closes(words[s0]['text'], ',:'):
            k, body = ORDINALS.index(low[s0]), s0 + 1
        elif low[s0] in ('step', 'number') and s0 < s1 and low[s0 + 1] in spoken:
            k, body = spoken[low[s0 + 1]] - 1, s0 + 2
        else:
            continue
        if k == 0:
            steps = []
        cut = trim(words, body, min(within(clauses, body)[1], s1), front=True) if body <= s1 and k == len(steps) else None
        if not cut:
            steps = []
            continue
        steps.append(cut)
        if len(steps) >= 2:
            head = next(((x, x + 1) for x in range(steps[0][0] - 1, max(-1, steps[0][0] - 40), -1) if low[x + 1] in LISTED and (low[x] in ONES or low[x].isdigit())), None)
            parts = [part(phrase(words, *c), words, *c) for c in steps] + ([part(phrase(words, *head), words, *head)] if head else [])
            scene = {'id': 'progress-steps', 'items': [phrase(words, *c) for c in steps], **({'title': phrase(words, *head)} if head else {})}
            # A longer list replaces the shorter one that came before it.
            found[:] = [c for c in found if not (c['trigger'] == 'counted list' and c['a'] == steps[0][0])]
            add(5, 'counted list', steps[0][0], steps[-1][1], [form(scene, parts)], ' / '.join(scene['items']))

    # Follow-up and messages: "texts back missed calls", "follows up with every lead".
    for s0, s1 in sents:
        said = ' '.join(low[s0:s1 + 1])
        hits = [m for p in MESSAGES for m in re.finditer(rf'(?<!\S){p}(?!\S)', said)]
        if not hits:
            continue
        index = lambda pos: s0 + said[:pos].count(' ')
        a, b = min(index(m.start()) for m in hits), max(index(m.end() - 1) for m in hits)
        cut = trim(words, a, min(within(clauses, b)[1], s1))
        if not cut or cut[1] < b or any(k in taken for k in range(cut[0], cut[1] + 1)):
            continue
        text = phrase(words, *cut)
        add(3, 'message', cut[0], cut[1], [form({'id': 'text-bubble', 'items': [text]}, [part(text, words, *cut, 0.2)], text),
                                              form({'id': 'toast-stack', 'items': [text]}, [part(text, words, *cut, 0.15)], text)])

    # Names and terms from the brand word list.
    terms = sorted({t for t in (vocabulary.values() if isinstance(vocabulary, dict) else vocabulary or []) if re.search(r'[A-Za-z]', t)}, key=lambda t: (-len(t.split()), t))
    for term in terms:
        key = [bare(t) for t in term.split()]
        for i in range(len(low) - len(key) + 1):
            if low[i:i + len(key)] == key and not any(k in taken for k in range(i, i + len(key))):
                add(1, 'brand term', i, i + len(key) - 1, [pill(phrase(words, i, i + len(key) - 1), i, i + len(key) - 1)])
                taken.update(range(i, i + len(key)))
    return found


def plan(words, start, end, vocabulary=None, hook_end=None, skipped=None):
    """Overlays for the short that runs from start to end, as visuals for Short props. Times are seconds from start.

    hook_end: when the hook title leaves, if it stays past the opening. skipped: a list that receives what was
    left out and why, for the report.
    """
    words = [{**w, 'start': round(w['start'] - start, 3), 'end': round(w['end'] - start, 3)} for w in words if w['start'] >= start - 0.01 and w['end'] <= end + 0.01 and w['text'].strip()]
    length = end - start
    lo, hi = max(LEAD, (hook_end or 0) + HOOK_GAP), length - TAIL
    limit = int(length // EVERY)
    options = []
    for c in candidates(words, vocabulary) if words else []:
        for f in c['forms']:
            f['at'] = round(max(p['said'] - p['after'] for p in f['parts']), 3)
        options.append(c)
    options.sort(key=lambda c: (-c['priority'], c['forms'][0]['at'], c['a']))
    chosen = []

    def skip(c, why):
        if skipped is not None:
            skipped.append({'at': c['forms'][0]['at'], 'trigger': c['trigger'], 'words': c['words'], 'why': why})

    for c in options:
        for f in c['forms']:
            f['go'] = round(max(f['at'], lo), 3)   # may wait for the hook title to leave, a moment at most
        fits = [f for f in c['forms'] if f['at'] >= lo - LATE and hi - f['go'] >= TIME[f['scene']['id']][1]]
        if not fits:
            skip(c, 'in the opening, where the hook title is' if c['forms'][-1]['at'] < lo - LATE else 'too close to the end')
        elif len(chosen) >= limit:
            skip(c, f'limit of one overlay per {EVERY:.0f} seconds')
        elif any(abs(a['go'] - b['go']) < SPACING for o in chosen for a in fits for b in o['fits']):
            skip(c, 'too close to a stronger overlay')
        else:
            chosen.append({**c, 'fits': fits})
    chosen.sort(key=lambda c: c['fits'][0]['go'])
    out, before = [], None
    for n, c in enumerate(chosen):
        nxt = min(f['go'] for f in chosen[n + 1]['fits']) if n + 1 < len(chosen) else math.inf
        # Do not use the same overlay twice in a row when this one can be drawn another way.
        f = next((f for f in c['fits'] if f['scene']['id'] != before), c['fits'][0])
        want, need = TIME[f['scene']['id']]
        said_by = words[c['b']]['end'] + 0.4
        stop = min(max(f['go'] + want, said_by), f['go'] + MAX_ON, hi, nxt - GAP)
        if stop - f['go'] < need:
            f = min(c['fits'], key=lambda x: TIME[x['scene']['id']][1])
            stop = min(max(f['go'] + TIME[f['scene']['id']][0], said_by), f['go'] + MAX_ON, hi, nxt - GAP)
        before = f['scene']['id']
        why = {'trigger': c['trigger'], 'words': c['words'], 'at': words[c['a']]['start'], 'shown': [{'text': p['text'], 'said': p['said'], 'after': p['after']} for p in f['parts']]}
        if f.get('short'):
            why['short'] = f['short']
        out.append({'start': f['go'], 'end': round(stop, 3), 'mode': 'float', 'scene': dict(f['scene']), 'why': why})
    return out


# Where an overlay can sit on a 1080x1920 frame, as the Float component in src/scenes/overlays.tsx draws it.
FRAME = (1080, 1920)
CAPTIONS = (1350, 1560)   # the caption band on vertical video, two lines tall
HAIR = 0.14               # share of a detected face box, at its top, that is room left for hair and may be touched


def height(scene):
    """Drawn height in pixels on a vertical frame, measured from stills of each overlay. They are drawn 1.25 times larger there."""
    kind, items = scene.get('id'), scene.get('items', [])
    if kind == 'keyword-pill':
        size = 92 if len(scene.get('keyword', '')) > 14 else 128
        units = max(1, math.ceil(len(scene.get('keyword', '')) * size * 0.54 / 700)) * size * 1.02 + 62
    elif kind == 'text-bubble':
        units = sum(90 + 48 * (len(x) // 26) for x in items[:3]) + 16 * (len(items[:3]) - 1) + (58 if scene.get('title') else 0)
    elif kind == 'toast-stack':
        units = 100 + 26 * (len(items[:3]) - 1) + (32 if scene.get('labels') else 0)
    elif kind == 'progress-steps':
        per = 45 // max(1, len(items[:4]))
        units = 176 + 34 * max([1] + [math.ceil(len(x) / per) for x in items[:4]]) + (48 if scene.get('title') else 0)
    else:
        units = {'stat-pop': 270, 'review-stars': 344, 'timeline-bar': 284, 'price-slash': 270, 'calendar-fill': 430}.get(kind, 320)
        units += (40 if scene.get('title') else 0) if kind == 'timeline-bar' else (56 if scene.get('subtitle') and kind in ('stat-pop', 'price-slash') else 0)
    return round(units * 1.25)


def band(position, tall):
    h = FRAME[1]
    top = {'top': h * 0.12, 'bottom': h * 0.7 - tall, 'center': h / 2 - tall / 2}[position]
    return top, top + tall


def spot(scene, boxes):
    """The position that keeps clear of the face and the captions: (position, pixels of face or captions covered). Top wins ties.

    The detector's boxes run from above the hair to the chin and jump around from frame to frame, so the
    middle one counts, and touching the strip left for hair at its top does not count as covering the face.
    """
    def middle(values):
        values = sorted(values)
        return values[len(values) // 2] if values else 0

    def covered(position):
        a, b = band(position, height(scene))
        over = lambda y0, y1: max(0, min(b, y1) - max(a, y0))
        return middle([over(y0 + HAIR * (y1 - y0), y1) for y0, y1 in boxes]) + over(*CAPTIONS)
    return min(((p, covered(p)) for p in ('top', 'bottom', 'center')), key=lambda x: (x[1] > 0, x[1]))


def place(visuals, video=None, boxes=None):
    """Set each overlay's position so it stays off the face and the captions.

    Faces come from support.face_boxes (the same detector the motion cards use), sampled while each overlay
    is on screen. boxes: (top, bottom) pairs on a 1080x1920 frame, to skip detection. An overlay that cannot
    clear the face is swapped for the small pill with the same spoken words when it has one.
    """
    for v in visuals:
        found = boxes
        if found is None and video:
            import support
            found = support.face_boxes(video, v['start'], v['end'])
        if not found:
            continue
        position, over = spot(v['scene'], found)
        short = v.get('why', {}).get('short')
        if over and short and v['scene'].get('id') != 'keyword-pill' and len(short) <= 26:
            small = {'id': 'keyword-pill', 'keyword': short}
            p2, o2 = spot(small, found)
            if o2 < over:
                last = max(x['said'] for x in v['why']['shown'])
                v['scene'], position, over = small, p2, o2
                v['why']['shown'] = [{'text': short, 'said': last, 'after': 0.0}]
                v['why']['swapped'] = 'the larger overlay would have covered the face'
        v['scene']['position'] = position
        if over:
            v['why']['covers_face_px'] = round(over)
    return visuals


def text_of(scene):
    """What an overlay puts on screen, as one line for a report."""
    kind = scene.get('id')
    money = lambda v: f"{scene.get('prefix', '')}{amount(v)}{scene.get('suffix', '')}"
    if kind == 'keyword-pill':
        return scene['keyword']
    if kind == 'stat-pop':
        return f"{scene['title']}: {money(scene['metric'])}"
    if kind == 'review-stars':
        a, b = scene['values']
        return f"{amount(b)} {scene['title']}" + (f" (from {amount(a)})" if a != b else '')
    if kind == 'price-slash':
        return f"{scene['title']}: {money(scene['values'][0])} -> {money(scene['values'][1])}"
    if kind == 'calendar-fill':
        return f"{scene['title']}: {amount(scene['metric'])} {scene['subtitle']}"
    if kind == 'timeline-bar':
        return ' | '.join(f'{a} ({b})' if b else a for a, b in zip(scene['labels'], scene['items']))
    return ' | '.join(([scene['title']] if scene.get('title') else []) + scene.get('items', []))


def describe(visuals):
    """One line per overlay: when, which one, what it shows and the words that set it off."""
    return [f"{v['start']:.1f}-{v['end']:.1f}s {v['scene']['id']}: {text_of(v['scene'])} (said at {v['why']['at']:.1f}s: \"{v['why']['words']}\")" for v in visuals if v.get('why')]


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('words', help='JSON with a "words" list (text, start, end)')
    p.add_argument('--from', dest='start', type=float, default=0.0); p.add_argument('--to', dest='end', type=float)
    p.add_argument('--brand', default=str(Path(__file__).resolve().parents[1] / 'brand.config.json'))
    a = p.parse_args()
    said = json.loads(Path(a.words).read_text(encoding='utf-8'))['words']
    brand = Path(a.brand)
    left = []
    made = plan(said, a.start, a.end if a.end is not None else said[-1]['end'] + 0.35, (json.loads(brand.read_text(encoding='utf-8')).get('vocabulary') or {}) if brand.exists() else {}, skipped=left)
    print('\n'.join(describe(made)) or 'No overlays: nothing in these words calls for one.')
    for s in left:
        print(f"  left out at {s['at']:.1f}s: {s['trigger']} \"{s['words']}\" ({s['why']})")
    sys.exit(0)
