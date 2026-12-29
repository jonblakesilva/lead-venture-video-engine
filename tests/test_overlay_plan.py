"""Overlays for a short are chosen from the spoken words only. No render needed."""
import contextlib, io, json, re, sys, unittest
from pathlib import Path
from helpers import ROOT, words
sys.path.insert(0, str(ROOT / 'scripts'))
import overlay_plan as op, run

FILL = 'So here is the plain truth about how most local shops handle the phone when they are busy on a job site all day long.'
REAL = [ROOT / 'out' / 'runs' / 'pre-call' / 'work' / f'short-0{i}.json' for i in (1, 2, 3)] + [ROOT / 'out' / 'real2' / 'base.json']
TALK = ' '.join([FILL, 'Quarry Ridge went from 55 to 150 reviews in 120 days.', FILL, 'One campaign brought in 18 grand.', FILL, 'The system texts back missed calls for you.', FILL,
                 'It is live in 72 hours and your website within seven days.', FILL, 'The old site scored 69 on the test.', FILL, 'And it is $297 a month.', FILL, FILL])


def said(text, **kw):
    w = words(text, start=0.1)
    return w, op.plan(w, 0, w[-1]['end'] + 0.3, **kw)


def ids(visuals):
    return [v['scene']['id'] for v in visuals]


def one(text, **kw):
    """The overlays for a line, with enough plain talk around it that the opening and ending rules do not apply."""
    return said(f'{FILL} {text} {FILL}', **kw)[1]


NUMBER = {'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'twelve': 12}


def tokens(text):
    return [t for t in (re.sub(r"[^a-z0-9$%'-]", '', x.lower()) for x in text.replace(',', '').split()) if t]


def spoken_numbers(source):
    """Every number the words can honestly stand for, worked out here and not by the planner."""
    out = set()
    for i, t in enumerate(source):
        m = re.fullmatch(r'\$?(\d+(?:\.\d+)?)%?', t)
        v = float(m.group(1)) if m else NUMBER.get(t)
        if v is None:
            continue
        nxt = source[i + 1] if i + 1 < len(source) else ''
        out.add(v * {'grand': 1000, 'thousand': 1000, 'million': 1e6}.get(nxt, 1)); out.add(v)
    return out


def check_verbatim(case, w, visuals):
    source = tokens(' '.join(x['text'] for x in w))
    numbers = spoken_numbers(source)
    joined = ' ' + ' '.join(source) + ' '
    for v in visuals:
        s = v['scene']
        for text in [s.get(k) for k in ('title', 'subtitle', 'keyword')] + list(s.get('items', [])) + list(s.get('labels', [])):
            if not text:
                continue
            want = tokens(text)
            if ' ' + ' '.join(want) + ' ' in joined:
                continue
            # Not word for word: then it must be a spoken number written out ("18 grand" as "$18,000").
            for t in want:
                m = re.fullmatch(r'\$?(\d+(?:\.\d+)?)%?', t)
                case.assertTrue((' ' + t + ' ' in joined) or (m and float(m.group(1)) in numbers), f'{text!r} was not said')
        for n in ([s['metric']] if 'metric' in s else []) + list(s.get('values', [])):
            case.assertIn(float(n), numbers, f'{n} was not said')
        if s.get('prefix') == '$':
            case.assertTrue(any(t.startswith('$') or t in ('grand', 'dollars', 'bucks') for t in source))
        case.assertEqual(set(s) - {'id', 'title', 'subtitle', 'keyword', 'items', 'labels', 'metric', 'values', 'prefix', 'suffix', 'position'}, set())


def check_timing(case, w, visuals, length, hook_end=None):
    case.assertLessEqual(len(visuals), int(length // 6))
    for v in visuals:
        on = v['end'] - v['start']
        case.assertGreaterEqual(on, op.MIN_ON - 1e-6); case.assertLessEqual(on, op.MAX_ON + 1e-6)
        case.assertGreaterEqual(v['start'], max(2.5, (hook_end or 0)) - 1e-6); case.assertLessEqual(v['end'], length - op.TAIL + 1e-6)
        ready = max(p['said'] - p['after'] for p in v['why']['shown'])
        # Never before the words, and no later than a moment after them.
        case.assertGreaterEqual(v['start'], ready - 1e-6); case.assertLessEqual(v['start'], ready + 0.3 + 1e-6)
        for p in v['why']['shown']:
            case.assertTrue(any(abs(x['start'] - p['said']) < 1e-3 for x in w), 'the time must be a real word')
    for a, b in zip(visuals, visuals[1:]):
        case.assertGreaterEqual(b['start'] - a['end'], 1.5 - 1e-6)


class Triggers(unittest.TestCase):
    def test_reviews_show_the_spoken_counts(self):
        v = one('Quarry Ridge went from 55 to 150 reviews in 120 days.')
        self.assertEqual(v[0]['scene'], {'id': 'review-stars', 'title': 'reviews', 'values': [55, 150]})
        self.assertEqual(one('We now have 212 five-star reviews.')[0]['scene'], {'id': 'review-stars', 'title': 'five-star reviews', 'values': [212, 212]})

    def test_money_percent_and_scores(self):
        self.assertEqual(one('One campaign brought in 18 grand.')[0]['scene'], {'id': 'stat-pop', 'title': 'brought in', 'metric': 18000, 'prefix': '$', 'suffix': ''})
        # No verb in front means no honest label, so the plain figure is shown: the old behaviour.
        self.assertEqual(one('And it is $297 a month.')[0]['scene'], {'id': 'keyword-pill', 'keyword': '$297'})
        self.assertEqual(one('That saved 40 percent on ads.')[0]['scene'], {'id': 'stat-pop', 'title': 'saved', 'metric': 40, 'prefix': '', 'suffix': '%'})
        self.assertEqual(one('The old site scored 69 on the test.')[0]['scene']['metric'], 69)
        self.assertEqual(one('A client did over half a million dollars in work.')[0]['scene'], {'id': 'keyword-pill', 'keyword': 'half a million dollars'})
        # A run of figures shows the last one, as said. "five, 10" are not turned into dollars.
        self.assertEqual(one('If you are doing five, 10, $20,000 jobs, that is easy.')[0]['scene'], {'id': 'keyword-pill', 'keyword': '$20,000'})

    def test_price_drop_needs_both_prices_and_a_spoken_label(self):
        self.assertEqual(one('The setup fee went from $1,000 to $500 this month.')[0]['scene'], {'id': 'price-slash', 'title': 'setup fee', 'values': [1000, 500], 'prefix': '$'})
        self.assertNotIn('price-slash', ids(one('We waive the $1,000 setup fee and the first month is free.')))
        self.assertEqual(one('A remodeler went from 48 to 156.')[0]['scene'], {'id': 'keyword-pill', 'keyword': '48 to 156'})

    def test_booked_work_with_a_count(self):
        self.assertEqual(one('They booked 12 appointments this week alone.')[0]['scene'], {'id': 'calendar-fill', 'title': 'this week', 'subtitle': 'appointments', 'metric': 12})

    def test_counted_list_is_a_recap_in_the_spoken_words(self):
        w, v = said(f'{FILL} You need three things. First, you need an LLC or a registered business. Second, you need a Google business profile. Third, you are an owner operator doing under $3 million a year. {FILL}')
        steps = next(x for x in v if x['scene']['id'] == 'progress-steps')
        self.assertEqual(steps['scene'], {'id': 'progress-steps', 'title': 'three things', 'items': ['LLC or a registered business', 'Google business profile', 'owner operator']})
        self.assertGreaterEqual(steps['start'], next(x['start'] for x in w if x['text'] == 'operator') - 1e-6)

    def test_messages_and_time(self):
        self.assertEqual(one('The system texts back missed calls for you.')[0]['scene'], {'id': 'text-bubble', 'items': ['texts back missed calls']})
        self.assertEqual(one('Reply to my message with a rough number.')[0]['scene']['items'], ['Reply to my message'])
        self.assertEqual(one('It is live in 72 hours and your website within seven days.')[0]['scene'], {'id': 'timeline-bar', 'labels': ['72 hours', 'seven days'], 'items': ['live', 'website']})
        self.assertEqual(one('Our average client has stayed over four years.')[0]['scene'], {'id': 'timeline-bar', 'labels': ['four years'], 'items': ['stayed']})

    def test_brand_terms(self):
        v = one('That is what Quarry Ridge did with it.', vocabulary={'Corey Ridge': 'Quarry Ridge', '5,201,000': '50, 200, 1,000'})
        self.assertEqual(v[0]['scene'], {'id': 'keyword-pill', 'keyword': 'Quarry Ridge'})
        self.assertEqual(v[0]['why']['trigger'], 'brand term')
        self.assertEqual(one('That is what Quarry Ridge did with it.'), [])

    def test_nothing_fires_without_its_spoken_value(self):
        for line in ['We got a lot more reviews this year.', 'They were booked solid on the calendar all month.', 'The first month is free and there is no contract.',
                     'There are a few things you should know about it.', 'It costs way less than you think it does.', 'One day you open your phone and the one job is there.',
                     'First month is on us and second place is fine.', 'We do this in the 90s style.']:
            self.assertEqual(one(line), [], line)
        self.assertEqual(op.plan([], 0, 30), [])


class Rules(unittest.TestCase):
    def test_timing_on_a_long_talk(self):
        w = words(TALK, start=0.1)
        v = op.plan(w, 0, w[-1]['end'] + 0.3, hook_end=5.0)
        self.assertGreaterEqual(len(v), 4)
        check_timing(self, w, v, w[-1]['end'] + 0.3, 5.0)
        check_verbatim(self, w, v)

    def test_opening_and_ending_stay_clear(self):
        w = words('It is $297 a month. ' + FILL + ' ' + FILL + ' And it made 18 grand.', start=0.1)
        left = []
        self.assertEqual(op.plan(w, 0, w[-1]['end'] + 0.3, skipped=left), [])
        self.assertEqual([s['why'] for s in left], ['in the opening, where the hook title is', 'too close to the end'])
        # A long hook title pushes the first overlay back.
        w = words(FILL[:40] + ' it made 18 grand for them. ' + FILL + ' ' + FILL, start=0.1)
        self.assertEqual(len(op.plan(w, 0, w[-1]['end'])), 1)
        self.assertEqual(op.plan(w, 0, w[-1]['end'], hook_end=8.0), [])

    def test_not_before_the_word_even_in_a_long_sentence(self):
        # The old pill opened with its sentence, seconds before the figure.
        w = words(f'{FILL} Obviously, if you are out there every single week doing five, 10, $20,000 jobs, that is easy. {FILL}', start=0.1)
        at = next(x['start'] for x in w if x['text'].startswith('$20,000'))
        v = op.plan(w, 0, w[-1]['end'])
        self.assertEqual(v[0]['start'], at)
        base = {'durationSeconds': w[-1]['end'], 'video': 'x.mp4'}
        for mode in ('auto', 'basic'):
            pill = [x for x in run.short_props(base, w, '', 'overlay', mode)['visuals'] if x['scene'].get('keyword') == '$20,000']
            self.assertEqual(len(pill), 1)
            self.assertGreaterEqual(pill[0]['start'], at - 1e-6)
            self.assertLessEqual(pill[0]['start'], at + 0.3)

    def test_spacing_and_cap(self):
        w = words(FILL + ' ' + ' '.join(f'Then it made {n} grand for them right there.' for n in range(11, 31)) + ' ' + FILL, start=0.1)
        length = w[-1]['end'] + 0.3
        left = []
        v = op.plan(w, 0, length, skipped=left)
        check_timing(self, w, v, length)
        self.assertTrue(all(b['start'] - a['start'] >= op.SPACING - 1e-6 for a, b in zip(v, v[1:])))
        self.assertTrue(any(s['why'] == 'too close to a stronger overlay' for s in left))
        # A short clip gets fewer, however much is said.
        self.assertLessEqual(len(op.plan(w, 0, 17.9)), 2)

    def test_variety_and_determinism(self):
        w = words(FILL + ' ' + ' '.join(f'Then it made {n} grand for them. {FILL}' for n in (11, 12, 13)), start=0.1)
        v = op.plan(w, 0, w[-1]['end'] + 0.3)
        self.assertEqual(ids(v), ['stat-pop', 'keyword-pill', 'stat-pop'])
        self.assertEqual(json.dumps(v), json.dumps(op.plan([dict(x) for x in w], 0, w[-1]['end'] + 0.3)))
        check_verbatim(self, w, v)

    def test_times_are_measured_from_the_start_of_the_short(self):
        w = words(TALK, start=100.1)
        a, b = op.plan(w, 100, w[-1]['end'] + 0.3), op.plan(words(TALK, start=0.1), 0, w[-1]['end'] - 100 + 0.3)
        self.assertEqual([(x['start'], x['end'], x['scene']) for x in a], [(x['start'], x['end'], x['scene']) for x in b])
        # Words outside the range are never used.
        self.assertEqual(op.plan(w, 0, 50), [])

    def test_every_overlay_says_why(self):
        for v in one('Quarry Ridge went from 55 to 150 reviews in 120 days.'):
            self.assertEqual(v['mode'], 'float')
            self.assertEqual(v['why']['words'], 'from 55 to 150 reviews')
            self.assertEqual(v['why']['trigger'], 'review count')
            self.assertIn('review-stars: 150 reviews (from 55)', op.describe([v])[0])

    @unittest.skipUnless(all(p.exists() for p in REAL), 'local footage transcripts are not in the repo')
    def test_real_transcripts(self):
        vocabulary = json.loads((ROOT / 'brand.config.json').read_text())['vocabulary']
        total = 0
        for p in REAL:
            w = json.loads(p.read_text())['words']
            length = w[-1]['end'] + 0.35
            v = op.plan(w, 0, length, vocabulary, hook_end=5.0)
            check_timing(self, w, v, length, 5.0); check_verbatim(self, w, v)
            self.assertEqual(v, op.plan(w, 0, length, vocabulary, hook_end=5.0))
            if p != REAL[-1]:   # the full talk has two bare prices in a row, which can only be drawn one way
                self.assertTrue(all(a != b for a, b in zip(ids(v), ids(v)[1:])))
            total += len(v)
        self.assertGreaterEqual(total, 12)


class Placement(unittest.TestCase):
    def test_keeps_off_the_face_and_the_captions(self):
        v = one('And it is $297 a month.')
        op.place(v, boxes=[(600, 1480)])
        self.assertEqual(v[0]['scene']['position'], 'top')
        self.assertNotIn('covers_face_px', v[0]['why'])
        # A face high in the frame leaves the top to it; the overlay never lands on the captions either.
        v = one('And it is $297 a month.')
        op.place(v, boxes=[(150, 700)])
        self.assertEqual(v[0]['scene']['position'], 'bottom')
        a, b = op.band('bottom', op.height(v[0]['scene']))
        self.assertLessEqual(b, op.CAPTIONS[0])

    def test_a_card_too_tall_for_the_gap_becomes_the_small_pill(self):
        v = one('They booked 12 appointments this week alone.')
        op.place(v, boxes=[(560, 1500)])
        self.assertEqual(v[0]['scene'], {'id': 'keyword-pill', 'keyword': '12 appointments', 'position': 'top'})
        self.assertIn('swapped', v[0]['why'])
        w = words(f'{FILL} They booked 12 appointments this week alone. {FILL}', start=0.1)
        check_verbatim(self, w, v); check_timing(self, w, v, w[-1]['end'] + 0.3)

    def test_no_face_data_leaves_the_default_position(self):
        v = one('And it is $297 a month.')
        self.assertNotIn('position', op.place(v)[0]['scene'])
        self.assertNotIn('position', op.place(v, boxes=[])[0]['scene'])


class RunFlag(unittest.TestCase):
    def setUp(self):
        self.w = words(TALK, start=0.1)
        self.base = {'durationSeconds': self.w[-1]['end'] + 0.3, 'video': 'x.mp4'}

    def test_auto_basic_and_off(self):
        auto = run.short_props(self.base, self.w, '', 'overlay', 'auto')
        basic = run.short_props(self.base, self.w, '', 'overlay', 'basic')
        off = run.short_props(self.base, self.w, '', 'overlay', 'off')
        self.assertGreater(len(set(ids(auto['visuals']))), 2)
        self.assertEqual(set(ids(basic['visuals'])), {'keyword-pill'})
        self.assertEqual([v['scene']['keyword'] for v in basic['visuals']], ['$297'])
        self.assertEqual(off['visuals'], [])
        for p in (auto, basic, off):
            self.assertEqual(p['hook']['text'], FILL)
            self.assertTrue(all(v['mode'] == 'float' and v['start'] > p['hook']['end'] for v in p['visuals']))
            self.assertTrue(p['effects'])
        self.assertEqual(run.short_props(self.base, self.w, ''), auto)   # auto is the default

    def test_split_style_still_uses_its_panel(self):
        for mode in ('auto', 'basic'):
            p = run.short_props(self.base, self.w, '', 'split', mode)
            self.assertEqual({v['mode'] for v in p['visuals']}, {'panel'})
            self.assertEqual({v['scene']['id'] for v in p['visuals']}, {'typing-animation'})
            self.assertEqual(p['captionPlace'], 'seam')
        self.assertEqual(len(run.short_props(self.base, self.w, '', 'split', 'off')['visuals']), 1)   # the hook panel stays

    def test_report_note_lists_what_was_added(self):
        left = []
        p = run.short_props(self.base, self.w, '', 'overlay', 'auto', None, None, left)
        note = run.overlay_note('short-01', p, left)
        self.assertEqual(len(note['added']), len(p['visuals']))
        self.assertIn('short-01: %d overlay(s) added' % len(p['visuals']), note['note'])
        self.assertIn('review-stars "150 reviews (from 55)"', note['note'])
        self.assertTrue(all('said at' in line for line in note['added']))

    def test_flag_is_accepted(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            run.main(['missing.mp4', '--overlays', 'everything'])
        with self.assertRaises(SystemExit) as e:
            run.main(['missing.mp4', '--overlays', 'basic'])
        self.assertIn('No such file', str(e.exception))


if __name__ == '__main__':
    unittest.main()
