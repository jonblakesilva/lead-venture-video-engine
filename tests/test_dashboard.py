import json, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
from helpers import ROOT
import dashboard


class Dashboard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / 'public').mkdir()
        (root / 'public' / 'clip.mp4').write_bytes(bytes(range(256)) * 4)
        (root / 'secret.txt').write_text('private')
        self.rendered = []
        self.server, self.ws = dashboard.serve(0, root, runner=lambda job, props: (self.rendered.append((job['composition'], props.name)) or 0, 'ok'))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f'http://127.0.0.1:{self.server.server_port}'

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.tmp.cleanup()

    def call(self, path, body=None, token=True, headers=None):
        h = {'Content-Type': 'application/json', **(headers or {})}
        if token and body is not None:
            h['X-Dashboard-Token'] = self.ws.token
        req = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(), headers=h)
        try:
            with urllib.request.urlopen(req) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if 'json' in r.headers.get('Content-Type', '') else raw), r.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b'{}'), e.headers

    def test_project_review_and_render_flow(self):
        status, project, _ = self.call('/api/projects', {'name': 'Podcast Ep 1', 'source': 'clip.mp4'})
        self.assertEqual((status, project['id']), (201, 'podcast-ep-1'))
        plan = {'approved': False, 'cuts': [{'start': 1, 'end': 2, 'approved': False}]}
        self.assertEqual(self.call('/api/projects/podcast-ep-1/docs/edit-plan', plan)[0], 200)
        plan['approved'] = True
        self.call('/api/projects/podcast-ep-1/docs/edit-plan', plan)
        _, loaded, _ = self.call('/api/projects/podcast-ep-1')
        self.assertTrue(loaded['docs']['edit-plan']['approved'])
        self.assertEqual(len(loaded['history']), 1)
        self.assertEqual(self.call('/api/projects/podcast-ep-1/render', {'doc': 'short-props', 'composition': 'Short'})[0], 400)
        self.call('/api/projects/podcast-ep-1/docs/short-props', {'video': 'clip.mp4', 'durationSeconds': 4})
        self.assertEqual(self.call('/api/projects/podcast-ep-1/render', {'doc': 'short-props', 'composition': 'LongHD'})[0], 400)
        self.assertEqual(self.call('/api/projects/podcast-ep-1/render', {'doc': 'short-props', 'composition': 'Short'})[0], 202)
        for _ in range(50):
            jobs = self.call('/api/jobs')[1]['jobs']
            if jobs[0]['status'] == 'done':
                break
            time.sleep(0.05)
        self.assertEqual((jobs[0]['status'], self.rendered), ('done', [('Short', 'short-props.json')]))
        listing = self.call('/api/projects')[1]
        self.assertEqual((listing['media'], listing['projects'][0]['docs']), (['clip.mp4'], ['edit-plan', 'short-props']))

    def test_writes_need_the_page_token_and_a_local_host(self):
        self.assertEqual(self.call('/api/projects', {'name': 'x'}, token=False)[0], 403)
        self.assertEqual(self.call('/api/projects', {'name': 'x'}, headers={'X-Dashboard-Token': 'wrong'}, token=False)[0], 403)
        self.assertEqual(self.call('/api/projects', headers={'Host': 'evil.example'})[0], 403)
        self.assertIn(self.ws.token.encode(), self.call('/')[1])

    def test_bad_input_is_rejected(self):
        self.assertEqual(self.call('/api/projects', {'name': 'P', 'source': '../secret.txt'})[0], 400)
        self.call('/api/projects', {'name': 'P'})
        self.assertEqual(self.call('/api/projects', {'name': 'P'})[0], 400)
        self.assertEqual(self.call('/api/projects/p/docs/passwd', {})[0], 400)
        self.assertEqual(self.call('/api/projects/nope/docs/edit-plan', {})[0], 404)
        self.assertEqual(self.call('/api/projects/..%2F..%2Fetc', None)[0], 400)

    def test_media_is_confined_to_public_and_supports_ranges(self):
        self.assertEqual(self.call('/media/../secret.txt')[0], 404)
        self.assertEqual(self.call('/media/%2e%2e/secret.txt')[0], 404)
        status, body, headers = self.call('/media/clip.mp4', headers={'Range': 'bytes=10-19'})
        self.assertEqual((status, body, headers['Content-Range']), (206, bytes(range(10, 20)), 'bytes 10-19/1024'))
        self.assertEqual(len(self.call('/media/clip.mp4')[1]), 1024)


if __name__ == '__main__':
    unittest.main()
