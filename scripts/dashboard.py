"""Local dashboard: import a project, preview footage, review the timeline, approve edits and queue renders.

Runs on this computer only (127.0.0.1). Projects live in projects/, which Git ignores. Every save
keeps the previous version under the project's history folder. Standard library only.

Usage: python scripts/dashboard.py [--port 8765]   then open the printed address.
"""
import argparse, datetime, json, mimetypes, re, secrets, shutil, subprocess, sys, threading, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = {'transcript': 'transcript.json', 'edit-plan': 'edit-plan.json', 'clip-plan': 'clip-plan.json', 'short-props': 'short-props.json', 'long-props': 'long-props.json', 'content-plan': 'content-plan.json', 'creative-plans': 'creative-plans.json'}
RENDERABLE = {'short-props': ('Short', 'Square', 'Landscape'), 'long-props': ('LongHD', 'Long4K')}
SLUG = re.compile(r'[a-z0-9][a-z0-9-]{0,48}')


class Workspace:
    def __init__(self, root=ROOT, runner=None):
        self.root = Path(root)
        self.projects = self.root / 'projects'
        self.public = (self.root / 'public').resolve()
        self.out = (self.root / 'out').resolve()
        self.jobs, self.lock = [], threading.Lock()
        self.runner = runner or self._render
        self.token = secrets.token_urlsafe(24)

    # Projects
    def path(self, pid):
        if not SLUG.fullmatch(pid or ''):
            raise ValueError('Invalid project id')
        return self.projects / pid

    def list(self):
        out = []
        for f in sorted(self.projects.glob('*/project.json')):
            p = json.loads(f.read_text())
            p['docs'] = [k for k, name in DOCS.items() if (f.parent / name).exists()]
            out.append(p)
        return out

    def create(self, name, source=''):
        pid = re.sub(r'[^a-z0-9]+', '-', str(name).lower()).strip('-')[:48]
        folder = self.path(pid)
        if folder.exists():
            raise ValueError('A project with that name exists')
        if source:
            src = (self.public / source).resolve()
            if not src.is_relative_to(self.public) or not src.is_file():
                raise ValueError('Source must be a file under public/')
        folder.mkdir(parents=True)
        project = {'version': 1, 'id': pid, 'name': str(name).strip(), 'source': source, 'created': now()}
        (folder / 'project.json').write_text(json.dumps(project, indent=2))
        return project

    def get(self, pid):
        folder = self.path(pid)
        if not (folder / 'project.json').exists():
            raise KeyError(pid)
        project = json.loads((folder / 'project.json').read_text())
        project['docs'] = {k: json.loads((folder / name).read_text()) for k, name in DOCS.items() if (folder / name).exists()}
        project['history'] = sorted(f.name for f in (folder / 'history').glob('*.json'))[-20:] if (folder / 'history').exists() else []
        return project

    def save_doc(self, pid, doc, data):
        if doc not in DOCS:
            raise ValueError('Unknown document')
        if not isinstance(data, (dict, list)):
            raise ValueError('Document must be JSON')
        folder = self.path(pid)
        if not (folder / 'project.json').exists():
            raise KeyError(pid)
        target = folder / DOCS[doc]
        if target.exists():
            (folder / 'history').mkdir(exist_ok=True)
            shutil.copyfile(target, folder / 'history' / f'{datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")}-{DOCS[doc]}')
        target.write_text(json.dumps(data, indent=2))
        return {'saved': doc}

    # Renders
    def queue(self, pid, doc, composition):
        if composition not in RENDERABLE.get(doc, ()):
            raise ValueError('That document cannot render that composition')
        props = self.path(pid) / DOCS[doc]
        if not props.exists():
            raise ValueError('Save the props first')
        job = {'id': len(self.jobs) + 1, 'project': pid, 'composition': composition, 'status': 'queued', 'output': f'out/{pid}-{composition}.mp4', 'queued': now()}
        with self.lock:
            self.jobs.append(job)
        threading.Thread(target=self._work, args=(job, props), daemon=True).start()
        return job

    def _work(self, job, props):
        job['status'] = 'running'
        try:
            code, tail = self.runner(job, props)
            job.update(status='done' if code == 0 else 'failed', log=tail)
        except Exception as e:  # report instead of leaving the job stuck on running
            job.update(status='failed', log=str(e))
        job['finished'] = now()

    def _render(self, job, props):
        self.out.mkdir(exist_ok=True)
        npx = 'npx.cmd' if sys.platform == 'win32' else 'npx'
        r = subprocess.run([npx, 'remotion', 'render', 'src/index.tsx', job['composition'], job['output'], f'--props={props}', '--overwrite'], cwd=self.root, capture_output=True, text=True, timeout=3600)
        return r.returncode, (r.stdout + r.stderr)[-600:]

    def media(self):
        if not self.public.exists():
            return []
        return sorted(f.relative_to(self.public).as_posix() for f in self.public.rglob('*') if f.suffix.lower() in ('.mp4', '.mov', '.webm', '.m4v', '.mp3', '.wav'))


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def make_handler(ws):
    class Handler(BaseHTTPRequestHandler):
        server_version = 'VideoEngineDashboard'

        def log_message(self, *args):
            pass

        def local(self):
            # Reject requests that arrive under another host name (DNS rebinding).
            host = (self.headers.get('Host') or '').rsplit(':', 1)[0]
            return host in ('127.0.0.1', 'localhost')

        def send_json(self, data, status=200):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'no-store')
            self.end_headers(); self.wfile.write(body)

        def send_file(self, base, rel):
            path = (base / rel).resolve()
            if not path.is_relative_to(base) or not path.is_file():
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
            try:
                if path in ('/', '/index.html'):
                    body = (ROOT / 'dashboard' / 'index.html').read_text().replace('__TOKEN__', ws.token).encode()
                    self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'no-store')
                    self.end_headers(); self.wfile.write(body)
                elif path == '/api/projects':
                    self.send_json({'projects': ws.list(), 'media': ws.media(), 'renderable': RENDERABLE})
                elif path == '/api/jobs':
                    self.send_json({'jobs': ws.jobs})
                elif path.startswith('/api/projects/'):
                    self.send_json(ws.get(path.split('/')[3]))
                elif path.startswith('/media/'):
                    self.send_file(ws.public, path[len('/media/'):])
                elif path.startswith('/out/'):
                    self.send_file(ws.out, path[len('/out/'):])
                else:
                    self.send_json({'error': 'Not found'}, 404)
            except KeyError:
                self.send_json({'error': 'Project not found'}, 404)
            except ValueError as e:
                self.send_json({'error': str(e)}, 400)

        def do_POST(self):
            # Writes need the token from the served page, so another site open in the browser cannot post here.
            if not self.local() or not secrets.compare_digest(self.headers.get('X-Dashboard-Token') or '', ws.token):
                return self.send_json({'error': 'Forbidden'}, 403)
            try:
                length = int(self.headers.get('Content-Length') or 0)
                if length > 50_000_000:
                    return self.send_json({'error': 'Too large'}, 413)
                data = json.loads(self.rfile.read(length) or b'{}')
                parts = urllib.parse.urlparse(self.path).path.strip('/').split('/')
                if parts == ['api', 'projects']:
                    self.send_json(ws.create(data.get('name', ''), data.get('source', '')), 201)
                elif len(parts) == 5 and parts[:2] == ['api', 'projects'] and parts[3] == 'docs':
                    self.send_json(ws.save_doc(parts[2], parts[4], data))
                elif len(parts) == 4 and parts[:2] == ['api', 'projects'] and parts[3] == 'render':
                    self.send_json(ws.queue(parts[2], data.get('doc', ''), data.get('composition', '')), 202)
                else:
                    self.send_json({'error': 'Not found'}, 404)
            except KeyError:
                self.send_json({'error': 'Project not found'}, 404)
            except (ValueError, json.JSONDecodeError) as e:
                self.send_json({'error': str(e)}, 400)

    return Handler


def serve(port=8765, root=ROOT, runner=None):
    ws = Workspace(root, runner)
    server = ThreadingHTTPServer(('127.0.0.1', port), make_handler(ws))
    return server, ws


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--port', type=int, default=8765)
    a = p.parse_args(argv)
    server, _ = serve(a.port)
    print(f'Dashboard running at http://127.0.0.1:{server.server_port}  (this computer only; Ctrl+C to stop)')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
