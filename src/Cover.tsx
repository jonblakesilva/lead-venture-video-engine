import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';
import {BrandContext, BrandInput, alpha, resolveBrand} from './brand';
import {ensureFonts} from './fonts';
import {hookLines} from './hookFit';
import {Logo} from './Logo';

/**
 * Numbers for the cover of a short: a 1080x1920 still. scripts/cover.py reads this line (keep it on one line, written as JSON)
 * and decides where the title goes, so the picture and the check agree. safeTop and safeBottom are the rows that survive a
 * centered 4:5 crop of a 9:16 picture (1080x1350 of 1080x1920), which is how Instagram shows a reel's cover in the feed.
 */
export const COVER = {"width": 1080, "height": 1920, "safeTop": 285, "safeBottom": 1635, "base": 104, "min": 44, "step": 2, "side": 0.06, "lineHeight": 1.08, "maxLines": 3, "logo": 64, "gap": 22, "pad": 22, "fade": 110};

/** Largest type that keeps the title at most 3 lines and no taller than `room` pixels. Measured as src/hookFit.ts measures the hook. */
export const coverFit = (text: string, room: number): {size: number; lines: number} | null => {
  const wide = COVER.width * (1 - 2 * COVER.side);
  for (let size = COVER.base; size >= COVER.min; size -= COVER.step) {
    const lines = hookLines(text, wide / size);
    if (lines <= COVER.maxLines && lines * size * COVER.lineHeight <= room) return {size, lines};
  }
  return null;
};

export type CoverProps = {
  /** The chosen frame, already cropped to 9:16, as a path under public/. */
  photo: string;
  /** The hook, word for word. */
  title: string;
  /** One word of the title to color. Ignored when the title does not contain it. */
  highlight?: string;
  /** Where the title goes so it stays off the face, and the rows it may use. */
  place: 'above' | 'below';
  top: number;
  bottom: number;
  /** Row of the top of the logo. It sits on the other side of the face from the title when there is room, otherwise next to the title. */
  logoTop?: number;
  /** Type size in pixels from scripts/cover.py. Worked out here when missing. */
  size?: number;
  brand?: BrandInput;
};

export const coverDefaults: CoverProps = {photo: '', title: 'Your hook goes here, word for word.', highlight: 'hook', place: 'above', top: COVER.safeTop + COVER.pad, bottom: 760, logoTop: COVER.safeBottom - COVER.pad - COVER.logo};

/** Cover for a short: the frame full-bleed, the hook and the logo clear of the face, darkened only behind the words. */
export const Cover: React.FC<CoverProps> = ({photo, title, highlight, place, top, bottom, logoTop, size, brand: input}) => {
  ensureFonts();
  const b = resolveBrand(input);
  const above = place !== 'below';
  const type = size ?? coverFit(title, bottom - top)?.size ?? COVER.min;
  const at = highlight ? title.indexOf(highlight) : -1;
  const parts = at < 0 ? [title] : [title.slice(0, at), <span key="h" style={{color: b.accent}}>{highlight}</span>, title.slice(at + highlight!.length)];
  // Dark where the words are, clear before the face starts.
  const shade = above
    ? `linear-gradient(to bottom, ${alpha(b.deep, 0.9)} 0px, ${alpha(b.deep, 0.82)} ${bottom - 30}px, ${alpha(b.deep, 0)} ${bottom + COVER.fade}px)`
    : `linear-gradient(to top, ${alpha(b.deep, 0.9)} 0px, ${alpha(b.deep, 0.82)} ${COVER.height - top - 30}px, ${alpha(b.deep, 0)} ${COVER.height - top + COVER.fade}px)`;
  return (
    <BrandContext.Provider value={b}>
      <AbsoluteFill style={{background: b.deep}}>
        {photo && <Img src={staticFile(photo)} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover'}} />}
        <AbsoluteFill style={{background: shade}} />
        <div style={{position: 'absolute', left: COVER.width * COVER.side, right: COVER.width * COVER.side, top, height: bottom - top, display: 'flex', alignItems: above ? 'flex-end' : 'flex-start', justifyContent: 'center'}}>
          <div style={{fontFamily: `'Bricolage Grotesque', ${b.font}`, fontWeight: 800, fontSize: type, lineHeight: COVER.lineHeight, letterSpacing: -0.5, color: b.foreground, textAlign: 'center', textWrap: 'balance', textShadow: '0 3px 18px rgba(0,0,0,.55)'} as React.CSSProperties}>{parts}</div>
        </div>
        <div style={{position: 'absolute', left: 0, right: 0, top: logoTop ?? (above ? COVER.safeBottom - COVER.pad - COVER.logo : COVER.safeTop + COVER.pad), display: 'flex', justifyContent: 'center'}}><Logo height={COVER.logo} /></div>
      </AbsoluteFill>
    </BrandContext.Provider>
  );
};
