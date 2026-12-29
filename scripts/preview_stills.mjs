// Render one still per scene (bundling once) for visual review.
// Usage: node scripts/preview_stills.mjs out/stills [--at 0.75] [--only id,id] [--size 1080x1080]
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';
import {mkdirSync, readFileSync} from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const flag = (name, fallback) => {
  const i = args.indexOf('--' + name);
  return i >= 0 ? args[i + 1] : fallback;
};
const outDir = args[0] && !args[0].startsWith('--') ? args[0] : 'out/stills';
const at = Math.min(0.99, Math.max(0, Number(flag('at', '0.75'))));
const only = (flag('only', '') || '').split(',').filter(Boolean);
const [width, height] = flag('size', '1080x1080').split('x').map(Number);
if (!(width > 0 && height > 0)) throw new Error('Size must look like 1080x1080');

const catalog = JSON.parse(readFileSync(new URL('../src/catalog.json', import.meta.url), 'utf8'));
mkdirSync(outDir, {recursive: true});
const serveUrl = await bundle({entryPoint: path.resolve('src/index.tsx')});
let failed = 0;
for (const scene of catalog) {
  if (only.length && !only.includes(scene.id)) continue;
  const id = 'Scene-' + scene.id;
  try {
    const composition = await selectComposition({serveUrl, id});
    await renderStill({composition: {...composition, width, height}, serveUrl, frame: Math.floor(composition.durationInFrames * at), output: path.join(outDir, scene.id + '.png'), overwrite: true});
    console.log('ok', scene.id);
  } catch (error) {
    failed++;
    console.error('FAILED', scene.id, error.message);
  }
}
if (failed) process.exitCode = 1;
