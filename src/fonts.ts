import {continueRender, delayRender} from 'remotion';
import '@fontsource/inter/500.css';
import '@fontsource/inter/700.css';
import '@fontsource/inter/900.css';
import '@fontsource/jetbrains-mono/500.css';
import '@fontsource/bricolage-grotesque/800.css';
import '@fontsource/caveat/700.css';

/** All fonts are bundled (SIL OFL 1.1) so renders look the same on every machine. */
let started = false;
export const ensureFonts = () => {
  if (started || typeof document === 'undefined') return;
  started = true;
  const handle = delayRender('Loading bundled fonts');
  Promise.all(['500 20px Inter', '700 20px Inter', '900 20px Inter', "500 20px 'JetBrains Mono'", "800 20px 'Bricolage Grotesque'", '700 20px Caveat'].map((f) => document.fonts.load(f)))
    .catch(() => undefined)
    .then(() => continueRender(handle));
};
