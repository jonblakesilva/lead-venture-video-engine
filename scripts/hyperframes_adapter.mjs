// HyperFrames adapter: turn a scene plan into a HyperFrames HTML composition and render it.
//
// The same plan shape the Remotion scenes use (title, subtitle, items, metric) becomes plain HTML
// with a seekable GSAP timeline. HyperFrames is pinned so renders stay reproducible, GSAP is
// copied in from node_modules so the composition loads nothing from the network, and telemetry is
// switched off for the render.
//
// Usage:
//   node scripts/hyperframes_adapter.mjs examples/hyperframes-plan.json out/hyperframes/demo [--brand brand.config.json] [--render out/hf.mp4] [--check]
import {copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

export const HYPERFRAMES_VERSION = '0.10.80';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const hex = (c, fallback) => (/^#[0-9a-f]{6}$/i.test(c ?? '') ? c : fallback);

/** Validate a plan and return a normalized copy. Throws with a clear message on bad input. */
export function normalize(plan) {
  if (plan.approved !== true) throw new Error('Approve the plan first (approved: true)');
  const width = Number(plan.width ?? 1080), height = Number(plan.height ?? 1920), fps = Number(plan.fps ?? 30);
  if (![width, height].every((n) => Number.isInteger(n) && n >= 320 && n <= 3840) || ![24, 25, 30, 50, 60].includes(fps)) throw new Error('Unsupported size or frame rate');
  if (!Array.isArray(plan.scenes) || !plan.scenes.length || plan.scenes.length > 40) throw new Error('Plan needs 1 to 40 scenes');
  let cursor = 0;
  const scenes = plan.scenes.map((s, i) => {
    const duration = Number(s.duration ?? 4);
    if (!(duration >= 1 && duration <= 60)) throw new Error(`Scene ${i + 1}: duration must be 1 to 60 seconds`);
    const scene = {start: cursor, duration, title: String(s.title ?? ''), subtitle: String(s.subtitle ?? ''), items: (s.items ?? []).slice(0, 5).map(String), metric: s.metric === undefined ? null : Number(s.metric), prefix: String(s.prefix ?? ''), suffix: String(s.suffix ?? '')};
    if (!scene.title && !scene.items.length && scene.metric === null) throw new Error(`Scene ${i + 1}: add a title, items or a metric`);
    if (scene.metric !== null && !Number.isFinite(scene.metric)) throw new Error(`Scene ${i + 1}: metric must be a number`);
    cursor += duration;
    return scene;
  });
  return {width, height, fps, duration: cursor, scenes};
}

/** Build the composition HTML. Pure function, so it can be tested without HyperFrames installed. */
export function buildHtml(plan, brand) {
  const p = normalize(plan);
  const c = brand.colors ?? {};
  const bg = hex(c.background, '#111827'), fg = hex(c.foreground, '#ffffff'), accent = hex(c.accent, '#f59e0b'), muted = hex(c.muted, '#9aa7bd');
  const u = Math.min(p.width, p.height) / 1080;
  const body = p.scenes.map((s, i) => `
      <section id="s${i}" class="clip scene" data-start="${s.start}" data-duration="${s.duration}" data-track-index="0">
        <div class="eyebrow">${esc(brand.name ?? '')}</div>
        ${s.title ? `<h1 class="title">${esc(s.title)}</h1>` : ''}
        ${s.metric !== null ? `<div class="metric" data-value="${s.metric}" data-prefix="${esc(s.prefix)}" data-suffix="${esc(s.suffix)}">${esc(s.prefix)}0${esc(s.suffix)}</div>` : ''}
        ${s.items.map((x, k) => `<div class="item"><span class="n">${k + 1}</span><span>${esc(x)}</span></div>`).join('\n        ')}
        ${s.subtitle ? `<p class="subtitle">${esc(s.subtitle)}</p>` : ''}
      </section>`).join('');
  const timeline = p.scenes.map((s, i) => {
    const at = s.start, out = (s.start + s.duration - 0.35).toFixed(2);
    const lines = [`tl.fromTo('#s${i} .eyebrow', {opacity: 0}, {opacity: 1, duration: 0.3}, ${at});`];
    if (s.title) lines.push(`tl.fromTo('#s${i} .title', {opacity: 0, y: 50}, {opacity: 1, y: 0, duration: 0.5, ease: 'power3.out'}, ${at + 0.1});`);
    if (s.metric !== null) lines.push(
      `tl.fromTo('#s${i} .metric', {opacity: 0, scale: 0.8}, {opacity: 1, scale: 1, duration: 0.5, ease: 'back.out(1.6)'}, ${at + 0.3});`,
      `{ const el = document.querySelector('#s${i} .metric'), state = {v: 0}; tl.to(state, {v: Number(el.dataset.value), duration: ${Math.min(1.6, s.duration * 0.5).toFixed(2)}, ease: 'power2.out', onUpdate: () => { el.textContent = el.dataset.prefix + Math.round(state.v).toLocaleString('en-US') + el.dataset.suffix; }}, ${at + 0.3}); }`);
    if (s.items.length) lines.push(`tl.fromTo('#s${i} .item', {opacity: 0, x: 60}, {opacity: 1, x: 0, duration: 0.4, stagger: 0.18, ease: 'power3.out'}, ${at + 0.45});`);
    if (s.subtitle) lines.push(`tl.fromTo('#s${i} .subtitle', {opacity: 0}, {opacity: 1, duration: 0.4}, ${at + 0.8});`);
    if (i < p.scenes.length - 1) lines.push(`tl.to('#s${i}', {opacity: 0, duration: 0.3}, ${out});`);
    return '\n      ' + lines.join('\n      ');
  }).join('');
  return `<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=${p.width}, height=${p.height}" />
    <script src="./gsap.min.js"></script>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { width: ${p.width}px; height: ${p.height}px; overflow: hidden; background: ${bg}; }
      #root { position: relative; width: 100%; height: 100%; color: ${fg}; font-family: Inter, Arial, Helvetica, sans-serif; }
      .scene { position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: center; padding: ${Math.round(90 * u)}px; background: radial-gradient(circle at 80% 12%, ${accent}33, transparent 46%), ${bg}; }
      .eyebrow { font-size: ${Math.round(28 * u)}px; font-weight: 700; letter-spacing: ${Math.round(5 * u)}px; text-transform: uppercase; color: ${accent}; margin-bottom: ${Math.round(22 * u)}px; }
      .title { font-size: ${Math.round(84 * u)}px; font-weight: 900; line-height: 1.06; letter-spacing: -1px; margin-bottom: ${Math.round(36 * u)}px; }
      .metric { font-size: ${Math.round(200 * u)}px; font-weight: 900; line-height: 1; color: ${accent}; margin-bottom: ${Math.round(30 * u)}px; transform-origin: left center; }
      .item { display: flex; align-items: center; gap: ${Math.round(26 * u)}px; font-size: ${Math.round(46 * u)}px; font-weight: 700; margin-bottom: ${Math.round(24 * u)}px; }
      .item .n { flex: none; width: ${Math.round(76 * u)}px; height: ${Math.round(76 * u)}px; border-radius: ${Math.round(20 * u)}px; background: ${accent}; color: #0b0f17; display: flex; align-items: center; justify-content: center; font-weight: 900; }
      .subtitle { font-size: ${Math.round(38 * u)}px; color: ${muted}; margin-top: ${Math.round(16 * u)}px; }
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="${p.duration}" data-width="${p.width}" data-height="${p.height}" data-fps="${p.fps}">${body}
    </div>
    <script>
      window.__timelines = window.__timelines || {};
      const tl = gsap.timeline({paused: true});${timeline}
      window.__timelines['main'] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
`;
}

export function writeProject(plan, brand, outDir) {
  const html = buildHtml(plan, brand);
  mkdirSync(outDir, {recursive: true});
  const gsap = path.join(root, 'node_modules', 'gsap', 'dist', 'gsap.min.js');
  if (!existsSync(gsap)) throw new Error('GSAP is missing. Run npm install.');
  copyFileSync(gsap, path.join(outDir, 'gsap.min.js'));
  writeFileSync(path.join(outDir, 'index.html'), html);
  writeFileSync(path.join(outDir, 'meta.json'), JSON.stringify({id: path.basename(outDir), name: path.basename(outDir)}, null, 2));
  writeFileSync(path.join(outDir, 'hyperframes.json'), JSON.stringify({paths: {blocks: 'compositions', components: 'compositions/components', assets: 'assets'}}, null, 2));
  return path.join(outDir, 'index.html');
}

function hyperframes(args) {
  const npx = process.platform === 'win32' ? 'npx.cmd' : 'npx';
  return spawnSync(npx, ['--yes', `hyperframes@${HYPERFRAMES_VERSION}`, ...args], {stdio: 'inherit', timeout: 1800000, shell: process.platform === 'win32',
    env: {...process.env, HYPERFRAMES_NO_TELEMETRY: '1', DO_NOT_TRACK: '1', HYPERFRAMES_NO_UPDATE_CHECK: '1'}});
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  const flag = (name) => { const i = args.indexOf('--' + name); return i >= 0 ? args[i + 1] : undefined; };
  const [planPath, outDir] = args;
  if (!planPath || !outDir || planPath.startsWith('--')) {
    console.error('Usage: node scripts/hyperframes_adapter.mjs plan.json out/hyperframes/name [--brand brand.config.json] [--render out/video.mp4] [--check]');
    process.exit(2);
  }
  const brand = JSON.parse(readFileSync(flag('brand') ?? path.join(root, 'brand.config.json'), 'utf8'));
  const entry = writeProject(JSON.parse(readFileSync(planPath, 'utf8')), brand, outDir);
  console.log('Composition written: ' + entry);
  if (args.includes('--check')) {
    const r = hyperframes(['lint', outDir]);
    if (r.status !== 0) process.exit(r.status ?? 1);
  }
  const output = flag('render');
  if (output) {
    mkdirSync(path.dirname(path.resolve(output)), {recursive: true});
    const r = hyperframes(['render', outDir, '--output', path.resolve(output), '--quality', 'standard', '--quiet']);
    if (r.status !== 0 || !existsSync(output)) { console.error('HyperFrames render failed'); process.exit(r.status || 1); }
    console.log('Rendered ' + output + '. Watch it before publishing.');
  }
}
