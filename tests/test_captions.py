"""Captions written per platform (scripts/captions.py), and how the schedule, the review page, the app and the sender use them.

Nothing here renders, calls a network or touches a real run: the pre-call run's saved words are only read.
"""
import datetime, hashlib, json, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import captions, run, social_drafts
from test_app import AppCase, POSTS

ROOT = Path(__file__).resolve().parents[1]
PRE_CALL = ROOT / 'out' / 'runs' / 'pre-call'
BRAND = {'handle': '@theleadventures', 'url': 'theleadventure.com', 'cta_slide': 'Want more like this? Follow along.'}
ALL = list(captions.PLATFORMS)
# What he said in three shorts of the pre-call video (out/runs/pre-call/work/clips.json), kept here so the tests run without the run folder.
REFUND = ("You get a 10-day, no questions refund, and you own your data. Our average client has stayed over four years. Maybe you're thinking, I don't have time for this. "
          "You'd think this means more work for you. It's the opposite. The system texts back missed calls for you. It follows up with every lead. It asks your happy customers for reviews.")
SPEED = ("Spa Pro Toledo caught eight leads they would have lost without lifting a finger. Or does the website really matter? You'd think any site works, but a slow site loses calls. "
         "A pressure washing company's old site scored 69 on Google speed test. The one we built scores in the 90s. And how fast does this happen? "
         "The system is live in 72 hours and your website within seven days. If we miss that, your first month is free. So what does it cost? "
         "Most people think a system like this runs a few thousand a month. Think about everything you're getting. "
         "Your website, your reviews, reactivation campaigns, three-click ads, missed call text back, all your leads and customers in one place. "
         "And we optimize your Google business profile for you. It replaces the review apps and job software you're paying for right now. And it's $297 a month. No contract.")
PRICE = ("We waive the $1,000 setup fee and you don't pay a dime until your website and system are up and running. If one old customer books one job, it's paid for. "
         "Obviously, if you're doing five, 10, $20,000 jobs, that's a no-brainer. Before our call, do one thing. Reply to my message with a rough number. "
         "How many past customers do you have? 50, 200, 1,000, just a guess. I'll use it to show you on the call what your list is worth in dollars.")
OFFER = ("So I know the problem. You do great work, but the phone's quiet some weeks. Here's what you get. A website that gets you calls. "
         "A review system that gets you more five-star reviews on Google. Reactivation campaigns that wake up your old customer list. "
         "And ads you can launch in three clicks, built from hundreds of proven offers. All in one system. Now, this isn't for everybody. To work with us, you need three things. "
         "First, you need an LLC or a registered business. Second, you need a Google business profile. It's fine if it needs work. We'll fix that. "
         "Third, you're an owner operator doing under $3 million a year. That's where this system makes the biggest difference.")
REAL = {'refund': REFUND, 'speed': SPEED, 'price': PRICE, 'offer': OFFER}


def real_texts():
    """Every text to test on: the ones above, plus what the pre-call run saved when it is on this computer."""
    out = dict(REAL)
    if (PRE_CALL / 'work' / 'clips.json').is_file():
        out.update({c['id']: c['transcript'] for c in json.loads((PRE_CALL / 'work' / 'clips.json').read_text(encoding='utf-8'))})
    if (PRE_CALL / 'schedule.json').is_file():
        out.update({'saved-' + p['id']: p['text'] for p in json.loads((PRE_CALL / 'schedule.json').read_text(encoding='utf-8'))['posts']})
    if (PRE_CALL / 'work' / 'edited.json').is_file():
        whole = ' '.join(w['text'] for w in json.loads((PRE_CALL / 'work' / 'edited.json').read_text(encoding='utf-8'))['words'])
        said = captions.sentences(whole)
        out.update({f'from-{i:02d}': ' '.join(said[i:]) for i in range(len(said))})  # a caption starting at every sentence of the talk
    return out


def split(text, brand=BRAND):
    """(his sentences, brand lines) of a caption."""
    lines = set(filter(None, captions.brand_lines(brand).values()))
    said, fixed = [], []
    for para in re.split(r'\n+', text):
        for line in lines:
            if para == line or para.endswith(' ' + line):
                fixed.append(line); para = para[:-len(line)].strip()
        said += captions.sentences(para) if para else []
    return said, fixed


class Sentences(unittest.TestCase):
    def test_splits_on_full_stops_but_not_inside_figures_or_titles(self):
        self.assertEqual(captions.sentences('It cost $1,000.50 to fix. Dr. Lee said so! Did it work? Yes.'), ['It cost $1,000.50 to fix.', 'Dr. Lee said so!', 'Did it work?', 'Yes.'])
        self.assertEqual(len(captions.sentences(PRICE)), 8)
        self.assertIn("Obviously, if you're doing five, 10, $20,000 jobs, that's a no-brainer.", captions.sentences(PRICE))

    def test_a_cut_off_last_piece_is_left_out(self):
        self.assertEqual(captions.sentences('We answer every call. And then we'), ['We answer every call.'])
        self.assertEqual(captions.sentences('Only this with no stop'), ['Only this with no stop'])
        self.assertEqual(captions.sentences('  '), [])

    def test_a_dangling_first_word_is_dropped_and_nothing_else_changes(self):
        self.assertEqual(captions.opener("So I know the problem."), "I know the problem.")
        self.assertEqual(captions.opener("And it's $297 a month."), "It's $297 a month.")
        self.assertEqual(captions.opener("But, a slow site loses calls."), "A slow site loses calls.")
        self.assertEqual(captions.opener("And so we built it."), "We built it.")
        for kept in ('So many owners miss calls.', 'So far, so good.', 'Sold out in a day.', 'Android phones work too.', 'Butter costs more now.'):
            self.assertEqual(captions.opener(kept), kept)


class Titles(unittest.TestCase):
    def test_a_title_is_the_first_sentence_without_its_full_stop(self):
        self.assertEqual(captions.headline('You get a 10-day, no questions refund, and you own your data.'), 'You get a 10-day, no questions refund, and you own your data')
        self.assertEqual(captions.headline('Or does the website really matter?'), 'Or does the website really matter?')
        self.assertEqual(captions.headline('So what does it cost?'), 'What does it cost?')

    def test_a_long_title_is_cut_to_a_whole_clause_never_a_hanging_word(self):
        long = "We waive the $1,000 setup fee and you don't pay a dime until your website and system are up and running."
        self.assertEqual(captions.headline(long, 90), "We waive the $1,000 setup fee and you don't pay a dime")
        self.assertEqual(run.title(PRICE), "We waive the $1,000 setup fee and you don't pay a dime")
        self.assertEqual(captions.headline('They sell you ads to find brand new strangers, which is the most expensive customer there is, and it never stops costing you money.', 90),
                         'They sell you ads to find brand new strangers')
        for limit in (30, 45, 60, 90):
            for text in real_texts().values():
                for s in captions.sentences(text):
                    t = captions.headline(s, limit)
                    self.assertLessEqual(len(t), limit)
                    self.assertTrue(captions.opener(s).startswith(t), (t, s))      # only ever the start of what he said
                    self.assertTrue(t == captions.opener(s).rstrip('.') or captions.opener(s)[len(t)] in ' ,;:', (t, s))  # never part of a word
                    self.assertIsNone(captions.LEFT_HANGING.search(t) if len(t) < len(captions.opener(s).rstrip('.')) and ' ' in t else None, (t, s))

    def test_run_title_and_caption_keep_working(self):
        text = 'Most companies do it backwards. ' * 30
        self.assertEqual(run.title(text), 'Most companies do it backwards')
        self.assertTrue(run.caption(text).endswith('backwards.'))
        self.assertLessEqual(len(run.caption(text)), 420)
        self.assertEqual(run.caption('Hello there. More.'), 'Hello there. More.')
        self.assertEqual(run.title(''), '')


class Rules(unittest.TestCase):
    """Each platform's shape, on what he really said."""
    def got(self, text, kind='short', hook=None, platforms=ALL):
        return captions.for_platforms(text, platforms, kind, BRAND, hook)

    def test_youtube_short(self):
        for text in (REFUND, SPEED, PRICE):
            y = self.got(text)['youtube']
            self.assertLessEqual(len(y['title']), 90)
            self.assertFalse(y['title'].endswith('.'))
            said, fixed = split(y['text'])
            self.assertTrue(2 <= len(said) <= 4, said)
            self.assertEqual(fixed, ['See more at https://theleadventure.com'])
            self.assertTrue(y['text'].endswith('\n\nSee more at https://theleadventure.com'))
        self.assertEqual(self.got(REFUND)['youtube']['title'], 'You get a 10-day, no questions refund, and you own your data')

    def test_tiktok_is_one_or_two_short_sentences(self):
        for text in real_texts().values():
            t = self.got(text, platforms=['tiktok'])['tiktok']['text']
            self.assertLessEqual(len(t), 150, t)
            self.assertTrue(1 <= len(captions.sentences(t)) <= 2, t)
            self.assertRegex(t, r'[.!?]$')
            self.assertNotIn('\n', t)
        self.assertEqual(self.got(REFUND)['tiktok']['text'], 'You get a 10-day, no questions refund, and you own your data. Our average client has stayed over four years.')

    def test_instagram_opens_on_the_hook_alone_and_ends_on_the_follow_line(self):
        for text in (REFUND, SPEED, PRICE):
            first, body, last = self.got(text)['instagram']['text'].split('\n\n')
            self.assertEqual(first, captions.sentences(text)[0])      # the line shown before "more"
            self.assertTrue(2 <= len(captions.sentences(body)) <= 4, body)
            self.assertEqual(last, 'Follow @theleadventures for more.')
        self.assertEqual(self.got(REFUND)['instagram']['text'],
                         "You get a 10-day, no questions refund, and you own your data.\n\nOur average client has stayed over four years. Maybe you're thinking, I don't have time for this. "
                         "You'd think this means more work for you. It's the opposite.\n\nFollow @theleadventures for more.")

    def test_facebook_is_short_paragraphs_and_the_site(self):
        for text in (REFUND, SPEED, PRICE):
            *paras, last = self.got(text)['facebook']['text'].split('\n\n')
            self.assertEqual(last, 'See more at https://theleadventure.com')
            self.assertTrue(2 <= sum(len(captions.sentences(p)) for p in paras) <= 4)
            self.assertTrue(all(1 <= len(captions.sentences(p)) <= 2 for p in paras), paras)

    def test_linkedin_is_longer_in_short_paragraphs_with_the_brand_line_last(self):
        for text in (REFUND, SPEED, PRICE):
            got = self.got(text)
            *paras, last = got['linkedin']['text'].split('\n\n')
            self.assertEqual(paras[0], captions.sentences(text)[0])   # opens on the hook line, alone
            self.assertEqual(last, 'Want more like this? Follow along.')
            count = sum(len(captions.sentences(p)) for p in paras)
            self.assertTrue(5 <= count <= 8, paras)
            self.assertTrue(all(1 <= len(captions.sentences(p)) <= 2 for p in paras), paras)
            self.assertGreater(len(got['linkedin']['text']), len(got['facebook']['text']))

    def test_google_is_short_with_the_site_and_no_follow(self):
        for name, text in real_texts().items():
            g = self.got(text, 'carousel', platforms=['google'])['google']['text']
            self.assertLessEqual(len(g), 300, name)
            self.assertNotIn('follow', g.lower().replace('it follows up', ''), name)
            self.assertTrue(g.endswith('\nSee more at https://theleadventure.com'), g)
            self.assertRegex(g.rsplit('\n', 1)[0], r'[.!?]$')

    def test_pinterest_has_a_title_and_a_short_text(self):
        for text in real_texts().values():
            p = self.got(text, 'quote', platforms=['pinterest'])['pinterest']
            self.assertLessEqual(len(p['title']), 100)
            self.assertLessEqual(len(p['text']), 500)
            self.assertTrue(p['title'])

    def test_only_youtube_and_pinterest_carry_a_title(self):
        got = self.got(REFUND)
        self.assertEqual({p for p in got if 'title' in got[p]}, {'youtube', 'pinterest'})
        self.assertTrue(all(set(v) <= {'text', 'title'} and isinstance(v['text'], str) for v in got.values()))

    def test_a_full_video_gets_a_longer_description(self):
        long = self.got(SPEED, 'long', platforms=['youtube'])['youtube']
        said, fixed = split(long['text'])
        self.assertTrue(5 <= len(said) <= 8, said)
        self.assertEqual(fixed, ['See more at https://theleadventure.com'])
        self.assertLessEqual(len(long['title']), 90)

    def test_a_quote_card_stays_short_and_a_story_is_one_line(self):
        q = self.got(REFUND, 'quote', hook=captions.sentences(REFUND)[0])
        self.assertEqual(q['instagram']['text'], 'You get a 10-day, no questions refund, and you own your data.\n\nOur average client has stayed over four years.\n\nFollow @theleadventures for more.')
        self.assertLessEqual(len(split(q['linkedin']['text'])[0]), 4)
        self.assertEqual(self.got(REFUND, 'story', platforms=['instagram', 'facebook']), {p: {'text': 'You get a 10-day, no questions refund, and you own your data.'} for p in ('instagram', 'facebook')})

    def test_the_hook_must_be_one_of_his_sentences(self):
        at = "The system is live in 72 hours and your website within seven days."
        self.assertTrue(self.got(SPEED, hook=at)['instagram']['text'].startswith(at + '\n\nIf we miss that, your first month is free.'))
        self.assertEqual(self.got(SPEED, hook=at.rstrip('.'))['youtube']['title'], at.rstrip('.'))
        # A hook somebody wrote, that he never said, is not used.
        self.assertEqual(self.got(SPEED, hook='You will not believe this one trick!'), self.got(SPEED))


class Endings(unittest.TestCase):
    """Every text ends on a finished thought."""
    def fit(self, text, most, limit=5000):
        return captions.plain(text, limit, most)

    def test_a_set_up_line_with_nothing_after_it_is_dropped(self):
        self.assertEqual(self.fit("We answer every call. Here's what you get. A website that gets you calls.", 2), 'We answer every call.')
        self.assertEqual(self.fit("We answer every call. To work with us, you need three things. First, an LLC.", 2), 'We answer every call.')
        self.assertEqual(self.fit('It is simple. Before our call, do one thing. Reply to my message.', 2), 'It is simple.')
        self.assertEqual(self.fit('It is simple. Think about everything you are getting. Your website and your reviews.', 2), 'It is simple.')
        self.assertEqual(self.fit('It is simple. Here is the plan:', 2), 'It is simple.')
        # With what it sets up, it stays.
        self.assertEqual(self.fit("We answer every call. Here's what you get. A website that gets you calls.", 3), "We answer every call. Here's what you get. A website that gets you calls.")

    def test_a_set_up_line_cannot_be_the_whole_caption_when_there_is_more(self):
        text = "Here's what you get. A website that gets you calls. A review system that gets you more five-star reviews on Google. Reactivation campaigns that wake up your old customer list. And ads you can launch in three clicks."
        got = captions.for_platforms(text, ['tiktok'], 'short', BRAND)['tiktok']['text']
        self.assertEqual(got, 'A website that gets you calls. A review system that gets you more five-star reviews on Google.')
        # Nothing else was said: the line is all there is, so it is kept for a person to judge.
        self.assertEqual(captions.for_platforms("Here's what you get.", ['tiktok'], 'short', BRAND)['tiktok']['text'], "Here's what you get.")

    def test_a_question_is_dropped_when_its_answer_was_cut(self):
        self.assertEqual(self.fit('A slow site loses calls. And how fast does this happen? It is live in 72 hours.', 2), 'A slow site loses calls.')
        self.assertEqual(self.fit('A slow site loses calls. And how fast does this happen? It is live in 72 hours.', 3), 'A slow site loses calls. And how fast does this happen? It is live in 72 hours.')
        # The last thing he said can be a question.
        self.assertEqual(self.fit('Reply with a rough number. How many past customers do you have?', 5), 'Reply with a rough number. How many past customers do you have?')

    def test_a_thought_he_turns_round_needs_the_turn(self):
        self.assertEqual(self.fit("Our average client has stayed over four years. You'd think this means more work for you. It's the opposite. It texts back.", 2), 'Our average client has stayed over four years.')
        self.assertEqual(self.fit("We are different. They lock you in a contract and send you reports nobody reads. We don't. You own your data.", 2), 'We are different.')
        self.assertEqual(self.fit("We are different. An old site scored 69 on the speed test. The one we built scores in the 90s. It is fast.", 2), 'We are different.')
        self.assertEqual(self.fit("It works. You'd think any site works, but a slow site loses calls. A new one wins them.", 2), "It works. You'd think any site works, but a slow site loses calls.")

    def test_never_part_way_through_a_list(self):
        need = "This isn't for everybody. To work with us, you need three things. First, you need an LLC. Second, you need a Google profile. It's fine if it needs work. Third, you own the business. That's it."
        for most in (2, 3, 4, 5, 6):   # six would end on "Third...", but "That's it." belongs to it
            self.assertEqual(self.fit(need, most), "This isn't for everybody.", most)
        self.assertTrue(self.fit(need, 7).endswith("Third, you own the business. That's it."))
        items = "We keep it simple. Here's what you get. A website. A review system. Reactivation campaigns. And ads you can launch in three clicks. All in one system."
        for most in (2, 3, 4, 5, 6):
            self.assertEqual(self.fit(items, most), 'We keep it simple.', most)
        self.assertTrue(self.fit(items, 7).endswith('And ads you can launch in three clicks. All in one system.'))

    def test_every_real_caption_ends_on_a_full_sentence_and_never_opens_on_a_dangling_word(self):
        for name, text in real_texts().items():
            source = captions.sentences(text)
            for kind in ('short', 'quote', 'carousel', 'long'):
                for p, v in captions.for_platforms(text, ALL, kind, BRAND).items():
                    said, _ = split(v['text'])
                    self.assertTrue(said, (name, p))
                    self.assertRegex(said[-1], r'[.!?]$', (name, p))
                    self.assertNotRegex(v['text'], r'^(And|But|So)\b(?! (many|much|far|long|few|little|that)\b)', (name, p))
                    self.assertNotRegex(v.get('title', ''), r'^(And|But|So)\b(?! (many|much|far|long|few|little|that)\b)', (name, p))
                    if len(said) > 1:  # a single line is all that fitted or all there was
                        self.assertIsNone(captions.SETUP.search(said[-1]), (name, p, said[-1]))
                        if said[-1] != source[-1]:
                            self.assertFalse(said[-1].endswith('?'), (name, p, said[-1]))

    def test_one_sentence_too_long_for_the_platform_is_cut_to_a_clause(self):
        long = "We waive the setup fee for every single new customer this month and you don't pay a dime until your website and your whole system are up and running and bringing you calls."
        got = captions.for_platforms(long, ['tiktok'], 'short', BRAND)['tiktok']['text']
        self.assertEqual(got, "We waive the setup fee for every single new customer this month and you don't pay a dime.")
        self.assertLessEqual(len(got), 150)


class WordForWord(unittest.TestCase):
    def test_every_sentence_is_his_or_a_brand_line(self):
        lines = set(captions.brand_lines(BRAND).values())
        checked = 0
        for name, text in real_texts().items():
            source = captions.sentences(text)
            allowed = {*source, *(captions.opener(s) for s in source)}
            for kind in ('short', 'long', 'quote', 'carousel', 'story'):
                for p, v in captions.for_platforms(text, ALL, kind, BRAND).items():
                    said, fixed = split(v['text'])
                    for s in said:
                        self.assertIn(s, allowed, (name, kind, p))
                        checked += 1
                    self.assertLessEqual(len(fixed), 1, (name, kind, p))
                    self.assertTrue(set(fixed) <= lines)
                    # In the order he said them, with nothing skipped.
                    at = [source.index(s) if s in source else next(i for i, x in enumerate(source) if captions.opener(x) == s) for s in said]
                    self.assertEqual(at, list(range(at[0], at[0] + len(at))), (name, kind, p))
                    if 'title' in v:
                        self.assertTrue(any(captions.opener(s).startswith(v['title']) for s in source), (name, v['title']))
        self.assertGreater(checked, 300)  # more when the real run folder is on disk

    def test_limits_hold_on_every_platform(self):
        for name, text in real_texts().items():
            for kind in ('short', 'long', 'quote', 'carousel', 'story'):
                for p, v in captions.for_platforms(text, ALL, kind, BRAND).items():
                    self.assertLessEqual(len(v['text']), captions.LIMITS[p]['text'], (name, p))
                    self.assertLessEqual(len(v['text']), captions.AIM.get(p, {}).get('text', 10 ** 6), (name, p))
                    self.assertLessEqual(len(v.get('title', '')), captions.AIM.get(p, {}).get('title') or captions.LIMITS[p].get('title', 0), (name, p))
        self.assertTrue(all(captions.AIM[p][k] <= captions.LIMITS[p][k] for p in captions.AIM for k in captions.AIM[p]))
        self.assertEqual((captions.LIMITS['youtube']['title'], captions.LIMITS['pinterest'], captions.LIMITS['instagram']['text']), (100, {'text': 500, 'title': 100}, 2200))

    def test_no_hashtags_no_emojis_and_the_planner_is_never_named(self):
        for name, text in real_texts().items():
            for v in captions.for_platforms(text, ALL, 'short', BRAND).values():
                for words in (v['text'], v.get('title', '')):
                    self.assertNotIn('#', words, name)
                    self.assertIsNone(captions.EMOJI.search(words), name)
                    self.assertNotRegex(words.lower(), r'high\s*level|ghl', name)
        said = 'We answer every call. We built it on GoHighLevel for you. Follow us for more #roofing tips. It works \U0001F525 every time. You own your data.'
        dirty = {'handle': 'theleadventures', 'url': 'https://theleadventure.com', 'cta_slide': 'Want more? \U0001F449 Follow along. #leads'}
        for p, v in captions.for_platforms(said, ALL, 'short', dirty).items():
            self.assertNotRegex(v['text'], r'(?i)highlevel|#|\U0001F525|\U0001F449', p)
        got = captions.for_platforms(said, ['instagram', 'linkedin'], 'short', dirty)
        self.assertEqual(got['instagram']['text'], 'We answer every call.\n\nIt works every time. You own your data.\n\nFollow @theleadventures for more.')
        self.assertTrue(got['linkedin']['text'].endswith('You own your data.\n\nSee more at https://theleadventure.com'))  # a brand line with a hashtag is left off, never cleaned up into new words
        self.assertEqual(captions.brand_lines({'url': 'https://x.com', 'cta_slide': 'Built on HighLevel.'}), {'follow': '', 'site': 'See more at https://x.com', 'cta': ''})

    def test_the_same_words_in_give_the_same_words_out(self):
        for text in REAL.values():
            a = json.dumps(captions.for_platforms(text, ALL, 'short', BRAND, None), sort_keys=True)
            self.assertEqual(a, json.dumps(captions.for_platforms(text, ALL, 'short', dict(BRAND), None), sort_keys=True))

    def test_odd_input_never_breaks(self):
        self.assertEqual(captions.for_platforms('', ['instagram'], 'short', BRAND), {'instagram': {'text': ''}})
        self.assertEqual(captions.for_platforms('No stop at all', ['tiktok', 'x'], 'quote', None), {'tiktok': {'text': 'No stop at all'}, 'x': {'text': 'No stop at all'}})
        self.assertEqual(captions.for_platforms('One line.', ['instagram', 'facebook', 'linkedin', 'google'], 'quote', {}), {p: {'text': 'One line.'} for p in ('instagram', 'facebook', 'linkedin', 'google')})
        self.assertEqual(captions.for_platforms('A quote here.', ['instagram'], 'quote', BRAND)['instagram']['text'], 'A quote here.\n\nFollow @theleadventures for more.')


SHORT = {'file': 'shorts/short-01-instagram.mp4', 'text': REFUND, 'start': 0, 'end': 19.0, 'hook_score': 76}
PACK = {'template': 'frame', 'cta': 'Follow.', 'quotes': [{'text': 'To work with us, you need three things.'}, {'text': 'Our average client has stayed over four years.'}],
        'carousel': [{'text': s} for s in captions.sentences(REFUND)[:4]]}


class Schedule(unittest.TestCase):
    def build(self, root, shorts=(SHORT,), pack=PACK, long_video=None, **more):
        return run.build_schedule(Path(root), list(shorts), long_video, pack, datetime.date(2027, 1, 4), ['12:15'], 'America/New_York', brand=BRAND, **more)

    def test_every_post_has_words_for_its_platforms_and_keeps_its_one_text(self):
        with tempfile.TemporaryDirectory() as d:
            s = self.build(d, long_video={'file': 'long/x.mp4', 'text': SPEED, 'seconds': 120.0})
        self.assertEqual([p['id'] for p in s['posts']], ['long-01', 'short-01', 'carousel-01', 'quote-01', 'quote-02'])
        for p in s['posts']:
            self.assertTrue(p['text'].strip())
            self.assertTrue(set(p['platforms']) <= set(p['texts']), p['id'])
            self.assertTrue(all(set(v) <= {'text', 'title'} and v['text'].strip() for v in p['texts'].values()))
            self.assertNotIn('source', p); self.assertNotIn('hook', p)
        by = {p['id']: p for p in s['posts']}
        self.assertEqual(by['short-01']['text'], REFUND)   # the fallback is what it always was
        self.assertEqual(by['short-01']['title'], by['short-01']['texts']['youtube']['title'])
        self.assertEqual(by['short-01']['texts']['tiktok']['text'], 'You get a 10-day, no questions refund, and you own your data. Our average client has stayed over four years.')
        self.assertIn('linkedin', by['short-01']['texts'])  # ready if it is switched on in review
        self.assertEqual(list(by['long-01']['texts']), ['youtube'])
        # A quote said in a short carries on with his next line. One that is nowhere else stays as it is.
        self.assertEqual(by['quote-02']['text'], 'Our average client has stayed over four years.')
        self.assertEqual(by['quote-01']['texts']['instagram']['text'], 'To work with us, you need three things.\n\nFollow @theleadventures for more.')
        self.assertTrue(by['carousel-01']['texts']['linkedin']['text'].startswith('You get a 10-day, no questions refund, and you own your data.\n\n'))
        self.assertEqual(json.loads(json.dumps(s)), s)      # plain data, saved and read back the same

    def test_the_brand_file_is_used_when_no_brand_is_passed(self):
        with tempfile.TemporaryDirectory() as d:
            s = run.build_schedule(Path(d), [SHORT], None, None, datetime.date(2027, 1, 4), ['12:15'], 'UTC')
        handle = json.loads((run.ROOT / 'brand.config.json').read_text(encoding='utf-8')).get('handle') if (run.ROOT / 'brand.config.json').exists() else None
        if handle:
            self.assertTrue(s['posts'][0]['texts']['instagram']['text'].endswith(f'Follow {handle} for more.'))

    def test_covers_and_story_cards_are_picked_up_by_file_name(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            plain = self.build(root)
            self.assertTrue(all('cover' not in p and p['kind'] != 'story' for p in plain['posts']))
            (root / 'shorts').mkdir(); (root / 'cards' / 'frame').mkdir(parents=True)
            (root / 'shorts' / 'short-01-cover.jpg').write_bytes(b'0')
            for n in ('story-01.png', 'story-02.png', 'story-09.png', 'story-x.png', 'story-03.jpg'):
                (root / 'cards' / 'frame' / n).write_bytes(b'0')
            s = self.build(root)
            by = {p['id']: p for p in s['posts']}
            self.assertEqual(by['short-01']['cover'], 'shorts/short-01-cover.jpg')
            stories = [p for p in s['posts'] if p['kind'] == 'story']
            self.assertEqual([(p['id'], p['media'], p['include'], p['platforms']) for p in stories],
                             [(f'story-{n}', [f'cards/frame/story-{n}.png'], False, ['instagram', 'facebook']) for n in ('01', '02', '09')])
            self.assertEqual((by['story-02']['text'], by['story-02']['when']), (by['quote-02']['text'], by['quote-02']['when']))
            self.assertEqual(by['story-02']['texts'], {p: {'text': 'Our average client has stayed over four years.'} for p in ('instagram', 'facebook')})
            self.assertEqual(by['story-09']['when'], by['carousel-01']['when'])   # no card with that number: the carousel's words and day
            # The posts that were there before are the same, in the same order, on the same days.
            strip = lambda posts: [{k: v for k, v in p.items() if k != 'cover'} for p in posts if p['kind'] != 'story']
            self.assertEqual(strip(s['posts']), strip(plain['posts']))
            self.assertEqual(s['posts'][-3:], stories)

    def test_three_styles_share_words_and_fall_back_to_the_shorts_cover(self):
        styles = {v: {'file': f'shorts/short-01-{v}-instagram.mp4'} for v in ('educational', 'energy', 'premium')}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); (root / 'shorts').mkdir()
            (root / 'shorts' / 'short-01-cover.jpg').write_bytes(b'0'); (root / 'shorts' / 'short-01-premium-cover.jpg').write_bytes(b'0')
            s = self.build(root, shorts=[{**SHORT, 'variant': 'energy', 'variants': styles}], pack=None)
        self.assertEqual({p['id']: p['cover'] for p in s['posts']}, {'short-01-energy': 'shorts/short-01-cover.jpg', 'short-01-educational': 'shorts/short-01-cover.jpg', 'short-01-premium': 'shorts/short-01-premium-cover.jpg'})
        self.assertEqual(len({json.dumps(p['texts'], sort_keys=True) for p in s['posts']}), 1)

    @unittest.skipUnless((PRE_CALL / 'schedule.json').is_file() and (PRE_CALL / 'work' / 'clips.json').is_file(), 'the pre-call run is not on this computer')
    def test_the_pre_call_run_keeps_its_words_and_gains_texts(self):
        old = json.loads((PRE_CALL / 'schedule.json').read_text(encoding='utf-8'))
        clips = {c['id']: c for c in json.loads((PRE_CALL / 'work' / 'clips.json').read_text(encoding='utf-8'))}
        order = sorted(clips.values(), key=lambda c: next(i for i, p in enumerate(p for p in old['posts'] if p['kind'] == 'short') if c['transcript'].startswith(p['text'][:40])))
        shorts = [{'file': f'shorts/short-{i:02d}-instagram.mp4', 'text': c['transcript'], 'start': c['start'], 'end': c['end'], 'hook_score': 1} for i, c in enumerate(order, 1)]
        pack = json.loads((PRE_CALL / 'cards' / 'plan.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as d:
            s = run.build_schedule(Path(d), shorts, None, pack, datetime.date(2026, 12, 30), ['12:15'], 'America/New_York', brand=BRAND)
        self.assertEqual([(p['id'], p['text'], p['when'], p['platforms']) for p in s['posts']], [(p['id'], p['text'], p['when'], p['platforms']) for p in old['posts']])
        self.assertTrue(all(set(p['platforms']) <= set(p['texts']) for p in s['posts']))


class Sending(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.folder = Path(self.dir.name)
        (self.folder / 'v.mp4').write_bytes(b'0'); (self.folder / 'a.png').write_bytes(b'0')
        self.accounts = {p: p.upper() for p in ('instagram', 'facebook', 'tiktok', 'youtube', 'linkedin', 'google')}
        self.now = datetime.datetime(2027, 1, 1, tzinfo=datetime.timezone.utc)
        self.old = {'approved': True, 'timezone': 'America/New_York', 'posts': [
            {'id': 'short-01', 'kind': 'short', 'text': 'Watch this.', 'title': 'Watch', 'video': 'short', 'media': ['v.mp4'], 'platforms': ['instagram', 'tiktok', 'youtube'], 'when': '2027-01-04T12:15'},
            {'id': 'quote-01', 'kind': 'quote', 'text': 'Track every call.', 'media': ['a.png'], 'platforms': ['instagram', 'linkedin', 'google'], 'when': '2027-01-05T12:15'}]}

    def tearDown(self):
        self.dir.cleanup()

    def plan(self, schedule, **more):
        items, skipped = social_drafts.plan_items(schedule, self.accounts, 'U', self.folder, now=self.now, **more)
        return {(i['post'], i['platform']): i for i in items}, skipped

    def test_each_platform_gets_its_own_words_and_title(self):
        new = json.loads(json.dumps(self.old))
        new['posts'][0]['texts'] = {'instagram': {'text': 'For Instagram.'}, 'tiktok': {'text': 'For TikTok.'}, 'youtube': {'text': 'For YouTube.', 'title': 'The YouTube title'}}
        new['posts'][1]['texts'] = {'instagram': {'text': 'Card on Instagram.'}, 'linkedin': {'text': '  '}, 'google': 'not a dict'}
        by, skipped = self.plan(new)
        self.assertEqual(skipped, [])
        self.assertEqual({k: v['payload']['summary'] for k, v in by.items()}, {
            ('short-01', 'instagram'): 'For Instagram.', ('short-01', 'tiktok'): 'For TikTok.', ('short-01', 'youtube'): 'For YouTube.',
            ('quote-01', 'instagram'): 'Card on Instagram.', ('quote-01', 'linkedin'): 'Track every call.', ('quote-01', 'google'): 'Track every call.'})  # blank or broken: the one text
        self.assertEqual(by[('short-01', 'youtube')]['payload']['youtubePostDetails']['title'], 'The YouTube title')
        new['posts'][0]['texts']['youtube'] = {'text': 'For YouTube.'}
        self.assertEqual(self.plan(new)[0][('short-01', 'youtube')]['payload']['youtubePostDetails']['title'], 'Watch')   # no title of its own: the post's
        self.assertEqual(social_drafts.words_for(new['posts'][0], 'facebook'), ('Watch this.', 'Watch'))

    def test_an_old_schedule_sends_exactly_what_it_did(self):
        by, skipped = self.plan(self.old)
        self.assertEqual(skipped, [])
        self.assertEqual(by[('short-01', 'youtube')]['payload'], {'accountIds': ['YOUTUBE'], 'summary': 'Watch this.', 'status': 'draft', 'userId': 'U', 'type': 'reel',
                                                                  'media': [{'url': str(self.folder / 'v.mp4'), 'type': 'video/mp4'}],
                                                                  'youtubePostDetails': {'type': 'short', 'title': 'Watch', 'privacyLevel': 'public'}})
        self.assertEqual(by[('quote-01', 'google')]['payload'], {'accountIds': ['GOOGLE'], 'summary': 'Track every call.', 'status': 'draft', 'userId': 'U', 'type': 'post',
                                                                 'media': [{'url': str(self.folder / 'a.png'), 'type': 'image/png'}], 'gmbPostDetails': {'gmbEventType': 'STANDARD'}})
        # The ledger key, worked out the way it was before captions were written per platform. A sent post is never sent twice.
        key = lambda post, platform, when=None: hashlib.sha256(json.dumps([post['id'], platform, post['text'], 'scheduled' if when else 'draft', when, [Path(m).name for m in post['media']]], sort_keys=True).encode()).hexdigest()[:16]
        for post in self.old['posts']:
            for platform in post['platforms']:
                self.assertEqual(by[(post['id'], platform)]['key'], key(post, platform))
        later, _ = self.plan(self.old, scheduled=True)
        self.assertEqual(later[('short-01', 'tiktok')]['key'], key(self.old['posts'][0], 'tiktok', '2027-01-04T17:15:00.000Z'))
        # Words of its own that are the same as the one text change nothing either.
        same = json.loads(json.dumps(self.old))
        for post in same['posts']:
            post['texts'] = {p: {'text': post['text']} for p in post['platforms']}
        self.assertEqual({k: (v['key'], v['payload']) for k, v in self.plan(same)[0].items()}, {k: (v['key'], v['payload']) for k, v in by.items()})

    def test_a_post_with_no_words_anywhere_is_left_out(self):
        empty = json.loads(json.dumps(self.old))
        empty['posts'][0]['text'] = ''
        self.assertEqual({k[0] for k in self.plan(empty)[0]}, {'quote-01'})
        empty['posts'][0]['texts'] = {'tiktok': {'text': 'Only here.'}}
        by, skipped = self.plan(empty)
        self.assertEqual([k for k in by if k[0] == 'short-01'], [('short-01', 'tiktok')])
        self.assertEqual(skipped, ['short-01: no words written for instagram', 'short-01: no words written for youtube'])

    def test_a_built_schedule_sends_the_words_written_for_each_platform(self):
        (self.folder / 'shorts').mkdir(); (self.folder / 'shorts' / 'short-01-instagram.mp4').write_bytes(b'0')
        s = run.build_schedule(self.folder, [SHORT], None, None, datetime.date(2027, 1, 4), ['12:15'], 'America/New_York', brand=BRAND)
        by, _ = self.plan(s)
        post = s['posts'][0]
        self.assertEqual({k[1]: v['payload']['summary'] for k, v in by.items()}, {p: post['texts'][p]['text'] for p in post['platforms']})
        self.assertEqual(len({v['payload']['summary'] for v in by.values()}), 3)   # youtube and facebook share words here; the others differ
        self.assertEqual(by[('short-01', 'youtube')]['payload']['youtubePostDetails']['title'], 'You get a 10-day, no questions refund, and you own your data')


class ReviewPage(unittest.TestCase):
    page = (Path(run.__file__).with_name('run-review.html')).read_text(encoding='utf-8')

    def test_the_counter_uses_the_same_limits_as_the_writer(self):
        table = re.search(r'const LIMIT=(\{.*?\}\})\n', self.page).group(1)
        got = json.loads(re.sub(r'(\w+):', r'"\1":', table))
        want = {p: {**v, **({'aim': captions.AIM[p]['text']} if 'text' in captions.AIM.get(p, {}) else {})} for p, v in captions.LIMITS.items()}
        self.assertEqual(got, want)

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_edits_save_into_texts_and_same_for_all_copies_one_to_the_rest(self):
        model = re.search(r'<script id="model">(.*?)</script>', self.page, re.S).group(1)
        styles = {v: {'file': f'shorts/short-01-{v}-instagram.mp4'} for v in ('educational', 'energy', 'premium')}
        with tempfile.TemporaryDirectory() as d:
            s = run.build_schedule(Path(d), [{**SHORT, 'variant': 'energy', 'variants': styles}], None, {**PACK, 'carousel': []}, datetime.date(2027, 1, 4), ['12:15'], 'UTC', brand=BRAND)
        old = {'id': 'old-01', 'text': 'One text.', 'title': 'Old title', 'platforms': ['instagram', 'youtube'], 'media': ['v.mp4']}
        js = f"""{model};const s={json.dumps(s)},old={json.dumps(old)},out={{}};
const q=s.posts.find(p=>p.id==='quote-01');
out.before=[model.words(q,'instagram'),model.words(q,'google'),model.words(q,'x')];
model.write(q,'instagram','text','Edited for Instagram.');out.edited=[q.texts.instagram.text,q.texts.linkedin.text===model.words(q,'linkedin'),q.text];
model.write(q,'instagram','text','   ');out.blank=model.words(q,'instagram');
model.write(q,'linkedin','text','Everywhere now.');model.sameForAll(q,'linkedin');out.same=[q.text,...new Set(Object.values(q.texts).map(t=>t.text))];out.keys=Object.keys(q.texts).sort();
const m=model.main(s,'short-01');model.write(m,'youtube','title','New title');model.write(m,'tiktok','text','Short one.');
model.share(s,'short-01','texts',JSON.parse(JSON.stringify(m.texts)));
out.group=model.of(s,'short-01').map(p=>[p.texts.youtube.title,p.texts.tiktok.text,p.texts.youtube.text===m.texts.youtube.text]);out.heading=model.heading(m,'youtube');
out.old=[model.words(old,'instagram'),model.heading(old,'youtube'),old.texts===undefined];
model.write(old,'youtube','title','T');out.oldAfter=[old.texts,model.words(old,'instagram')];
out.round=JSON.stringify(JSON.parse(JSON.stringify(s)))===JSON.stringify(s);
console.log(JSON.stringify(out))"""
        r = subprocess.run(['node', '-e', js], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        quote = next(p for p in s['posts'] if p['id'] == 'quote-01')
        self.assertEqual(got['before'], [quote['texts']['instagram']['text'], quote['texts']['google']['text'], quote['text']])   # a platform with no words of its own shows the one text
        self.assertEqual(got['edited'], ['Edited for Instagram.', True, quote['text']])       # one platform changes, the others and the one text stay
        self.assertEqual(got['blank'], quote['text'])                                         # emptied: back to the one text, as the sender does
        self.assertEqual(got['same'], ['Everywhere now.', 'Everywhere now.'])
        self.assertEqual(got['keys'], sorted(quote['texts']))
        self.assertEqual(got['group'], [['New title', 'Short one.', True]] * 3)               # the three styles of a short share their words
        self.assertEqual(got['heading'], 'New title')
        self.assertEqual(got['old'], ['One text.', 'Old title', True])                        # a run made before this still reads
        self.assertEqual(got['oldAfter'], [{'youtube': {'title': 'T', 'text': 'One text.'}}, 'One text.'])
        self.assertTrue(got['round'])

    def test_an_old_run_keeps_its_one_box(self):
        self.assertIn("if(!p.texts||typeof p.texts!=='object'){", self.page)
        self.assertIn("textContent:'Same for all'", self.page)


class AppSave(AppCase):
    def save(self, posts):
        return self.call('/api/runs/demo/schedule', {'approved': False, 'posts': posts})

    def test_words_per_platform_can_be_saved(self):
        run_dir = self.make_run()
        texts = {'instagram': {'text': 'For Instagram.'}, 'youtube': {'text': 'For YouTube.', 'title': 'A title'}, 'pinterest': {'text': 'Pin.', 'title': 'Pin title'}}
        status, d, _ = self.save([dict(POSTS[0], texts=texts), POSTS[1]])
        self.assertEqual((status, d['saved']), (200, True), d)
        saved = json.loads((run_dir / 'schedule.json').read_text())
        self.assertEqual(saved['posts'][0]['texts'], texts)
        self.assertNotIn('texts', saved['posts'][1])       # a post without them is still fine
        self.assertEqual(self.save([dict(POSTS[0], texts={}), POSTS[1]])[0], 200)

    def test_only_plain_capped_words_are_taken(self):
        run_dir = self.make_run()
        before = (run_dir / 'schedule.json').read_text()
        bad = [{'instagram': 'just a string'}, {'instagram': {'text': 5}}, {'instagram': {'text': 'x' * 5001}}, {'youtube': {'text': 'ok', 'title': 'x' * 201}}, {'youtube': {'text': 'ok', 'title': None}},
               {'myspace': {'text': 'ok'}}, {'instagram': {'text': 'ok', 'media': ['/etc/passwd']}}, {'instagram': {'text': ['a']}}, ['instagram'], 'words', {'instagram': None}]
        for texts in bad:
            status, d, _ = self.save([dict(POSTS[0], texts=texts), POSTS[1]])
            self.assertEqual(status, 400, texts)
        self.assertEqual((run_dir / 'schedule.json').read_text(), before)

    def test_a_cover_stays_the_file_the_run_made(self):
        run_dir = self.make_run()
        with_cover = [dict(POSTS[0], cover='shorts/short-01-cover.jpg'), POSTS[1]]
        (run_dir / 'schedule.json').write_text(json.dumps({'approved': False, 'timezone': 'America/New_York', 'posts': with_cover}))
        self.assertEqual(self.save(with_cover)[0], 200)
        for cover in ('../../secret.jpg', '/etc/passwd', None):
            self.assertEqual(self.save([dict(POSTS[0], cover=cover), POSTS[1]])[0], 400, cover)
        self.assertEqual(self.save([POSTS[0], POSTS[1]])[0], 400)   # nor can it be taken off by an edited file


if __name__ == '__main__':
    unittest.main()
