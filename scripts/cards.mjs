// Render every card in a content pack plan to PNG. Usage: node scripts/cards.mjs out/pack/plan.json
import {readFileSync, mkdirSync} from 'node:fs';
import path from 'node:path';
import {bundle} from '@remotion/bundler';
import {selectComposition, renderStill, openBrowser} from '@remotion/renderer';

const file = process.argv[2];
if (!file) throw new Error('Give the plan.json from content_pack.py');
const plan = JSON.parse(readFileSync(file, 'utf8')), out = path.dirname(file);
const sizes = {portrait: [1080, 1350], square: [1080, 1080], story: [1080, 1920]};
const [width, height] = sizes[plan.size ?? 'portrait'];
const browserExecutable = process.env.REMOTION_BROWSER_EXECUTABLE;
const serveUrl = await bundle({entryPoint: path.resolve('src/index.tsx')});
const puppeteerInstance = await openBrowser('chrome', {browserExecutable});
const jobs = [
  ...plan.quotes.map((q, i) => [`quote-${String(i + 1).padStart(2, '0')}`, q]),
  ...plan.carousel.map((s, i) => [`carousel-${String(i + 1).padStart(2, '0')}`, {...s, kind: 'slide', index: i, count: plan.carousel.length}]),
];
mkdirSync(out, {recursive: true});
for (const [name, card] of jobs) {
  const inputProps = {speaker: plan.speaker, footer: plan.footer, ...card, width, height};
  const composition = await selectComposition({serveUrl, id: 'Card', inputProps, puppeteerInstance});
  await renderStill({serveUrl, composition, inputProps, puppeteerInstance, output: path.join(out, name + '.png')});
}
await puppeteerInstance.close({silent: true});
console.log(`${plan.quotes.length} quote cards and ${plan.carousel.length} carousel pages saved in ${out}. Review every one before posting.`);
