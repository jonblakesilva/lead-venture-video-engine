"""Stories and Pinterest pins: the fields laid over a planner post, and the plain refusals. Nothing here reaches the internet.

Built from HighLevel's Create Post reference (https://marketplace.gohighlevel.com/docs/ghl/social-planner/create-post) and its
limits page (https://help.leadconnectorhq.com/support/solutions/articles/48001240003-social-planner-image-video-content-and-api-limitations).
"""
import sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import social_drafts as sd

PNG = {'url': 'cards/bold/quote-01.png', 'type': 'image/png'}
JPG = {'url': 'cards/bold/story-01.jpg', 'type': 'image/jpeg'}
MP4 = {'url': 'shorts/short-01.mp4', 'type': 'video/mp4'}
QUOTE = {'id': 'quote-01', 'kind': 'quote', 'text': 'Your past customers already know you. They paid you once.', 'title': 'Your past customers already know you'}
STORY = {'id': 'story-01', 'kind': 'story', 'text': 'Your past customers already know you.'}


def no_saved_board():
    """The brand has no board saved, whatever is in this computer's social.accounts.json."""
    return mock.patch.object(sd, 'ACCOUNTS', Path(tempfile.gettempdir()) / 'no-such-folder-for-tests' / 'social.accounts.json')


class Stories(unittest.TestCase):
    def test_story_fields_for_instagram_and_facebook(self):
        for platform in ('instagram', 'facebook'):
            got = sd.platform_details(platform, STORY, 'story', 'ACC', [JPG])
            self.assertEqual(got, {'type': 'story', 'summary': '', 'media': [JPG], platform + 'PostDetails': {'type': 'story'}})

    def test_story_payload_has_no_caption_and_one_file(self):
        body = sd.post_payload(STORY, 'instagram', 'ACC', 'U', [JPG, JPG])
        self.assertEqual((body['type'], body['summary'], body['instagramPostDetails'], body['media'], body['status']), ('story', '', {'type': 'story'}, [JPG], 'draft'))
        self.assertNotIn('facebookPostDetails', body)
        video = sd.post_payload(STORY, 'facebook', 'ACC', 'U', [MP4], when='2027-01-05T15:00:00.000Z')
        self.assertEqual((video['type'], video['facebookPostDetails'], video['status'], video['scheduleDate']), ('story', {'type': 'story'}, 'scheduled', '2027-01-05T15:00:00.000Z'))

    def test_instagram_story_uses_the_jpeg_saved_beside_the_png(self):
        with tempfile.TemporaryDirectory() as d:
            png, jpg = Path(d) / 'story-01.png', Path(d) / 'story-01.jpg'
            png.write_bytes(b'p')
            media = [{'url': str(png), 'type': 'image/png'}]
            with self.assertRaises(sd.Refused) as e:
                sd.platform_details('instagram', STORY, 'story', 'ACC', media)
            self.assertIn('JPEG', str(e.exception))
            self.assertIsNone(sd.post_payload(STORY, 'instagram', 'ACC', 'U', media))
            self.assertIn('JPEG', sd.why_not('story-01', 'instagram'))
            jpg.write_bytes(b'j')
            body = sd.post_payload(STORY, 'instagram', 'ACC', 'U', media)
            self.assertEqual(body['media'], [{'url': str(jpg), 'type': 'image/jpeg'}])
            self.assertEqual(sd.why_not('story-01', 'instagram'), '')  # the reason goes once the post can be made
            self.assertEqual(media, [{'url': str(png), 'type': 'image/png'}])  # the caller's list is left as it was

    def test_story_refusals(self):
        with self.assertRaises(sd.Refused) as e:
            sd.platform_details('linkedin', STORY, 'story', 'ACC', [JPG])
        self.assertIn('Instagram and Facebook only', str(e.exception))
        with self.assertRaises(sd.Refused):
            sd.platform_details('facebook', STORY, 'story', 'ACC', [])
        with self.assertRaises(sd.Refused):
            sd.platform_details('facebook', STORY, 'story', 'ACC', [{'url': 'a.gif', 'type': 'image/gif'}])

    def test_other_posts_are_untouched(self):
        self.assertEqual(sd.platform_details('instagram', QUOTE, 'quote', 'ACC', [PNG]), {})
        self.assertEqual(sd.platform_details('linkedin', QUOTE, 'short', 'ACC', [MP4]), {})
        body = sd.post_payload(QUOTE, 'instagram', 'ACC', 'U', [PNG])
        self.assertEqual((body['type'], body['summary'], body['instagramPostDetails']), ('post', QUOTE['text'], {'type': 'post'}))
        reel = sd.post_payload({**QUOTE, 'kind': 'short'}, 'facebook', 'ACC', 'U', [MP4])
        self.assertEqual((reel['type'], reel['facebookPostDetails']), ('reel', {'type': 'reel'}))


class Pins(unittest.TestCase):
    def test_pin_without_a_board_goes_to_the_default_board(self):
        # Real published pins from this planner carry a title and a link and no board.
        with no_saved_board():
            got = sd.platform_details('pinterest', QUOTE, 'quote', 'PIN', [PNG])
            self.assertEqual(got['type'], 'post')
            self.assertNotIn('pinterestBoards', got['pinterestPostDetails'])
            self.assertTrue(got['pinterestPostDetails']['title'])
            self.assertTrue(got['pinterestPostDetails'].get('link', 'https://').startswith('https://'))
            self.assertIsNotNone(sd.post_payload(QUOTE, 'pinterest', 'PIN', 'U', [PNG]))

    def test_pin_fields(self):
        post = {**QUOTE, 'pinterest_board': '987654321098765432', 'link': 'https://example.com/guide'}
        body = sd.post_payload(post, 'pinterest', 'PIN', 'U', [PNG, PNG])
        self.assertEqual(body['pinterestPostDetails'], {'title': QUOTE['title'], 'link': 'https://example.com/guide?utm_source=pinterest&utm_medium=social&utm_campaign=video-posts', 'pinterestBoards': [{'accountId': 'PIN', 'boards': ['987654321098765432']}]})
        self.assertEqual((body['type'], body['media'], body['summary'], body['accountIds']), ('post', [PNG], QUOTE['text'], ['PIN']))
        self.assertNotIn('boardIds', body['pinterestPostDetails'])  # the old field is being removed by HighLevel

    def test_title_is_cut_to_100_and_a_bad_link_is_left_out(self):
        post = {'id': 'q', 'kind': 'quote', 'text': 'word ' * 60, 'pinterest_boards': ['1', '2', '1', ' '], 'link': 'http://example.com'}
        pin = sd.platform_details('pinterest', post, 'quote', 'PIN', [JPG])['pinterestPostDetails']
        self.assertEqual(len(pin['title']), 100)
        self.assertNotIn('link', pin)
        self.assertEqual(pin['pinterestBoards'][0]['boards'], ['1', '2'])

    def test_words_written_for_pinterest_give_the_title(self):
        post = {**QUOTE, 'pinterest_board': '5', 'texts': {'pinterest': {'text': 'Pin words.', 'title': 'Pin title'}}}
        body = sd.post_payload(post, 'pinterest', 'PIN', 'U', [PNG])
        self.assertEqual((body['summary'], body['pinterestPostDetails']['title']), ('Pin words.', 'Pin title'))

    def test_saved_board_is_used(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / 'social.accounts.json'
            file.write_text('{"pinterest": "PIN", "pinterest_board": "111, 222"}', encoding='utf-8')
            import white_label
            with mock.patch.object(sd, 'ACCOUNTS', file), mock.patch.object(sd, 'BRAND', None), mock.patch.object(white_label, 'active_id', lambda root=None: 'me'), mock.patch.object(white_label, 'owner', lambda root=None: 'me'):
                self.assertEqual(sd.pinterest_board_ids(QUOTE), ['111', '222'])
                self.assertEqual(sd.pinterest_board_ids({**QUOTE, 'pinterest_board': '9'}), ['9'])  # the post's own choice wins

    def test_pin_refusals(self):
        post = {**QUOTE, 'pinterest_board': '5'}
        with self.assertRaises(sd.Refused) as e:
            sd.platform_details('pinterest', {**post, 'kind': 'short'}, 'short', 'PIN', [MP4])
        self.assertIn('picture pins only', str(e.exception))
        with self.assertRaises(sd.Refused) as e:
            sd.platform_details('pinterest', {**post, 'pinterest_boards': [str(i) for i in range(26)]}, 'quote', 'PIN', [PNG])
        self.assertIn('up to 25', str(e.exception))
        # With no account id the board cannot be attached, so the pin goes to the default board.
        self.assertNotIn('pinterestBoards', sd.platform_details('pinterest', post, 'quote', None, [PNG])['pinterestPostDetails'])

    def test_boards_are_read_from_the_accounts_list_without_changing_anything(self):
        calls = []

        def fake(method, path, body=None, **more):
            calls.append((method, path, body))
            return {'results': {'accounts': [
                {'id': 'PIN', 'platform': 'pinterest', 'type': 'profile', 'name': 'Acme', 'meta': {'boards': [{'id': 11, 'name': 'Tips'}]}, 'boards': [{'boardId': '22', 'name': 'Before and after'}]},
                {'id': 'IG', 'platform': 'instagram', 'boards': [{'id': '99'}]},
                {'id': 'PIN2', 'platform': 'pinterest', 'meta': {'boards': 'nope'}}]}}
        with mock.patch.object(sd, 'call', fake):
            self.assertEqual(sd.pinterest_boards('LOC'), [{'id': '22', 'name': 'Before and after', 'account': 'PIN'}, {'id': '11', 'name': 'Tips', 'account': 'PIN'}])
            self.assertEqual(sd.pinterest_boards('LOC', account='PIN2'), [])  # nothing given: the app asks for the board ID instead
        self.assertEqual(calls, [('GET', '/social-media-posting/LOC/accounts', None)] * 2)


if __name__ == '__main__':
    unittest.main()


class PinLinks(unittest.TestCase):
    def test_tracking_is_added_once(self):
        self.assertEqual(sd.tracked('https://example.com/guide', 'My Run 3'), 'https://example.com/guide?utm_source=pinterest&utm_medium=social&utm_campaign=my-run-3')
        self.assertEqual(sd.tracked('https://example.com/?a=1', None), 'https://example.com/?a=1&utm_source=pinterest&utm_medium=social&utm_campaign=video-posts')
        kept = 'https://example.com/x?utm_source=pinterest&utm_medium=social&utm_campaign=blog-launch'
        self.assertEqual(sd.tracked(kept, 'run'), kept)
        self.assertEqual(sd.tracked('http://example.com', 'run'), 'http://example.com')

    def test_a_pin_uses_the_posts_own_link(self):
        with no_saved_board():
            got = sd.platform_details('pinterest', {**QUOTE, 'link': 'https://example.com/blog/post', 'campaign': 'pre-call'}, 'quote', 'PIN', [PNG])
        self.assertEqual(got['pinterestPostDetails']['link'], 'https://example.com/blog/post?utm_source=pinterest&utm_medium=social&utm_campaign=pre-call')
