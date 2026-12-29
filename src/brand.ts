import React from 'react';
import config from '../brand.config.json';

/** Brand identity used by every scene. Edit brand.config.json (or run scripts/white_label.py), not this file. */
export type Brand = {
  name: string;
  background: string;
  foreground: string;
  accent: string;
  muted: string;
  panel: string;
  font: string;
  mono: string;
  /** Path under public/, or empty. */
  logo: string;
  /** Accent for small highlights on dark backgrounds. */
  accentSoft: string;
  /** Accent for text on light backgrounds. */
  accentInk: string;
  /** Light background and the heading color that goes on it. */
  paper: string;
  ink: string;
  /** The darker of the two dark backgrounds. */
  deep: string;
};
export type BrandInput = Partial<Brand> | undefined;

const hex = (c: string) => {
  const m = /^#?([0-9a-f]{6})$/i.exec(c.trim());
  if (!m) return [16, 24, 39];
  const n = parseInt(m[1], 16);
  return [n >> 16, (n >> 8) & 255, n & 255];
};
/** Mix two hex colors. p=0 returns a, p=1 returns b. */
export const mix = (a: string, b: string, p: number) => {
  const x = hex(a), y = hex(b);
  return '#' + x.map((v, i) => Math.round(v + (y[i] - v) * p).toString(16).padStart(2, '0')).join('');
};
export const alpha = (c: string, a: number) => {
  const [r, g, b] = hex(c);
  return `rgba(${r},${g},${b},${a})`;
};
/** WCAG relative luminance, used to pick readable text on accent fills. */
export const luminance = (c: string) => {
  const [r, g, b] = hex(c).map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
export const onColor = (c: string) => (luminance(c) > 0.4 ? '#0b0f17' : '#ffffff');

const stack = (f: string, fallback: string) => `'${f}', ${fallback}`;
const c = config.colors;
const extra = config.colors as Record<string, string | undefined>;
export const brand: Brand = {
  name: config.name,
  background: c.background,
  foreground: c.foreground,
  accent: c.accent,
  muted: c.muted,
  panel: mix(c.background, c.foreground, 0.09),
  font: stack(config.fonts.heading, 'Inter, Arial, sans-serif'),
  mono: stack(config.fonts.mono, 'monospace'),
  logo: (config as {logo?: string | null}).logo ?? '',
  accentSoft: extra.accentSoft ?? mix(c.accent, '#ffffff', 0.18),
  accentInk: extra.accentInk ?? mix(c.accent, '#000000', 0.28),
  paper: extra.paper ?? '#F8F9FA',
  ink: extra.ink ?? c.background,
  deep: extra.deep ?? mix(c.background, '#000000', 0.25),
};

/** Merge a partial brand from composition props over the configured brand. */
export const resolveBrand = (b?: BrandInput): Brand => {
  const out: Brand = {...brand};
  if (b) for (const k of Object.keys(b) as (keyof Brand)[]) if (typeof b[k] === 'string' && b[k]) out[k] = b[k] as string;
  // Never put the configured logo on somebody else's brand.
  if (b?.name && b.name !== brand.name && !b.logo) out.logo = '';
  if (b?.accent && b.accent !== brand.accent) {
    if (!b.accentSoft) out.accentSoft = mix(out.accent, '#ffffff', 0.18);
    if (!b.accentInk) out.accentInk = mix(out.accent, '#000000', 0.28);
  }
  if (b?.background && b.background !== brand.background) {
    if (!b.ink) out.ink = out.background;
    if (!b.deep) out.deep = mix(out.background, '#000000', 0.25);
  }
  if (b && (b.background || b.foreground) && !b.panel) out.panel = mix(out.background, out.foreground, 0.09);
  return out;
};
export const BrandContext = React.createContext<Brand>(brand);
export const useBrand = () => React.useContext(BrandContext);
