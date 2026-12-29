// Render every card in a content pack plan to PNG.
// Usage: node scripts/cards.mjs out/pack/plan.json [--template LOOK|all]   (several looks: --template chat,spotlight)
import {readFileSync, mkdirSync} from 'node:fs';
import path from 'node:path';
import {bundle} from '@remotion/bundler';
import {selectComposition, renderStill, openBrowser} from '@remotion/renderer';

const file = process.argv[2];
if (!file) throw new Error('Give the plan.json from content_pack.py');
const plan = JSON.parse(readFileSync(file, 'utf8')), out = path.dirname(file);
const LOOKS = ['bold', 'notes', 'tweet', 'photo', 'clean', 'frame', 'poster', 'editorial', 'chat', 'checklist', 'spotlight'];
const at = process.argv.indexOf('--template');
const want = at > 0 ? process.argv[at + 1] : plan.template ?? 'bold';
const looks = want === 'all' ? LOOKS : want.split(',');
if (!looks.every((l) => LOOKS.includes(l))) throw new Error('Unknown template: ' + want);
const sizes = {portrait: [1080, 1350], square: [1080, 1080], story: [1080, 1920]};
const [width, height] = sizes[plan.size ?? 'portrait'];
const pages = [...plan.carousel, ...(plan.cta ? [{role: 'cta', text: plan.cta}] : [])];
const name = (kind, i) => `${kind}-${String(i + 1).padStart(2, '0')}`;
const jobs = [
  ...plan.quotes.map((q, i) => [name('quote', i), {role: 'quote', ...q, index: 0, count: 1}]),
  ...pages.map((s, i) => [name('carousel', i), {...s, index: i, count: pages.length}]),
];
// The cover's cutout of the speaker, for looks that stand the speaker beside every line.
const cutout = plan.carousel.find((s) => s.cutout)?.cutout;
const browserExecutable = process.env.REMOTION_BROWSER_EXECUTABLE;
const serveUrl = await bundle({entryPoint: path.resolve('src/index.tsx')});
const puppeteerInstance = await openBrowser('chrome', {browserExecutable});
for (const template of looks) {
  const folder = path.join(out, template);
  mkdirSync(folder, {recursive: true});
  for (const [file, card] of jobs) {
    const inputProps = {speaker: plan.speaker, handle: plan.handle, footer: plan.footer, avatar: plan.avatar, ...(cutout ? {cutout} : {}), ...card, template, width, height};
    const composition = await selectComposition({serveUrl, id: 'Card', inputProps, puppeteerInstance});
    await renderStill({serveUrl, composition, inputProps, puppeteerInstance, output: path.join(folder, file + '.png')});
  }
}
await puppeteerInstance.close({silent: true});
console.log(`${plan.quotes.length} quote cards and ${pages.length} carousel pages saved in ${looks.map((l) => path.join(out, l)).join(', ')}. Review every one before posting.`);
