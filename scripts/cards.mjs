// Render every card in a content pack plan to PNG.
// Usage: node scripts/cards.mjs out/pack/plan.json [--template LOOK|all] [--stories]   (several looks: --template chat,spotlight)
// --stories (or "stories": true in plan.json) also saves every quote card as a 1080x1920 story for Instagram and Facebook
// Stories: LOOK/story-NN.png, and the same picture as story-NN.jpg because Instagram Stories take JPEG only. Off unless asked for.
import {readFileSync, mkdirSync} from 'node:fs';
import path from 'node:path';
import {bundle} from '@remotion/bundler';
import {selectComposition, renderStill, openBrowser} from '@remotion/renderer';

const file = process.argv[2];
if (!file) throw new Error('Give the plan.json from content_pack.py');
const plan = JSON.parse(readFileSync(file, 'utf8')), out = path.dirname(file);
const SCALE = Number(process.env.LVVE_CARD_SCALE) || 1; // run.py sets 0.5 for a quick preview
const LOOKS = ['bold', 'notes', 'tweet', 'photo', 'clean', 'frame', 'poster', 'editorial', 'chat', 'checklist', 'spotlight'];
const at = process.argv.indexOf('--template');
const want = at > 0 ? process.argv[at + 1] : plan.template ?? 'bold';
const looks = want === 'all' ? LOOKS : want.split(',');
if (!looks.every((l) => LOOKS.includes(l))) throw new Error('Unknown template: ' + want);
const sizes = {portrait: [1080, 1350], square: [1080, 1080], story: [1080, 1920]};
const [width, height] = sizes[plan.size ?? 'portrait'];
const stories = process.argv.includes('--stories') || plan.stories === true;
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
    await renderStill({serveUrl, composition, inputProps, puppeteerInstance, scale: SCALE, output: path.join(folder, file + '.png')});
  }
  // The quote cards again at 9:16. Card.tsx lays the same look out between the top and bottom the Stories apps cover.
  for (const [i] of (stories ? plan.quotes : []).entries()) {
    const [w, h] = sizes.story;
    const inputProps = {speaker: plan.speaker, handle: plan.handle, footer: plan.footer, avatar: plan.avatar, ...(cutout ? {cutout} : {}), ...jobs[i][1], template, width: w, height: h};
    const composition = await selectComposition({serveUrl, id: 'Card', inputProps, puppeteerInstance});
    await renderStill({serveUrl, composition, inputProps, puppeteerInstance, scale: SCALE, output: path.join(folder, name('story', i) + '.png')});
    await renderStill({serveUrl, composition, inputProps, puppeteerInstance, scale: SCALE, imageFormat: 'jpeg', jpegQuality: 92, output: path.join(folder, name('story', i) + '.jpg')});
  }
}
await puppeteerInstance.close({silent: true});
console.log(`${plan.quotes.length} quote cards${stories ? ` (each also as a story)` : ''} and ${pages.length} carousel pages saved in ${looks.map((l) => path.join(out, l)).join(', ')}. Review every one before posting.`);
