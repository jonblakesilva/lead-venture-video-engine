"""Loopback-only letter deck editor. Each preview and render gets a fresh folder."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
from library import template

EDITOR = """<section id="editor"><h2>Edit sequence</h2>
<label>Seconds per slide <input id="seconds" type="number" min="1" max="60"></label>
<div id="fields"></div>
<button id="preview">Update preview</button>
<label><input type="checkbox" id="approve"> I reviewed this exact preview</label>
<button id="render" disabled>Render approved film</button>
<p id="status" role="status"></p></section>
<style>#editor label{display:block;margin:8px 0}textarea{width:100%;font:inherit}
#render{background:#35e0b0;color:#101827}button:disabled{opacity:.4}</style>
<script>
const plan=PLAN_DATA
const seconds=$('#seconds'), approve=$('#approve'), render=$('#render')
seconds.value=plan.seconds
plan.slides.forEach((slide,i)=>{
 for(const field of ['headline','body','tag']){
  const label=document.createElement('label')
  label.textContent=(i+1)+' · '+field
  const t=document.createElement('textarea')
  t.rows=field==='body'?3:1
  t.value=slide[field]??(field==='tag'?'FIELD NOTES':'')
  t.oninput=()=>slide[field]=t.value
  label.append(t)
  $('#fields').append(label)
 }
})
$('#editor').oninput=e=>{
 if(e.target!==approve){approve.checked=false;approve.disabled=true}
 render.disabled=!approve.checked
}
async function send(action){
 plan.seconds=Number(seconds.value)
 render.disabled=true
 $('#preview').disabled=true
 $('#status').textContent='Working…'
 try{
  const response=await fetch('/'+action,{method:'POST',headers:{'X-Studio':'SESSION_KEY'},
    body:JSON.stringify(plan)})
  if(!response.ok)throw Error(await response.text())
  location.replace('/')
 }catch(error){
  $('#status').textContent=error.message
  $('#preview').disabled=false
  render.disabled=!approve.checked
 }
}
$('#preview').onclick=()=>send('preview')
render.onclick=()=>{if(approve.checked)send('render')}
</script>"""


def generate(config, plan, render):
    folder = Path(tempfile.mkdtemp(dir=config.output))
    source = folder/'plan.json'
    source.write_text(json.dumps(plan, indent=2))
    deck = folder/'deck'
    subprocess.run([sys.executable,'scripts/deck.py',source,deck,'--brand',config.brand,
                    '--font',config.font]+(['--render'] if render else ['--draft-letter']), check=True)
    if render:
        subprocess.run([sys.executable,'scripts/check_deck.py',deck],check=True)
    print('Saved', folder, flush=True)
    return deck


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime, status=200):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        app = self.server
        if self.headers.get('Host') != app.host:
            return self.send_error(403)
        if self.path=='/':
            page = (app.deck/'review.html').read_text()
            editor = EDITOR.replace('SESSION_KEY',app.key).replace(
                'PLAN_DATA',json.dumps(app.plan).replace('<',r'\u003c'))
            if app.plan['approved']:
                editor += '<a href="/film.mp4" download>Download verified MP4</a>'
            return self.reply((page+editor).encode(),'text/html; charset=utf-8')
        if not re.fullmatch(r'/(slide-\d{2}\.png|copy\.json|film\.mp4)',self.path):
            return self.send_error(404)
        file = app.deck/self.path[1:]
        if not file.is_file():
            return self.send_error(404)
        self.reply(file.read_bytes(),{'.png':'image/png','.json':'application/json','.mp4':'video/mp4'}[file.suffix])

    def do_POST(self):
        app = self.server
        if (self.headers.get('Host') != app.host or self.headers.get('Origin') != 'http://'+app.host
                or self.headers.get('X-Studio') != app.key or self.path not in ('/preview','/render')):
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length','0'))
            if not 0<size<=100000:
                raise ValueError
            plan = validate(json.loads(self.rfile.read(size)))
            render = self.path=='/render'
            if render and plan != dict(app.plan,approved=False):
                raise ValueError
            plan['approved'] = render
            deck = generate(app.config,plan,render)
        except (ValueError,TypeError,AttributeError,KeyError,subprocess.CalledProcessError):
            return self.reply(b'Check slide length, timing and terminal log. Preview changes before rendering.',
                              'text/plain',400)
        app.deck, app.plan, app.key = deck, plan, secrets.token_hex(24)
        self.reply(b'OK','text/plain')


def validate(data):
    plan = template(data)
    seconds = data.get('seconds',4)
    if type(seconds)!=int or not 1<=seconds<=60:
        raise ValueError('Choose 1 to 60 seconds')
    return dict(plan,seconds=seconds)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('plan',type=Path)
    p.add_argument('--font',required=True)
    p.add_argument('--brand',default='profiles/lead-venture.example.json')
    p.add_argument('--output',type=Path,default=Path('out/studio'))
    args = p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    with HTTPServer(('127.0.0.1',0), Handler) as server:
        server.config = args
        server.host = '127.0.0.1:'+str(server.server_port)
        server.key = secrets.token_hex(24)
        server.plan = validate(json.loads(args.plan.read_text()))
        server.deck = generate(args,server.plan,False)
        print('http://'+server.host,flush=True)
        server.serve_forever()
